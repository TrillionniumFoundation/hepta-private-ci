//! Explicit time projections for the native Ledger/evaluation boundary.
//!
//! The native Ledger authenticates in Unix milliseconds. Longitudinal
//! evaluation and Selector evidence authenticate in Unix microseconds. A
//! single host sample supplies both projections; callers cannot supply a pair
//! of unrelated current times. This value carries no evidence or authority.

use std::error::Error as StdError;
use std::fmt;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SelfEvolutionSelectionClockV1 {
    unix_micros: u64,
}

impl SelfEvolutionSelectionClockV1 {
    /// Convert one fresh host sample. Times before Unix epoch are rejected.
    /// Nanoseconds below a microsecond are truncated toward the past.
    pub fn from_system_time(
        sample: SystemTime,
    ) -> Result<Self, SelfEvolutionSelectionClockErrorV1> {
        let elapsed = sample
            .duration_since(UNIX_EPOCH)
            .map_err(|_| SelfEvolutionSelectionClockErrorV1::BeforeUnixEpoch)?;
        Self::from_unix_duration(elapsed)
    }

    /// Convert an existing host duration without sampling a second clock.
    /// An unrepresentable microsecond value fails; it never wraps or clamps.
    pub fn from_unix_duration(
        elapsed: Duration,
    ) -> Result<Self, SelfEvolutionSelectionClockErrorV1> {
        let unix_micros = u64::try_from(elapsed.as_micros())
            .map_err(|_| SelfEvolutionSelectionClockErrorV1::OutOfRange)?;
        Ok(Self { unix_micros })
    }

    /// Floor the same instant to the native Ledger's original millisecond
    /// clock. In particular, this never rounds a sub-millisecond instant into
    /// a future Ledger tick or rewrites a producer's signed timestamps.
    #[must_use]
    pub fn ledger_unix_millis(self) -> u64 {
        self.unix_micros / 1_000
    }

    /// Preserve the original microsecond unit for longitudinal/Selector
    /// admission and later `revalidate_current` calls.
    #[must_use]
    pub fn evidence_unix_micros(self) -> u64 {
        self.unix_micros
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SelfEvolutionSelectionClockErrorV1 {
    BeforeUnixEpoch,
    OutOfRange,
}

impl fmt::Display for SelfEvolutionSelectionClockErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for SelfEvolutionSelectionClockErrorV1 {}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn one_sample_preserves_sub_millisecond_owner_boundaries() {
        for (nanos, expected_micros, expected_millis) in [
            (0, 0, 0),
            (999, 0, 0),
            (1_000, 1, 0),
            (999_999, 999, 0),
            (1_000_000, 1_000, 1),
            (1_999_999, 1_999, 1),
            (2_000_000, 2_000, 2),
        ] {
            let clock =
                SelfEvolutionSelectionClockV1::from_unix_duration(Duration::from_nanos(nanos))
                    .unwrap_or_else(|error| panic!("clock: {error}"));
            assert_eq!(clock.evidence_unix_micros(), expected_micros);
            assert_eq!(clock.ledger_unix_millis(), expected_millis);
        }
    }

    #[test]
    fn large_host_time_is_checked_without_wrapping() {
        let maximum =
            SelfEvolutionSelectionClockV1::from_unix_duration(Duration::from_micros(u64::MAX))
                .unwrap_or_else(|error| panic!("maximum clock: {error}"));
        assert_eq!(maximum.evidence_unix_micros(), u64::MAX);
        let overflow = Duration::from_micros(u64::MAX)
            .checked_add(Duration::from_micros(1))
            .unwrap_or_else(|| panic!("duration capacity"));
        assert_eq!(
            SelfEvolutionSelectionClockV1::from_unix_duration(overflow),
            Err(SelfEvolutionSelectionClockErrorV1::OutOfRange)
        );
    }

    #[test]
    fn pre_epoch_sample_is_rejected() {
        // SystemTime has 100 ns resolution on Windows. Use a representable
        // pre-epoch sample so the fixture cannot round back to UNIX_EPOCH.
        let before = UNIX_EPOCH
            .checked_sub(Duration::from_micros(1))
            .unwrap_or_else(|| panic!("system time capacity"));
        assert!(
            before < UNIX_EPOCH,
            "pre-epoch fixture must precede the epoch"
        );
        assert_eq!(
            SelfEvolutionSelectionClockV1::from_system_time(before),
            Err(SelfEvolutionSelectionClockErrorV1::BeforeUnixEpoch)
        );
    }
}
