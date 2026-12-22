// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <folly/detail/Futex.h>
#include <folly/fibers/FiberManager.h>

extern "C" __declspec(dllexport) bool inFiberFromOtherDll() {
    return folly::fibers::onFiber();
}

extern "C" __declspec(dllexport) int wakeFromOtherDll(folly::detail::Futex<>* word) {
    return folly::detail::futexWake(word, 1);
}
