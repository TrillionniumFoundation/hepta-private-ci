use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LearningLedger;
use crate::AuthenticatedInputReservationRecordV1;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecord;

impl LearningLedger {
    /// Return the original reservation, including revoked history. This is a
    /// read-only fact, never an execution capability or current authorization.
    /// The permanent index is rebuilt from the full original chain on recovery.
    pub fn historical_input_reservation(
        &self,
        episode_id: &StableId,
    ) -> Result<Option<&LedgerRecord>, LedgerError> {
        let Some(record_id) = self.input_reservations.get(episode_id) else {
            return Ok(None);
        };
        let record = self
            .record_by_id(record_id)?
            .ok_or(LedgerError::InternalInvariant)?;
        match &record.event {
            LedgerEvent::AuthenticatedInputReservationV1(value)
                if &value.episode_id == episode_id =>
            {
                Ok(Some(record))
            }
            _ => Err(LedgerError::InternalInvariant),
        }
    }

    pub(super) fn validate_input_reservation(
        &self,
        value: &AuthenticatedInputReservationRecordV1,
    ) -> Result<(), LedgerError> {
        if self.decisions.contains_key(&value.episode_id) {
            return Err(LedgerError::EpisodeAlreadyExists(
                value.episode_id.to_string(),
            ));
        }
        if self.input_reservations.contains_key(&value.episode_id) {
            return Err(LedgerError::InputReservationAlreadyExists(
                value.episode_id.to_string(),
            ));
        }
        let head = self
            .records
            .last()
            .map_or(Digest32::ZERO, |r| r.chain_digest);
        if value.context.predecessor_chain_digest != head {
            return Err(LedgerError::InputReservationBinding);
        }
        Ok(())
    }
}
