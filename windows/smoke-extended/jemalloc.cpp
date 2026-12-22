// Copyright (c) 2026 vesoft inc. All rights reserved.

#define JEMALLOC_NO_DEMANGLE
#include <jemalloc/jemalloc.h>

int main() {
    auto* allocation = je_malloc(256);
    if (!allocation) {
        return 1;
    }
    je_free(allocation);
    const char* version = nullptr;
    size_t size = sizeof(version);
    return je_mallctl("version", &version, &size, nullptr, 0) == 0 && version ? 0 : 2;
}
