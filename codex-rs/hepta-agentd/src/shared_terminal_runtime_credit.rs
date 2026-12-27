//! Typed credit operations on the already configured terminal learning owner.

use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

pub(super) enum Operation {
    Append,
    Inspect,
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn credit(
        &self,
        operation: Operation,
        predecessor: Digest32,
        batch: CreditAllocationBatchV1,
        evidence: &SignedLearningEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        self.learning
            .with_writer(|writer| -> Result<Reply, Error> {
                Self::require_admission(state, cancellation)?;
                match operation {
                    Operation::Append => {
                        // The producer waited for the queue and then this same writer.
                        let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
                        let receipt =
                            writer.append_credit_batch(predecessor, batch, evidence, now)?;
                        Ok(Reply::Append(Box::new(receipt)))
                    }
                    Operation::Inspect => {
                        let receipt =
                            writer.historical_credit_receipt(predecessor, &batch, evidence)?;
                        Ok(Reply::HistoricalAppend(receipt.map(Box::new)))
                    }
                }
            })?
    }
}
