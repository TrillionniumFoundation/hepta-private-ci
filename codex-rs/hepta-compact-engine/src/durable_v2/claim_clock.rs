use codex_hepta_contracts::AuthorityClock;

use super::DurableCompactionError;

enum ClockSource<'a> {
    Authority(&'a dyn AuthorityClock),
    // Compatibility methods still accept one explicit whole-second timestamp.
    // They never advertise that fixed input as a freshly sampled trusted clock.
    SuppliedSeconds(u64),
}

pub(in crate::durable_v2) struct ClaimOperationClockV3<'a> {
    source: ClockSource<'a>,
    last_milliseconds: Option<u64>,
}

impl<'a> ClaimOperationClockV3<'a> {
    pub(in crate::durable_v2) fn authority(clock: &'a dyn AuthorityClock) -> Self {
        Self {
            source: ClockSource::Authority(clock),
            last_milliseconds: None,
        }
    }

    pub(super) fn supplied_seconds(seconds: u64) -> Self {
        Self {
            source: ClockSource::SuppliedSeconds(seconds),
            last_milliseconds: None,
        }
    }

    pub(in crate::durable_v2) fn sample_seconds(&mut self) -> Result<u64, DurableCompactionError> {
        let milliseconds = match self.source {
            ClockSource::Authority(clock) => clock
                .now_unix_ms()
                .map_err(|_| DurableCompactionError::ClockUnavailable)?,
            ClockSource::SuppliedSeconds(seconds) => return Ok(seconds),
        };
        if self
            .last_milliseconds
            .is_some_and(|previous| milliseconds < previous)
        {
            return Err(DurableCompactionError::ClockRollback);
        }
        self.last_milliseconds = Some(milliseconds);
        // Deadlines are exclusive whole seconds; retain the original full-ms
        // sample above so rollback inside one second is not hidden by flooring.
        Ok(milliseconds / 1_000)
    }
}
