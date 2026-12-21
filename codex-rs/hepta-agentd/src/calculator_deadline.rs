//! Linux total budgets use the original suspend-aware clock, including every
//! final I/O result. Neither a scheduler pause nor suspend grants extra time.
use std::io;
use std::time::Duration;

#[derive(Clone, Copy)]
pub(crate) struct Deadline {
    started_ns: u64,
    end_ns: u64,
}
impl Deadline {
    pub(crate) fn after(budget: Duration) -> io::Result<Self> {
        let started_ns = now()?;
        let budget_ns = u64::try_from(budget.as_nanos()).map_err(|_| expired())?;
        if budget_ns == 0 {
            return Err(expired());
        }
        let end_ns = started_ns.checked_add(budget_ns).ok_or_else(expired)?;
        Ok(Self { started_ns, end_ns })
    }
    pub(crate) fn remaining(self) -> io::Result<Duration> {
        self.remaining_at(now()?)
    }
    /// Preserve the original absolute deadline while applying a shorter stage
    /// budget. Passing through another bootstrap phase never refreshes time.
    pub(crate) fn capped(self, budget: Duration) -> io::Result<Self> {
        self.remaining()?;
        let stage = Self::after(budget)?;
        let end = Self {
            started_ns: self.started_ns,
            end_ns: self.end_ns.min(stage.end_ns),
        };
        end.remaining()?;
        Ok(end)
    }
    fn remaining_at(self, observed_ns: u64) -> io::Result<Duration> {
        if observed_ns < self.started_ns {
            return Err(expired());
        }
        self.end_ns
            .checked_sub(observed_ns)
            .filter(|left| *left != 0)
            .map(Duration::from_nanos)
            .ok_or_else(expired)
    }
}
fn now() -> io::Result<u64> {
    // Preserve the original Linux suspend-aware clock without importing the
    // unrelated Root observation cache or creating a replacement time source.
    let mut stamp = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    if unsafe { libc::clock_gettime(libc::CLOCK_BOOTTIME, &mut stamp) } != 0
        || stamp.tv_sec < 0
        || !(0..1_000_000_000).contains(&stamp.tv_nsec)
    {
        return Err(io::Error::other(
            "original Calculator boottime clock unavailable",
        ));
    }
    (stamp.tv_sec as u64)
        .checked_mul(1_000_000_000)
        .and_then(|seconds| seconds.checked_add(stamp.tv_nsec as u64))
        .ok_or_else(|| io::Error::other("original Calculator boottime clock unavailable"))
}
fn expired() -> io::Error {
    io::Error::new(io::ErrorKind::TimedOut, "Calculator total deadline elapsed")
}

#[cfg(test)]
#[path = "calculator_deadline_tests.rs"]
mod tests;
