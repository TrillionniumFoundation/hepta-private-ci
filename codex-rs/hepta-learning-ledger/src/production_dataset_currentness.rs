//! Acknowledged-frontier gate for current dataset use.
//!
//! A one-record witness lag is a supported recovery state, not current training
//! input. These read-only checks never acknowledge, repair, truncate or replay
//! an append; the original authenticated append/recovery path remains available.

use super::LedgerWriter;
use super::ProductionLedgerError;
use super::validate_witness_state;

impl LedgerWriter {
    pub(super) fn require_acknowledged_dataset_frontier(
        &self,
    ) -> Result<(), ProductionLedgerError> {
        let ledger = self.backend.frontier()?;
        let witness = self.witness.frontier()?;
        let lag = validate_witness_state(self.backend.core()?.records(), ledger, witness)?;
        if lag != 0 {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(())
    }
}
