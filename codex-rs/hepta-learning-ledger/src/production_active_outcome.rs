//! Narrow current Outcome observation; no repair, append or admission grant.

use super::LedgerEvent;
use super::LedgerRecord;
use super::LedgerWriter;
use super::ProductionLedgerError;
use super::StableId;

impl LedgerWriter {
    /// Read the active authenticated Outcome for this exact record and episode.
    /// The entire current ledger frontier must be independently acknowledged,
    /// including any tail after this row. Corrections and source/Decision
    /// withdrawals are checked by the existing indexed active-record predicate.
    /// Signer validity and source-use permissions remain the consumer's checks.
    pub fn read_active_authenticated_outcome(
        &self,
        record_id: &StableId,
        episode_id: &StableId,
    ) -> Result<&LedgerRecord, ProductionLedgerError> {
        self.require_acknowledged_dataset_frontier()?;
        let record = self.backend.core()?.active_record_by_id(record_id)?;
        match record {
            Some(record)
                if matches!(&record.event, LedgerEvent::AuthenticatedOutcomeV2(value)
                    if &value.record_id == record_id && &value.episode_id == episode_id) =>
            {
                Ok(record)
            }
            _ => Err(ProductionLedgerError::Binding(
                "active authenticated Outcome record/episode",
            )),
        }
    }
}
