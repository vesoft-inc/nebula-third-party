# Copyright (c) 2026 vesoft inc. All rights reserved.

cmake_minimum_required(VERSION 3.16)
project(bzip2 LANGUAGES C)
add_library(bz2 STATIC blocksort.c huffman.c crctable.c randtable.c
                       compress.c decompress.c bzlib.c)
install(TARGETS bz2 ARCHIVE DESTINATION lib)
install(FILES bzlib.h DESTINATION include)
