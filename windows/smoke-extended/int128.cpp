// Copyright (c) 2026 vesoft inc. All rights reserved.

int main() {
    using UInt128 = unsigned __int128;
    // Keep the divisor unknown at compile time so Clang emits __udivti3.
    volatile UInt128 divisor = 3;
    constexpr UInt128 value = (UInt128{1} << 96) + 5;
    return value / divisor == ((UInt128{1} << 96) - 1) / 3 + 2 ? 0 : 1;
}
