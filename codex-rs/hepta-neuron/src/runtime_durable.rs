//! Exact operation replay under the current journal, binding and witness owner.

use super::*;
use crate::OperationStoreError;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::operation_store::NeuronPreparedOperationV1;
use codex_hepta_types::StableId;

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Read the exact durable result, or reconcile its already prepared commit.
    /// This never invokes a model. Legacy constructors have no operation store.
    pub fn query_result(
        &mut self,
        tick_id: &StableId,
        input_digest: Digest32,
    ) -> Result<Option<NeuronRuntimeOutputV1>, NeuronRuntimeError> {
        if self.operations.is_none() {
            return Err(OperationStoreError::ContextMismatch.into());
        }
        self.reconcile_durable_frontier()?;
        let operations = self
            .operations
            .as_ref()
            .ok_or(OperationStoreError::Corrupt)?;
        let Some(record) = operations.find(tick_id) else {
            return Ok(None);
        };
        if record.input_digest != input_digest {
            return Err(OperationStoreError::Conflict.into());
        }
        let acknowledged = self
            .witness
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if !operations.is_descendant(record.next, acknowledged)
            || self.journal.current_anchor()? != Some(acknowledged)
        {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        Ok(Some(record.output.clone()))
    }

    pub(super) fn reconcile_durable_frontier(
        &mut self,
    ) -> Result<Option<NeuronRuntimeOutputV1>, NeuronRuntimeError> {
        let Some(operations) = self.operations.as_ref() else {
            return Ok(None);
        };
        if self.durable_chain_pending {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        operations.ensure_healthy()?;
        let current = self.journal.current_anchor()?;
        let witnessed = self.witness.current()?;
        let Some(record) = operations.latest().cloned() else {
            if current.is_some() || witnessed.is_some() {
                return Err(OperationStoreError::Conflict.into());
            }
            self.operations
                .as_mut()
                .ok_or(OperationStoreError::Corrupt)?
                .finish_recovery()?;
            return Ok(None);
        };
        if current == record.expected {
            // An operation record may finish an unacknowledged successor. It
            // must never reconstruct history already acknowledged elsewhere.
            if witnessed == Some(record.next) {
                return Err(JournalError::AcknowledgedHistoryMissing.into());
            }
            if witnessed != record.expected {
                return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
            }
            let before = record
                .expected
                .map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest);
            let (checkpoint, receipt) = self.journal.preview(before, &record.sparse_tick)?;
            validate_prepared_output(&self.config, &record, &checkpoint, &receipt)?;
            self.operations
                .as_mut()
                .ok_or(OperationStoreError::Corrupt)?
                .finish_recovery()?;
            let committed = self.journal.commit(before, &record.sparse_tick)?;
            if committed != receipt {
                return Err(OperationStoreError::Corrupt.into());
            }
        } else if current == Some(record.next) {
            if witnessed != record.expected && witnessed != Some(record.next) {
                return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
            }
            let checkpoint = self
                .journal
                .current()?
                .ok_or(OperationStoreError::Corrupt)?;
            let receipt = checkpoint
                .receipt_for_operation(
                    self.config.native_config_digest,
                    record
                        .expected
                        .map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest),
                    &record.sparse_tick,
                )
                .map_err(JournalError::Mechanism)?;
            validate_prepared_output(&self.config, &record, checkpoint, &receipt)?;
            self.operations
                .as_mut()
                .ok_or(OperationStoreError::Corrupt)?
                .finish_recovery()?;
        } else {
            return Err(OperationStoreError::Conflict.into());
        }
        let observed = self.witness.current()?;
        if observed != Some(record.next) {
            if observed != record.expected {
                return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
            }
            if let Err(error) = self.witness.compare_and_swap(record.expected, record.next)
                && self.witness.current().ok() != Some(Some(record.next))
            {
                return Err(NeuronRuntimeError::WitnessAfterCommit {
                    anchor: record.next,
                    error,
                });
            }
        }
        self.pending = None;
        Ok(Some(record.output))
    }
}

pub(super) fn validate_prepared_output(
    config: &NeuronRuntimeConfigV1,
    record: &NeuronPreparedOperationV1,
    checkpoint: &SparseCheckpoint,
    receipt: &SparseSignalReceipt,
) -> Result<(), NeuronRuntimeError> {
    if checkpoint.sequence() != record.next.sequence
        || checkpoint.digest() != record.next.checkpoint_digest
        || receipt.config_digest != config.native_config_digest
        || receipt.checkpoint_before
            != record
                .expected
                .map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest)
        || receipt.checkpoint_after != record.next.checkpoint_digest
    {
        return Err(OperationStoreError::Corrupt.into());
    }
    let model = NeuronModelOutputV1 {
        encoder_digest: config.encoder_digest,
        head_digest: config.head_digest,
        output_digest: canonical_model_output_digest_v1(
            &record.sparse_tick.drive_q24,
            &record.sparse_tick.prediction_q24,
            &record.output.model_runtime,
        )?,
        drive_q24: record.sparse_tick.drive_q24.clone(),
        prediction_q24: record.sparse_tick.prediction_q24.clone(),
        queue_age_micros: record.output.tick.resource_receipt.queue_age_micros,
        transient_allocation_bytes: record
            .output
            .tick
            .resource_receipt
            .transient_allocation_bytes,
        runtime_receipt: record.output.model_runtime.clone(),
    };
    validate_model_output(config, &model)?;
    let rebuilt = output::build_output(
        config,
        &record.tick_id,
        record.next.sequence,
        &model,
        receipt,
        checkpoint,
        record.output.tick.resource_receipt.execution_micros,
    )?;
    if rebuilt != record.output {
        return Err(OperationStoreError::Corrupt.into());
    }
    Ok(())
}

/// Validate every replayable result under the full V2 tuple before repairing
/// local files. A frame checksum alone cannot establish receipt semantics.
pub(super) fn validate_operation_history(
    binding: &crate::NeuronRuntimeBindingV2,
    scope: JournalScope,
    operations: &crate::operation_store::NeuronOperationStore,
) -> Result<(), NeuronRuntimeError> {
    let mut previous: Option<SparseCheckpoint> = None;
    for record in operations.records()? {
        if record.sparse_tick.scope_digest != scope.scope_digest
            || record.sparse_tick.objective_digest != scope.objective_digest
            || record.expected
                != previous.as_ref().map(|checkpoint| JournalAnchor {
                    sequence: checkpoint.sequence(),
                    checkpoint_digest: checkpoint.digest(),
                })
        {
            return Err(OperationStoreError::Conflict.into());
        }
        let (checkpoint, receipt) =
            crate::sparse_tick(&binding.native, &record.sparse_tick, previous.as_ref())
                .map_err(JournalError::Mechanism)?;
        validate_prepared_output(&binding.config, record, &checkpoint, &receipt)?;
        previous = Some(checkpoint);
    }
    Ok(())
}
