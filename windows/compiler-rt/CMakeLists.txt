# Copyright (c) 2026 vesoft inc. All rights reserved.

cmake_minimum_required(VERSION 3.20)
project(nebula_windows_builtins LANGUAGES C)

# Arrow and Nebula Decimal use 128-bit arithmetic on the MSVC ABI.
add_library(nebulawindowsrt STATIC
    "${BUILTINS}/clzti2.c"
    "${BUILTINS}/divti3.c"
    "${BUILTINS}/floattidf.c"
    "${BUILTINS}/udivmodti4.c"
    "${BUILTINS}/udivti3.c")
