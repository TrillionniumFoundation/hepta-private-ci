//! Current admission must retain the sole owner borrow through its operation.

use codex_hepta_types::Digest32;

use super::LedgerWriter;
use super::ProductionLedgerError;

impl LedgerWriter {
    /// Return the current head only when the independent witness acknowledges
    /// the complete backend frontier, including segment and sealing identity.
    /// This read neither advances the witness nor repairs an unacknowledged
    /// commit. A caller must retain this writer borrow through its admission.
    pub fn acknowledged_head_digest(&self) -> Result<Digest32, ProductionLedgerError> {
        let frontier = self.backend.frontier()?;
        if self.witness.frontier()? != frontier {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(frontier.anchor.chain_digest)
    }
}
