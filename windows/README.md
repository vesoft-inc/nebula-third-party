# Windows x64 SDK

Download the [v5.1 SDK](https://github.com/vesoft-inc/nebula-third-party/releases/download/v5.1/vesoft-third-party-5.1-windows-x64.zip)
and its [SHA-256 checksum](https://github.com/vesoft-inc/nebula-third-party/releases/download/v5.1/vesoft-third-party-5.1-windows-x64.zip.sha256).
Extract the ZIP and set `NEBULA_THIRDPARTY_ROOT` to the directory containing
`include`, `lib`, and `bin`. Keep the DLLs in `bin` on the runtime search path.

The SDK uses the MSVC ABI and dynamic CRT (/MD). The core build below
produces a subset of the SDK. The extended build also requires separately
installed components. Both use `windows/sources.json`.

## Build from Linux

Install Python 3.10+, CMake 3.24+, Ninja, clang-cl, lld-link, llvm-lib,
llvm-rc, an llvm-mt built with libxml2, curl, tar, and patch. Use xwin
to prepare a Windows SDK and CRT compatible with your compiler. The
tested combination uses Clang 17, xwin 0.10.0, CRT 14.38.17.8, and
Windows SDK 10.0.26100.

```sh
sdk_work="$PWD/build-windows-core"
xwin --cache-dir "$sdk_work/xwin-cache" --crt-version 14.38.17.8 \
  --sdk-version 10.0.26100 splat --output "$sdk_work/winsdk"
export NEBULA_WINDOWS_SYSROOT="$sdk_work/winsdk"
export NEBULA_LLVM_BIN="$(dirname "$(command -v clang-cl)")"
# Set this if the llvm-mt beside clang-cl was built without libxml2.
export NEBULA_LLVM_MT=/usr/bin/llvm-mt
python3 windows/build-core.py --work "$sdk_work/deps" --jobs 12
```

The prefix is under `$sdk_work/deps/prefix`. Each installed package has
a source-lock entry in `share/nebula-windows-core`. The build logs are
under `$sdk_work/deps/logs`. Pass package names to rebuild individual
dependencies after their prerequisites have been installed. Pass
`--seed /path/to/archives` to reuse source archives whose hashes match the lock.

Configure the smoke program with the same toolchain and the installed or
extracted prefix. It exercises the CMake package exports and links fmt,
libevent, Protobuf and RocksDB into a Windows executable.

```sh
sdk_prefix="$sdk_work/deps/prefix"
cmake -S windows/smoke -B "$sdk_work/smoke" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/windows/clang-cl.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$sdk_prefix" \
  -DCMAKE_FIND_ROOT_PATH="$sdk_prefix"
cmake --build "$sdk_work/smoke"
```

On Windows, run `sdk-smoke.exe` with a new temporary database directory
as its only argument.

## gRPC with Windows OpenSSL

Run this after the core build. The host tools must provide Linux executables
from Protobuf 25.1 and gRPC 1.60.0. The OpenSSL prefix must provide Windows
x64 headers, import libraries and runtime DLLs for OpenSSL 1.1.1s. The build
was checked with the conda-forge `win-64/openssl-1.1.1s-hcfcfb64_1.conda`
package (the prefix is its extracted `Library` directory).

```sh
python3 windows/build-core.py --work "$sdk_work/deps" --jobs 12 \
  --openssl-root /path/to/openssl-win/Library \
  --host-tools /path/to/linux-sdk/bin grpc
```

Place the Windows OpenSSL headers and libraries in the distribution prefix
alongside gRPC, including its runtime DLLs under `bin`. Enable
`-DNEBULA_SMOKE_GRPC=ON` to link gRPC into the smoke program. Add the prefix's
`bin` directory to `PATH` when running the program on Windows.

## Extended SDK

The extended profile adds Arrow 18.0.0, Boost 1.81.0, DuckDB 0.6.1, the
December 2022 Folly/Fizz/Wangle/Proxygen set, Faiss 1.8.0, and the other
entries in the v5.1 source lock. WinFlexBison is under `tools/winflexbison`.
OpenBLAS and libsodium use the Windows binaries from their upstream
releases. The lock records and the binary checksums are in
`share/nebula-windows-core`.

The exact source edits are in `windows/patches`. Apply the patches in
`windows/sources.json` in order, then any additional Windows patches for
each component. The Folly entry already lists all its Windows patches. The Sodium finder
patch for Fizz also applies to the copy in Wangle and Proxygen.

- Build Protobuf and gRPC as DLLs so Nebula uses one descriptor registry
  and one gRPC runtime per process. The core recipe applies the Protobuf
  Clang patch and builds gRPC against that installation.
- Build Boost with clang-win, `target-os=windows abi=ms binary-format=pe`,
  `address-model=64 link=static runtime-link=shared`, and LLVM's MASM
  assembler in 64-bit mode. Apply `boost-context-llvm-ml.patch` to preserve
  full trampoline addresses. Use explicit Boost links and `BOOST_ALL_NO_LIB`
  for Folly and the consumers of its headers.
- Turn off `FOLLY_HAVE_WEAK_SYMBOLS` for Windows COFF and enable
  `FOLLY_WINDOWS_STATIC_LZMA` with this SDK's static liblzma. Apply
  `folly-fiber-manager-dll.patch` so every DLL using Folly fibers reads
  and writes the same active fiber manager for the current thread.
  Then apply `folly-futex-dll.patch` so waits and wakes use the same emulated
  futex queues across DLLs.
  Apply `folly-singleton-process-detach.patch` so DLL teardown during process
  exit does not wait for Folly workers that Windows has already stopped.
- Build LLVM OpenMP with the Windows MASM source. Faiss uses the CPU
  implementation and links OpenBLAS and LLVM OpenMP. Arrow and Nebula Decimal
  use `nebulawindowsrt.lib` for 128-bit arithmetic. Build it from the
  pinned LLVM compiler-rt sources before building Arrow.

  ```sh
  cmake -S windows/compiler-rt -B "$sdk_work/next-build/arrow-builtins" -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE="$PWD/windows/clang-cl.cmake" -DCMAKE_BUILD_TYPE=Release \
    -DBUILTINS="$sdk_work/next-src/llvm/compiler-rt/lib/builtins"
  cmake --build "$sdk_work/next-build/arrow-builtins"
  ```

- Build Arrow with Compute, Dataset, JSON, Parquet, ORC, HDFS, S3 and GCS.
  Use the matching Linux `protoc` for build-time generation. Arrow's
  bundled AWS SDK requires `TARGET_ARCH=WINDOWS` and `FORCE_SHARED_CRT=ON`.
  Pass the target dependency prefixes through to the bundled CMake builds.
  Cross-compilation on a case-sensitive filesystem requires the Windows SDK
  case aliases for the headers and import libraries requested by upstream.
- Build date with `BUILD_TZ_LIB=ON`, `MANUAL_TZ_DB=ON`, and
  `CMAKE_CXX_STANDARD=17`. Apply the Windows date patch so the library
  reads `tzdata` next to the executable. Staging packages the pinned IANA
  rules and CLDR Windows time zone mapping under `bin/tzdata`.
- Build DuckDB as static libraries with the Parquet extension and the dynamic
  CRT. Set `CMAKE_POLICY_DEFAULT_CMP0091=NEW` and
  `CMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL` so the archives link into Nebula
  test DLLs. Use `DUCKDB_API=` when consuming its C API statically. Build jemalloc with
  its upstream Windows recipe and the explicit `je_` prefix.

The helpers in `windows/cross-build` use the LLVM and sysroot variables
above. Set `NEBULA_WINDOWS_WORK` to the absolute work directory for
`arrow-prefixes.cmake`. Run `build-meta-chain.sh` from that directory
with `fizz`, `wangle`, then `proxygen` after building Folly.

Once the components are installed, `stage-extended.py` assembles the
prefix from the core installation in `dist/`, the extended component
installs under `next-prefix/`, and their source work trees. It also
normalizes the CMake package paths and preserves license notices.

```sh
python3 windows/stage-extended.py --work "$sdk_work" "$sdk_work/vesoft-third-party-5.1-windows-x64"
```

Configure `windows/smoke-extended` against the extracted prefix to link
the Arrow, Faiss, Folly, Proxygen, DuckDB and jemalloc smoke programs.
Use `NEBULA_WINDOWS_SDK`, `CMAKE_PREFIX_PATH`, and
`CMAKE_FIND_ROOT_PATH` to point at that prefix when cross-compiling.

Run `python3 windows/smoke-extended/run-arrow.py wine /path/to/arrow-smoke.exe`
to test Parquet and ORC with local S3 and GCS metadata responses. On
Windows omit `wine`. Start `proxygen-smoke.exe 8080` and check that
`http://127.0.0.1:8080/` returns `windows-proxygen`. The other extended
smoke programs take no arguments.

HDFS is enabled in Arrow. Connecting to HDFS still requires the Windows
Hadoop native library and JVM. The Windows CRT and SDK are build inputs
and are not included in the package.
