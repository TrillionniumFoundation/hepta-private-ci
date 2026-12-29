//! Credit stays on the same admitted learning owner as Decision and Outcome.
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn append_terminal_credit(
        &self,
        predecessor: Digest32,
        batch: CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let receipt = self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            Ok(writer.append_credit_batch(predecessor, batch, evidence, now)?)
        })??;
        Ok(Reply::Append(Box::new(receipt)))
    }

    pub(super) fn read_terminal_credit(
        &self,
        predecessor: Digest32,
        batch: &CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let receipt = self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            // Original evidence identifies a past record. Never issue a current grant.
            Ok(writer.historical_credit_receipt(predecessor, batch, evidence)?)
        })??;
        Ok(Reply::HistoricalAppend(receipt.map(Box::new)))
    }
}
