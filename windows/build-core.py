#!/usr/bin/env python3
# Copyright (c) 2026 vesoft inc. All rights reserved.

"""Build core Windows x64 libraries from the existing Nebula source lock."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "windows/sources.json").read_text())
OPTIONS = {
    "zlib": [],
    "lz4": ["LZ4_BUILD_CLI=OFF", "LZ4_BUILD_LEGACY_LZ4C=OFF"],
    "zstd": ["ZSTD_BUILD_PROGRAMS=OFF", "ZSTD_BUILD_TESTS=OFF", "ZSTD_BUILD_SHARED=OFF"],
    "snappy": ["SNAPPY_BUILD_TESTS=OFF", "SNAPPY_BUILD_BENCHMARKS=OFF"],
    "lzma": ["XZ_TOOL=OFF", "XZDEC=OFF", "LZMADEC=OFF", "LZMAINFO=OFF"],
    "bzip2": [],
    "fmt": ["FMT_TEST=OFF"],
    "gflags": ["GFLAGS_BUILD_STATIC_LIBS=ON", "REGISTER_INSTALL_PREFIX=OFF"],
    "glog": ["WITH_GFLAGS=ON", "WITH_UNWIND=OFF"],
    "double-conversion": [],
    "c-ares": ["CARES_STATIC=ON", "CARES_SHARED=OFF"],
    "libevent": ["EVENT__LIBRARY_TYPE=STATIC", "EVENT__DISABLE_OPENSSL=ON",
                 "EVENT__DISABLE_TESTS=ON", "EVENT__DISABLE_BENCHMARK=ON",
                 "EVENT__DISABLE_SAMPLES=ON", "EVENT__DISABLE_REGRESS=ON"],
    "libev": [],
    "abseil": ["ABSL_PROPAGATE_CXX_STD=ON", "ABSL_ENABLE_INSTALL=ON"],
    "re2": ["RE2_BUILD_TESTING=OFF"],
    "utf8proc": ["UTF8PROC_ENABLE_TESTING=OFF"],
    "libxml2": ["LIBXML2_WITH_PROGRAMS=OFF", "LIBXML2_WITH_TESTS=OFF",
                "LIBXML2_WITH_PYTHON=OFF", "LIBXML2_WITH_LZMA=OFF",
                "LIBXML2_WITH_ZLIB=OFF", "LIBXML2_WITH_ICU=OFF", "LIBXML2_WITH_ICONV=OFF"],
    "yaml-cpp": ["YAML_CPP_BUILD_TESTS=OFF", "YAML_CPP_BUILD_TOOLS=OFF"],
    "simdjson": ["SIMDJSON_DEVELOPER_MODE=OFF"],
    "nlohmann-json": ["JSON_BuildTests=OFF", "JSON_Install=ON"],
    "googletest": ["gtest_force_shared_crt=ON"],
    "googlebenchmark": ["BENCHMARK_ENABLE_TESTING=OFF"],
    "datasketches": ["BUILD_TESTS=OFF"],
    "protobuf": ["protobuf_BUILD_SHARED_LIBS=ON", "protobuf_BUILD_TESTS=OFF", "protobuf_ABSL_PROVIDER=package",
                 "protobuf_WITH_ZLIB=ON", "protobuf_MSVC_STATIC_RUNTIME=OFF"],
    "libdwarf": ["BUILD_SHARED=OFF", "BUILD_NON_SHARED=ON", "BUILD_DWARFDUMP=OFF"],
    "rocksdb": [
        "PORTABLE=ON", "WITH_SNAPPY=ON", "WITH_ZSTD=ON", "WITH_ZLIB=ON",
        "WITH_LZ4=ON", "WITH_BZ2=ON", "WITH_JEMALLOC=OFF", "WITH_GFLAGS=OFF",
        "WITH_TESTS=OFF", "WITH_BENCHMARK_TOOLS=OFF", "WITH_TOOLS=OFF",
        "WITH_CORE_TOOLS=OFF", "WITH_TRACE_TOOLS=OFF", "USE_RTTI=ON",
        "FAIL_ON_WARNINGS=OFF", "ROCKSDB_BUILD_SHARED=OFF",
        "ROCKSDB_USE_CMAKE_THIRDPARTY=ON", "ROCKSDB_INSTALL_ON_WINDOWS=ON",
        "WITH_WINDOWS_UTF8_FILENAMES=ON",
    ],
    "grpc": [
        "gRPC_INSTALL=ON", "gRPC_BUILD_TESTS=OFF",
        "gRPC_BUILD_GRPC_CSHARP_PLUGIN=OFF", "gRPC_BUILD_GRPC_NODE_PLUGIN=OFF",
        "gRPC_BUILD_GRPC_OBJECTIVE_C_PLUGIN=OFF", "gRPC_BUILD_GRPC_PHP_PLUGIN=OFF",
        "gRPC_BUILD_GRPC_PYTHON_PLUGIN=OFF", "gRPC_BUILD_GRPC_RUBY_PLUGIN=OFF",
        "gRPC_ZLIB_PROVIDER=package", "gRPC_CARES_PROVIDER=package",
        "gRPC_RE2_PROVIDER=package", "gRPC_SSL_PROVIDER=package",
        "gRPC_PROTOBUF_PROVIDER=package", "gRPC_ABSL_PROVIDER=package",
    ],
}
HEADERS = {
    "annoy": {"annoy/annoylib.h": "src/annoylib.h", "annoy/kissrandom.h": "src/kissrandom.h"},
    "cppjieba": {"cppjieba": "include/cppjieba"},
    "eigen": {"eigen3/Eigen": "Eigen", "eigen3/unsupported": "unsupported"},
    "hnswlib": {"hnswlib": "hnswlib"},
    "jwt-cpp": {"jwt-cpp": "include/jwt-cpp"},
    "limonp": {"limonp": "include/limonp"},
    "robin-hood-hashing": {"robin_hood.h": "src/include/robin_hood.h"},
    "tomlplusplus": {"toml++": "include/toml++"},
    "valijson": {"valijson": "include/valijson"},
}
SUBDIRS = {"lz4": "build/cmake", "zstd": "build/cmake"}
NOTICE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "COPYRIGHT", "AUTHORS", "PATENTS")


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def run(log, *command, cwd=None):
    args = [str(arg) for arg in command]
    print("+", shlex.join(args), file=log, flush=True)
    subprocess.run(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)


def source_archive(entry, cache, seed, log):
    destination = cache / entry["archive"]
    expected = entry["sha256"]
    if destination.is_file():
        if digest(destination) == expected:
            return destination
        raise RuntimeError(f"Checksum mismatch: {destination}")

    cached = seed / entry["archive"] if seed else None
    if cached and cached.is_file() and digest(cached) == expected:
        shutil.copyfile(cached, destination)
        return destination

    partial = destination.with_suffix(".partial")
    for url in entry["urls"]:
        try:
            run(log, "curl", "-fLsS", "--retry", "2", "--connect-timeout", "15",
                "--max-time", "240", "-o", partial, url)
        except subprocess.CalledProcessError:
            continue
        if digest(partial) == expected:
            partial.replace(destination)
            return destination
    partial.unlink(missing_ok=True)
    raise RuntimeError(f"Cannot obtain verified source: {entry['archive']}")


def build_one(name, args, log):
    entry = LOCK[name]
    prefix = args.work / "prefix"
    source = args.work / "src" / name
    build = args.work / "build" / name
    archive = source_archive(entry, args.work / "archives", args.seed, log)
    if source.exists():
        shutil.rmtree(source)
    source.mkdir(parents=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(source)
        if entry.get("strip", 1) == 1:
            root, = source.iterdir()
            for item in root.iterdir():
                item.rename(source / item.name)
            root.rmdir()
    else:
        run(log, "tar", "-xf", archive, f"--strip-components={entry.get('strip', 1)}",
            "-C", source)
    for patch in entry.get("patches", []):
        run(log, "patch", "--batch", "-p1", "-i", ROOT / patch, cwd=source)

    windows_patch = ROOT / "windows" / "patches" / f"{name}-clang-cl.patch"
    if windows_patch.is_file():
        run(log, "patch", "--batch", "-p1", "-i", windows_patch, cwd=source)
    recipe = ROOT / "windows" / "recipes" / f"{name}.cmake"
    if recipe.is_file():
        shutil.copyfile(recipe, source / "CMakeLists.txt")

    if name in HEADERS:
        for target, relative in HEADERS[name].items():
            destination = prefix / "include" / target
            item = source / relative
            if item.is_dir():
                shutil.copytree(item, destination, dirs_exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(item, destination)
    else:
        options = list(OPTIONS[name])
        shared = "ON" if name == "grpc" else "OFF"
        search_path = str(prefix)
        if name == "grpc":
            search_path += f";{args.openssl_root}"
            options.extend((
                "CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS=ON",
                f"OPENSSL_ROOT_DIR={args.openssl_root}",
                f"_gRPC_CPP_PLUGIN={args.host_tools / 'grpc_cpp_plugin'}",
                f"_gRPC_PROTOBUF_PROTOC_EXECUTABLE={args.host_tools / 'protoc'}",
            ))
        run(log, "cmake", "-S", source / SUBDIRS.get(name, ""), "-B", build, "-G", "Ninja",
            f"-DCMAKE_MAKE_PROGRAM={args.ninja}",
            f"-DCMAKE_TOOLCHAIN_FILE={ROOT / 'windows/clang-cl.cmake'}",
            f"-DCMAKE_INSTALL_PREFIX={prefix}",
            f"-DCMAKE_PREFIX_PATH={search_path}", f"-DCMAKE_FIND_ROOT_PATH={search_path}",
            "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_CXX_STANDARD=17", "-DBUILD_TESTING=OFF",
            "-DCMAKE_INSTALL_LIBDIR=lib", "-DCMAKE_POLICY_DEFAULT_CMP0091=NEW",
            "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL",
            f"-DBUILD_SHARED_LIBS={shared}", *(f"-D{option}" for option in options))
        run(log, "cmake", "--build", build, "--parallel", args.jobs)
        run(log, "cmake", "--install", build)

    notices = prefix / "licenses" / name
    notices.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.is_file() and item.name.upper().startswith(NOTICE_PREFIXES):
            shutil.copyfile(item, notices / item.name)

    metadata = prefix / "share" / "nebula-windows-core" / f"{name}.json"
    metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.write_text(json.dumps(entry, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--seed", type=Path, help="Existing source archives to check before downloading")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--openssl-root", type=Path, help="Windows OpenSSL prefix for gRPC")
    parser.add_argument("--host-tools", type=Path, help="Linux protoc and grpc_cpp_plugin for gRPC")
    parser.add_argument("packages", nargs="*", metavar="PACKAGE")
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.ninja = shutil.which("ninja")
    if not args.ninja:
        parser.error("Ninja is required")
    if not os.environ.get("NEBULA_LLVM_BIN"):
        compiler = shutil.which("clang-cl")
        if not compiler:
            parser.error("clang-cl is required")
        os.environ["NEBULA_LLVM_BIN"] = str(Path(compiler).parent)
    packages = (*OPTIONS, *HEADERS)
    selected = args.packages or [name for name in packages if name != "grpc"]
    if "grpc" in selected:
        if not args.openssl_root or not args.host_tools:
            parser.error("gRPC requires --openssl-root and --host-tools")
        args.openssl_root = args.openssl_root.resolve()
        args.host_tools = args.host_tools.resolve()
    if unknown := sorted(set(selected) - set(packages)):
        parser.error(f"Unknown packages: {', '.join(unknown)}")
    for directory in ("archives", "logs"):
        (args.work / directory).mkdir(parents=True, exist_ok=True)

    failures = []
    for name in packages:
        if name not in selected:
            continue
        path = args.work / "logs" / f"{name}.log"
        print(f"Building {name} ({path})", flush=True)
        try:
            with path.open("w") as log:
                build_one(name, args, log)
        except (subprocess.CalledProcessError, RuntimeError) as error:
            print(f"Failed {name}: {error}", flush=True)
            failures.append(name)
    if failures:
        parser.exit(1, f"Failed packages: {', '.join(failures)}\n")


if __name__ == "__main__":
    main()
