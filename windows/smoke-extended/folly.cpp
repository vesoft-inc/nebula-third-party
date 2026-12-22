// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <folly/ExceptionWrapper.h>
#include <folly/container/F14Map.h>
#include <folly/detail/Futex.h>
#include <folly/fibers/SimpleLoopController.h>

#include <chrono>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <thread>
#include <utility>

extern "C" bool inFiberFromOtherDll();
extern "C" int wakeFromOtherDll(folly::detail::Futex<>* word);

struct ProbeException : std::runtime_error {
    using std::runtime_error::runtime_error;
};

int main() {
    folly::F14FastMap<int, int> values;
    values.emplace(7, 81);
    auto error = folly::make_exception_wrapper<ProbeException>("Windows");
    if (values.at(7) != 81 || !error.get_exception<ProbeException>() ||
        !error.get_exception<std::runtime_error>() || error.get_exception<int>()) {
        return 1;
    }
    if (inFiberFromOtherDll()) {
        return 2;
    }
    auto controller = std::make_unique<folly::fibers::SimpleLoopController>();
    auto* loop = controller.get();
    folly::fibers::FiberManager manager(std::move(controller));
    bool sawFiber = false;
    manager.addTask([&] {
        sawFiber = inFiberFromOtherDll();
        loop->stop();
    });
    loop->loop([] {});
    if (!sawFiber || inFiberFromOtherDll()) {
        return 3;
    }

    using namespace std::chrono_literals;
    using Clock = std::chrono::steady_clock;
    folly::detail::Futex<> word{0};
    const auto deadline = Clock::now() + 5s;
    std::thread waiter([&] { folly::detail::futexWaitUntil(&word, 0, deadline); });
    // Retry until the waiter is queued. A DLL-local queue never sees it.
    bool woke = false;
    while (Clock::now() < deadline) {
        if (wakeFromOtherDll(&word) == 1) {
            woke = true;
            break;
        }
        std::this_thread::sleep_for(1ms);
    }
    waiter.join();
    if (!woke) {
        return 4;
    }
    std::puts("Folly fiber state and futex queues shared across DLLs");
    return 0;
}
