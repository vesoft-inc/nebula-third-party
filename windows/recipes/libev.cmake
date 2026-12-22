# Copyright (c) 2026 vesoft inc. All rights reserved.

cmake_minimum_required(VERSION 3.16)
project(libev LANGUAGES C)
add_library(ev STATIC src/ev.c)
target_compile_definitions(ev PRIVATE EV_STANDALONE=1 EV_MULTIPLICITY=1 EV_USE_SELECT=1)
target_link_libraries(ev PUBLIC ws2_32)
install(TARGETS ev ARCHIVE DESTINATION lib)
install(FILES src/ev.h src/ev++.h DESTINATION include)
