//! Counts only the Phase numerical entry FFI on the current test thread.
//! Other hia-native paths (including type/digest operations) are not counted.
thread_local! {
    static INVOCATIONS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

pub(super) fn record() {
    INVOCATIONS.with(|count| count.set(count.get() + 1));
}

pub(crate) fn invocation_count() -> u64 {
    INVOCATIONS.with(std::cell::Cell::get)
}
