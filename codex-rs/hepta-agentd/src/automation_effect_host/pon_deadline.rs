//! One caller-owned validity window; child creation and recovery reads cannot
//! renew it. This is a local dispatch bound, not a RunStart or Chain authority.

use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[derive(Clone, Copy)]
pub(super) struct EffectWindow {
    entered_at: Instant,
    observed_at_ms: u64,
    not_after_ms: u64,
}

impl EffectWindow {
    pub(super) fn new(entered_at: Instant, observed_at_ms: u64, not_after_ms: u64) -> Self {
        Self {
            entered_at,
            observed_at_ms,
            not_after_ms,
        }
    }

    pub(super) fn current_time_ms(self) -> Option<u64> {
        let elapsed = u64::try_from(self.entered_at.elapsed().as_millis()).ok()?;
        let monotonic_wall = self.observed_at_ms.checked_add(elapsed)?;
        let fresh_wall = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .ok()?
                .as_millis(),
        )
        .ok()?;
        Some(monotonic_wall.max(fresh_wall))
    }

    pub(super) fn is_current(self) -> bool {
        self.current_time_ms()
            .is_some_and(|now| now < self.not_after_ms)
    }

    pub(super) fn bound(self, timeout_ms: u64) -> Option<BoundedDeadline> {
        let remaining = self.not_after_ms.checked_sub(self.current_time_ms()?)?;
        if remaining == 0 {
            return None;
        }
        let by_authority = Instant::now().checked_add(Duration::from_millis(remaining))?;
        let by_original_entry = self
            .entered_at
            .checked_add(Duration::from_millis(timeout_ms))?;
        let deadline = BoundedDeadline {
            instant: by_authority.min(by_original_entry),
            window: self,
        };
        deadline.is_current().then_some(deadline)
    }
}

#[derive(Clone, Copy)]
pub(super) struct BoundedDeadline {
    pub(super) instant: Instant,
    window: EffectWindow,
}

impl BoundedDeadline {
    pub(super) fn is_current(self) -> bool {
        Instant::now() < self.instant && self.window.is_current()
    }
}

#[cfg(test)]
#[path = "pon_deadline_tests.rs"]
mod tests;
