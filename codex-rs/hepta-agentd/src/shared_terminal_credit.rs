//! Conserved credit through the existing terminal owner's one ledger writer.

use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalClockV1;
use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use crate::AgentdState;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn append_credit(
        &self,
        binding: Digest32,
        predecessor: Digest32,
        batch: CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let receipt = self.learning.with_writer(|writer| -> Result<_, Error> {
            // Recheck after the real owner lock; queue or lock waiting cannot
            // extend admission or the original allocator's validity window.
            Self::require_admission(state, cancellation)?;
            if binding == Digest32::ZERO || writer.binding_digest() != binding {
                return Err(Error::Binding("credit ledger owner"));
            }
            Ok(writer.append_credit_batch(
                predecessor,
                batch,
                evidence,
                SharedTerminalClockV1::NativeMilliseconds.now()?,
            )?)
        })??;
        Ok(Reply::Append(Box::new(receipt)))
    }

    pub(super) fn historical_credit(
        &self,
        binding: Digest32,
        predecessor: Digest32,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let receipt = self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            if binding == Digest32::ZERO || writer.binding_digest() != binding {
                return Err(Error::Binding("credit ledger owner"));
            }
            // No clock, append, trust refresh, witness advance or automatic
            // training follows historical reconciliation of the original intent.
            Ok(writer.historical_credit_receipt(predecessor, batch, evidence)?)
        })??;
        Ok(Reply::HistoricalAppend(receipt.map(Box::new)))
    }
}
