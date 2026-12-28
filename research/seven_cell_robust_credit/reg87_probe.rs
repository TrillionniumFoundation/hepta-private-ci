//! Process CPU accounting for the standalone fixture only.
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering::Relaxed;

const N: usize = 22;
static NANOS: [AtomicU64; N] = [const { AtomicU64::new(0) }; N];
static HITS: [AtomicU64; N] = [const { AtomicU64::new(0) }; N];

pub fn cpu() -> u64 {
    let t = rustix::time::clock_gettime(rustix::time::ClockId::ProcessCPUTime);
    u64::try_from(t.tv_sec).unwrap() * 1_000_000_000 + u64::try_from(t.tv_nsec).unwrap()
}

pub fn mark(t: &mut u64, slot: usize) {
    let now = cpu();
    NANOS[slot].fetch_add(now.checked_sub(*t).unwrap(), Relaxed);
    HITS[slot].fetch_add(1, Relaxed);
    *t = now;
}

pub fn stats() -> [u64; N] {
    std::array::from_fn(|i| {
        assert_eq!(HITS[i].load(Relaxed), 8);
        NANOS[i].load(Relaxed)
    })
}
