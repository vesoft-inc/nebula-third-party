# Copyright (c) 2026 vesoft inc. All rights reserved.

cmake_minimum_required(VERSION 3.20)
set(CMAKE_TRY_COMPILE_CONFIGURATION Release)
set(CMAKE_MSVC_RUNTIME_LIBRARY MultiThreadedDLL)
project(nebula_windows_sdk_smoke LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)

find_package(fmt CONFIG REQUIRED)
find_package(Libevent CONFIG REQUIRED COMPONENTS core)
find_package(Protobuf CONFIG REQUIRED)
find_package(RocksDB CONFIG REQUIRED)
add_executable(sdk-smoke smoke.cpp)
target_link_libraries(sdk-smoke PRIVATE fmt::fmt libevent::core
                                        protobuf::libprotobuf RocksDB::rocksdb ws2_32)

option(NEBULA_SMOKE_GRPC "Test the optional gRPC and OpenSSL libraries" OFF)
if(NEBULA_SMOKE_GRPC)
    find_package(gRPC CONFIG REQUIRED)
    target_compile_definitions(sdk-smoke PRIVATE NEBULA_SMOKE_GRPC)
    target_link_libraries(sdk-smoke PRIVATE gRPC::grpc++)
endif()
