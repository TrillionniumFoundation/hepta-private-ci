//! Per-checkpoint test injection at the four original I/O boundaries.
//! This module and every call to it are compiled only for Unix tests.

use std::sync::atomic::AtomicU8;
use std::sync::atomic::Ordering;

use crate::AuthBusAuthorityError;

#[derive(Clone, Copy)]
pub(crate) enum CheckpointStage {
    Disabled = 0,
    TemporaryCreated = 1,
    BytesWritten = 2,
    FileSynced = 3,
    Renamed = 4,
}

pub(super) fn check(fault: &AtomicU8, stage: CheckpointStage) -> Result<(), AuthBusAuthorityError> {
    if fault.load(Ordering::SeqCst) == stage as u8 {
        return Err(AuthBusAuthorityError::Storage(format!(
            "injected checkpoint I/O failure at stage {}",
            stage as u8
        )));
    }
    Ok(())
}
