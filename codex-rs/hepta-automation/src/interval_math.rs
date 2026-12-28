//! Fixed-interval arithmetic at the original owner transaction boundaries.
use crate::AutomationError;

#[cfg(any(feature = "hia-native", test))]
#[path = "interval_math_native.rs"]
mod native;
#[cfg(any(not(feature = "hia-native"), test))]
#[path = "interval_math_oracle.rs"]
mod oracle;

pub(crate) fn baseline(scheduled_for_ms: u64, interval: u64) -> Result<u64, AutomationError> {
    #[cfg(feature = "hia-native")]
    {
        native::value(
            native::Step::Baseline,
            [scheduled_for_ms, interval, 0, 0, 0],
        )
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::baseline(scheduled_for_ms, interval)
    }
}

pub(crate) fn first_after(
    baseline: u64,
    interval: u64,
    now_ms: u64,
) -> Result<u64, AutomationError> {
    #[cfg(feature = "hia-native")]
    {
        native::value(native::Step::FirstAfter, [baseline, interval, now_ms, 0, 0])
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::first_after(baseline, interval, now_ms)
    }
}

pub(crate) fn latest_not_after(
    baseline: u64,
    interval: u64,
    now_ms: u64,
) -> Result<u64, AutomationError> {
    #[cfg(feature = "hia-native")]
    {
        native::value(
            native::Step::LatestNotAfter,
            [baseline, interval, now_ms, 0, 0],
        )
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::latest_not_after(baseline, interval, now_ms)
    }
}

pub(crate) fn initial_catch_up_remaining(
    baseline: u64,
    interval: u64,
    observed_at_ms: u64,
    max_occurrences: u16,
) -> Result<u16, AutomationError> {
    #[cfg(feature = "hia-native")]
    {
        u16::try_from(native::value(
            native::Step::InitialCatchUp,
            [
                baseline,
                interval,
                observed_at_ms,
                u64::from(max_occurrences),
                0,
            ],
        )?)
        .map_err(|_| AutomationError::Corrupt)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::initial_catch_up_remaining(baseline, interval, observed_at_ms, max_occurrences)
    }
}

#[cfg(test)]
#[path = "interval_math_tests.rs"]
mod tests;
