//! Opt-in complete terminal results for bound calibrated single-root owners.
//!
//! Results are historical DENY_ALL data. They do not reconstitute private
//! preparations, current model authority, Memory admissions or delivery leases.

use super::*;
use crate::NeuronTerminalStoreErrorV1;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::terminal_store::NeuronTerminalRecordV1;
use codex_hepta_types::StableId;

#[path = "runtime_terminal_transaction.rs"]
mod publication;
#[path = "runtime_terminal_recovery.rs"]
mod recovery;
pub(super) use publication::publish_terminal;

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Read the exact finalized result without running a model, writing a
    /// journal, repairing a file or advancing the witness. The opt-in terminal
    /// constructors must already have established complete physical history.
    /// The host still supplies any required current authorization for delivery.
    pub fn query_terminal_result(
        &mut self,
        tick_id: &StableId,
        input_digest: Digest32,
    ) -> Result<Option<NeuronRuntimeOutputV1>, NeuronRuntimeError> {
        let terminals = self
            .terminals
            .as_mut()
            .ok_or(NeuronTerminalStoreErrorV1::Disabled)?;
        terminals.ensure_ready()?;
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        let current = self.journal.current_anchor()?;
        if self.witness.current()? != current {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let records = terminals.records()?;
        if records.last().map(|record| record.next) != current {
            return match current {
                Some(anchor) => Err(NeuronRuntimeError::CommittedResultUnavailable { anchor }),
                None => Err(NeuronTerminalStoreErrorV1::Conflict.into()),
            };
        }
        let Some(record) = records.iter().find(|record| &record.tick_id == tick_id) else {
            return Ok(None);
        };
        if record.input_digest != input_digest {
            return Err(NeuronTerminalStoreErrorV1::Conflict.into());
        }
        if !self.journal.contains_anchor(record.next)? {
            return Err(NeuronRuntimeError::CommittedResultUnavailable {
                anchor: record.next,
            });
        }
        Ok(Some(record.output.clone()))
    }

    pub(super) fn apply_terminal_tick(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if let Some(anchor) = self.pending.as_ref().map(|pending| pending.next) {
            self.verify_terminal_pending()?;
            return self.reconcile_pending_tick(&input, anchor);
        }
        // Validate the exact input before checking capacity. No model executes
        // until the physical terminal file and original journal/witness
        // preflight have both been checked.
        self.model_request(&input)?;
        self.terminals
            .as_mut()
            .ok_or(NeuronTerminalStoreErrorV1::Disabled)?
            .ensure_new(&input.tick_id)?;
        let prepared = self.prepare_model(model, input)?;
        self.commit_terminal_prepared(prepared)
    }

    pub(super) fn verify_terminal_pending(&mut self) -> Result<(), NeuronRuntimeError> {
        let Some(terminals) = self.terminals.as_mut() else {
            return Ok(());
        };
        terminals.ensure_ready()?;
        let pending = self
            .pending
            .as_ref()
            .ok_or(NeuronRuntimeError::PendingReconciliation)?;
        let exact = terminals.records()?.last().is_some_and(|record| {
            record.input_digest == pending.input_digest
                && record.expected == pending.expected
                && record.next == pending.next
                && record.output == pending.output
        });
        if !exact {
            terminals.poison();
            return Err(NeuronTerminalStoreErrorV1::Conflict.into());
        }
        Ok(())
    }

    pub(super) fn ensure_terminal_single_segment(&self) -> Result<(), NeuronRuntimeError> {
        if self.terminals.is_some() {
            return Err(NeuronTerminalStoreErrorV1::UnsupportedSegment.into());
        }
        Ok(())
    }
}

/// Rebuild all deterministic fields under the existing full profile. Historical
/// elapsed time is a private owner's retained observation, not a new timing
/// attestation. Rebuilding with that final cut enforces the current p99 rule.
pub(super) fn validate_terminal_output(
    config: &NeuronRuntimeConfigV1,
    record: &NeuronTerminalRecordV1,
    checkpoint: &SparseCheckpoint,
    receipt: &SparseSignalReceipt,
) -> Result<(), NeuronRuntimeError> {
    let input = &record.input;
    if input.semantic_digest()? != record.input_digest
        || input.tick_id != record.tick_id
        || input.feature_vector_q24.len() != config.input_feature_dimension
        || input.logical_sequence != record.next.sequence
        || input.checkpoint_digest != receipt.checkpoint_before
        || record.sparse_tick.scope_digest != subject_scope_digest(&input.subject_id)?
        || record.sparse_tick.objective_digest != input.objective_digest
        || record.sparse_tick.ndu_digest != input.ndu_snapshot_digest
        || record.sparse_tick.body_digest != body_digest(config, input)
        || record.sparse_tick.input_digest != record.input_digest
        || record.sparse_tick.sequence != input.logical_sequence
        || record.sparse_tick.monotonic_micros != input.monotonic_time_micros
        || checkpoint.sequence() != record.next.sequence
        || checkpoint.digest() != record.next.checkpoint_digest
        || receipt.config_digest != config.native_config_digest
        || receipt.checkpoint_before
            != record
                .expected
                .map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest)
        || receipt.checkpoint_after != record.next.checkpoint_digest
    {
        return Err(NeuronTerminalStoreErrorV1::Corrupt.into());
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
    let rebuilt = super::output::prepare_output(
        config,
        input,
        &model,
        checkpoint,
        receipt,
        record.output.tick.resource_receipt.execution_micros,
    )?;
    if rebuilt != record.output {
        return Err(NeuronTerminalStoreErrorV1::Corrupt.into());
    }
    Ok(())
}
