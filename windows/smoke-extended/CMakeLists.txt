# Copyright (c) 2026 vesoft inc. All rights reserved.

cmake_minimum_required(VERSION 3.20)
project(nebula_windows_extended_sdk_smoke LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)

set(Boost_NO_BOOST_CMAKE ON)
find_package(ArrowDataset CONFIG REQUIRED)
find_package(Parquet CONFIG REQUIRED)
find_package(faiss CONFIG REQUIRED)
find_package(proxygen CONFIG REQUIRED)

add_executable(int128-smoke int128.cpp)
target_link_libraries(int128-smoke PRIVATE "${NEBULA_WINDOWS_SDK}/lib/nebulawindowsrt.lib")

add_executable(arrow-smoke arrow.cpp)
target_link_libraries(arrow-smoke PRIVATE ArrowDataset::arrow_dataset_shared Parquet::parquet_shared)

add_executable(faiss-smoke faiss.cpp)
target_include_directories(faiss-smoke PRIVATE "${NEBULA_WINDOWS_SDK}/include")
target_link_libraries(faiss-smoke PRIVATE faiss)

add_library(folly-fiber-probe SHARED folly-fiber-probe.cpp)
target_compile_definitions(folly-fiber-probe PRIVATE BOOST_ALL_NO_LIB)
target_link_libraries(folly-fiber-probe PRIVATE Folly::folly)

add_executable(folly-smoke folly.cpp)
target_compile_definitions(folly-smoke PRIVATE BOOST_ALL_NO_LIB)
target_link_libraries(folly-smoke PRIVATE Folly::folly folly-fiber-probe)

add_executable(proxygen-smoke proxygen.cpp)
target_compile_definitions(proxygen-smoke PRIVATE BOOST_ALL_NO_LIB)
target_link_libraries(proxygen-smoke PRIVATE proxygen::proxygenhttpserver)

add_executable(duckdb-smoke duckdb.cpp)
target_compile_definitions(duckdb-smoke PRIVATE DUCKDB_API=)
target_include_directories(duckdb-smoke PRIVATE "${NEBULA_WINDOWS_SDK}/include")
file(GLOB duckdb_libraries "${NEBULA_WINDOWS_SDK}/lib/duckdb_*.lib")
target_link_libraries(duckdb-smoke PRIVATE ${duckdb_libraries}
    "${NEBULA_WINDOWS_SDK}/lib/parquet_extension.lib")

add_executable(jemalloc-smoke jemalloc.cpp)
target_include_directories(jemalloc-smoke PRIVATE "${NEBULA_WINDOWS_SDK}/include")
target_link_libraries(jemalloc-smoke PRIVATE "${NEBULA_WINDOWS_SDK}/lib/jemalloc.lib")
