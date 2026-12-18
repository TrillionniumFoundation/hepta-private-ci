//! One active connection for each fixed Root lane, without a lock queue.
use super::HostAuthorityLane;
use codex_hepta_contracts::HostIssuerTransportError;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::time::Instant;

pub(super) struct LaneAdmission {
    lanes: [Mutex<()>; 5],
}

impl LaneAdmission {
    pub(super) fn new() -> Self {
        Self {
            lanes: std::array::from_fn(|_| Mutex::new(())),
        }
    }

    pub(super) fn enter(
        &self,
        lane: HostAuthorityLane,
        end: Instant,
    ) -> Result<MutexGuard<'_, ()>, HostIssuerTransportError> {
        check_frame_deadline(end)?;
        let index = match lane {
            HostAuthorityLane::Observation => 0,
            HostAuthorityLane::Issuer => 1,
            HostAuthorityLane::Checkpoint => 2,
            HostAuthorityLane::DeviceConsumerFrontier => 3,
            HostAuthorityLane::NotesConsumerFrontier => 4,
        };
        let guard = self.lanes[index]
            .try_lock()
            .map_err(|_| HostIssuerTransportError::Unavailable)?;
        check_frame_deadline(end)?;
        Ok(guard)
    }
}

pub(super) fn check_frame_deadline(end: Instant) -> Result<(), HostIssuerTransportError> {
    if Instant::now() >= end {
        return Err(HostIssuerTransportError::DeadlineElapsed);
    }
    Ok(())
}

#[cfg(test)]
#[path = "authority_host_lane_admission_tests.rs"]
mod tests;
