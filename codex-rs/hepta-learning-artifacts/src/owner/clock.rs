//! Trusted host time sampled after command serialization and filesystem waits.

use std::time::Instant;

/// Trusted embedding-host clock. This is never populated from a signed request
/// timestamp. Implementations must progress while a request waits on I/O/locks.
pub trait ArtifactOwnerClockV1: Send + Sync {
    fn now(&self) -> u64;
}

pub(super) struct MonotonicHostClock {
    initial: u64,
    started: Instant,
}
impl MonotonicHostClock {
    pub(super) fn new(initial: u64) -> Self {
        Self {
            initial,
            started: Instant::now(),
        }
    }
}
impl ArtifactOwnerClockV1 for MonotonicHostClock {
    fn now(&self) -> u64 {
        self.initial
            .saturating_add(self.started.elapsed().as_secs())
    }
}

/// The legacy API's `now` is a trusted caller sample. Account for all waiting
/// since entry and combine it with the host's independent progressing clock.
pub(super) struct RequestTime {
    supplied: u64,
    entered: Instant,
}
impl RequestTime {
    pub(super) fn new(supplied: u64) -> Self {
        Self {
            supplied,
            entered: Instant::now(),
        }
    }
    pub(super) fn now(&self, clock: &dyn ArtifactOwnerClockV1) -> u64 {
        self.supplied
            .saturating_add(self.entered.elapsed().as_secs())
            .max(clock.now())
    }
}
