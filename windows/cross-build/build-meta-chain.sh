#!/bin/bash
set -eu
work="$(pwd)"
export NEBULA_LLVM_MT="${NEBULA_LLVM_MT:-/usr/bin/llvm-mt}"
: "${NEBULA_LLVM_BIN:?}"
export NEBULA_WINDOWS_SYSROOT="${NEBULA_WINDOWS_SYSROOT:-$work/winsdk-14.38}"
export PATH="$work/next-prefix/gperf-host/bin:$PATH"
core="$work/dist/vesoft-third-party-5.1-windows-x64-core"
base="$core;$work/next-prefix/boost;$work/next-prefix/sodium;$work/next-prefix/folly"
sdk_flags="$(sed -n 's/^CMAKE_CXX_FLAGS:STRING=//p' "$work/next-build/folly/CMakeCache.txt")"
tool="$(realpath "$(dirname "$0")/../clang-cl.cmake")"

build() {
    local name=$1 source=$2 prefix=$3
    shift 3
    cmake -S "$source" -B "next-build/$name" -G Ninja -DCMAKE_MAKE_PROGRAM=/usr/bin/ninja \
      -DCMAKE_TOOLCHAIN_FILE="$tool" -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX="$work/next-prefix/$name" -DCMAKE_INSTALL_LIBDIR=lib \
      -DCMAKE_PREFIX_PATH="$prefix" -DCMAKE_FIND_ROOT_PATH="$prefix" \
      -DCMAKE_CXX_STANDARD=17 -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF \
      -DBUILD_EXAMPLES=OFF -DBUILD_SAMPLES=OFF -DBUILD_QUIC=OFF \
      -DBOOST_ROOT="$work/next-prefix/boost" -DBoost_NO_BOOST_CMAKE=ON \
      -DBoost_USE_STATIC_LIBS=ON -DBoost_USE_STATIC_RUNTIME=OFF \
      "-DCMAKE_CXX_FLAGS=$sdk_flags /EHsc /bigobj" \
      "-DZSTD_LIBRARY=$core/lib/zstd_static.lib" \
      "-Dsodium_DLL_RELEASE=$work/next-prefix/sodium/bin/libsodium.dll" \
      "-Dsodium_LIBRARY_RELEASE=$work/next-prefix/sodium/lib/libsodium.lib" "$@" > "next-src/$name-configure.log" 2>&1
    cmake --build "next-build/$name" --parallel 10 > "next-src/$name-build.log" 2>&1
    cmake --install "next-build/$name" >> "next-src/$name-build.log" 2>&1
}

case "${1:-}" in
  fizz) build fizz next-src/fizz/fizz "$base" "-Dsodium_DLL_RELEASE=$work/next-prefix/sodium/bin/libsodium.dll" "-Dsodium_LIBRARY_RELEASE=$work/next-prefix/sodium/lib/libsodium.lib" ;;
  wangle) build wangle next-src/wangle/wangle "$base;$work/next-prefix/fizz" ;;
  proxygen) build proxygen next-src/proxygen "$base;$work/next-prefix/fizz;$work/next-prefix/wangle" ;;
  *) exit 2 ;;
esac
