//! Credit shares the terminal ledger owner. No new transport, signer or issuer.

use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Retain the ledger identity and all three inputs until an admitted Credit has been reconciled.
#[derive(Clone)]
pub struct SharedTerminalCreditV1 {
    pub ledger_binding_digest: Digest32,
    pub predecessor: Digest32,
    pub batch: CreditAllocationBatchV1,
    pub evidence: SignedLearningEvidenceV1,
}

pub(super) enum Operation {
    Append,
    Inspect,
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn execute_credit(
        &self,
        operation: Operation,
        intent: SharedTerminalCreditV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let SharedTerminalCreditV1 {
            ledger_binding_digest,
            predecessor,
            batch,
            evidence,
        } = intent;
        self.learning
            .with_writer(|writer| -> Result<Reply, Error> {
                Self::require_admission(state, cancellation)?;
                if ledger_binding_digest.is_zero()
                    || writer.ledger_binding_digest() != ledger_binding_digest
                {
                    return Err(Error::Binding("credit ledger owner"));
                }
                match operation {
                    Operation::Append => {
                        // Queue time and the synchronous writer lock both consume the lease.
                        let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
                        let receipt =
                            writer.append_credit_batch(predecessor, batch, &evidence, now)?;
                        Ok(Reply::Append(Box::new(receipt)))
                    }
                    Operation::Inspect => {
                        let receipt =
                            writer.historical_credit_receipt(predecessor, &batch, &evidence)?;
                        Ok(Reply::HistoricalAppend(receipt.map(Box::new)))
                    }
                }
            })?
    }
}
