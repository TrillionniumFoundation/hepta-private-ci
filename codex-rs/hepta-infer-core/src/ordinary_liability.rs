//! Ordinary request terminal-space accounting on the existing durable owner.
//! The original 16/12/8/4 KiB obligations neither authorize an external effect
//! nor replace native, generation or feature-family reservations.
use super::DurableInferenceControl;
use super::Error;
use super::MAX_JOURNAL_BYTES;
use super::RequestRecord;
use super::RequestState;

const LEGACY_TERMINAL_HEADROOM_BYTES: u64 = 16 * 1024;

pub(super) fn legacy_record_headroom(record: &RequestRecord) -> u64 {
    match record.state {
        RequestState::Pending => LEGACY_TERMINAL_HEADROOM_BYTES,
        RequestState::Reserved => 12 * 1024,
        RequestState::Assigned => 8 * 1024,
        RequestState::Cancelling => 4 * 1024,
        RequestState::Completed
        | RequestState::Failed
        | RequestState::Cancelled
        | RequestState::Indeterminate => 0,
    }
}

impl DurableInferenceControl {
    pub(super) fn replacement_fits_with_ordinary_headroom(
        &self,
        next_bytes: u64,
        required_without_ordinary: u64,
    ) -> Result<bool, Error> {
        let required = required_without_ordinary
            .checked_add(self.ordinary_reserved_bytes)
            .ok_or(Error::ArithmeticOverflow)?;
        // Keep every pre-existing family limit. Only liability newly recovered
        // from an older ordinary WAL may remain overcommitted while that same
        // history shrinks; replacement cannot create additional byte pressure.
        Ok(required_without_ordinary <= MAX_JOURNAL_BYTES
            && (required <= MAX_JOURNAL_BYTES || next_bytes <= self.journal_bytes))
    }
}
