//! Test-only thread-local counts at real initial-law, tick, head, and actor calls.
//! A fresh owner cannot hide a second initialization by resetting local counters.
use std::cell::Cell;

std::thread_local! {
    static CALLS: Cell<[usize; 4]> = const { Cell::new([0; 4]) };
}

pub(crate) fn record(index: usize) {
    CALLS.with(|calls| {
        let mut value = calls.get();
        value[index] += 1;
        calls.set(value);
    });
}

pub(crate) fn take() -> [usize; 4] {
    CALLS.with(|calls| calls.replace([0; 4]))
}
