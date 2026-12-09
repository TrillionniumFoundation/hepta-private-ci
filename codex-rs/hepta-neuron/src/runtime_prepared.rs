//! Owner-incarnation-bound preparation over the existing journal and witness.

use std::sync::Arc;
use std::sync::Weak;
use std::time::Instant;

use codex_hepta_types::Digest32;

use super::NeuronRuntime;
use super::PendingWitness;
use crate::InferenceControlModelPort;
use crate::JournalAnchor;
use crate::JournalError;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::SparseTick;
use crate::runtime_types::*;

/// Unpublished computation from one live runtime and its actual model adapter.
/// Fields are private; this token cannot be cloned, decoded or constructed from
/// a checkpoint. Reopening even the same journal creates a different owner.
/// Dropping a token performs no journal or witness operation.
pub struct PreparedNeuronTickV1 {
    pub(super) inference_nonce: Option<u64>,
    owner: Weak<()>,
    config: NeuronRuntimeConfigV1,
    input: NeuronTickInputV1,
    expected_anchor: Option<JournalAnchor>,
    model: NeuronModelOutputV1,
    tick: SparseTick,
    checkpoint: SparseCheckpoint,
    receipt: SparseSignalReceipt,
    output: NeuronRuntimeOutputV1,
}

impl PreparedNeuronTickV1 {
    pub fn input(&self) -> &NeuronTickInputV1 {
        &self.input
    }

    pub fn checkpoint(&self) -> &SparseCheckpoint {
        &self.checkpoint
    }

    pub fn sparse_receipt(&self) -> &SparseSignalReceipt {
        &self.receipt
    }

    /// Provisional measurements omit journal publication time. Neither this
    /// receipt nor its checkpoint is a durable acknowledgement. Journal bytes
    /// and write amplification are projected commit sizes until publication.
    pub fn preview(&self) -> &NeuronRuntimeOutputV1 {
        &self.output
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Execute and validate the configured inference-control feature adapter,
    /// then compute a successor without advancing durable state or witness.
    pub fn prepare_with_inference_control(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        self.prepare_model(model, input)
    }

    pub(super) fn prepare_model(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        self.inference.require_idle()?;
        let (request, expected_anchor) = self.preflight(&input)?;
        let started = Instant::now();
        let model = model.execute(&request)?;
        self.prepare_output_for_request(input, &request, expected_anchor, model, started)
    }

    pub(super) fn prepare_output_for_request(
        &self,
        input: NeuronTickInputV1,
        request: &NeuronModelRequestV1,
        expected_anchor: Option<JournalAnchor>,
        model: NeuronModelOutputV1,
        started: Instant,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        validate_model_output(&self.config, &model)?;
        let tick = SparseTick {
            scope_digest: subject_scope_digest(&input.subject_id)?,
            objective_digest: input.objective_digest,
            ndu_digest: input.ndu_snapshot_digest,
            body_digest: body_digest(&self.config, &input),
            input_digest: request.input_digest,
            sequence: input.logical_sequence,
            monotonic_micros: input.monotonic_time_micros,
            drive_q24: model.drive_q24.clone(),
            prediction_q24: model.prediction_q24.clone(),
        };
        let (checkpoint, receipt) = self.journal.preview(input.checkpoint_digest, &tick)?;
        let execution_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let output = super::output::prepare_output(
            &self.config,
            &input,
            &model,
            &checkpoint,
            &receipt,
            execution_micros,
        )?;
        Ok(PreparedNeuronTickV1 {
            inference_nonce: None,
            owner: Arc::downgrade(&self.owner_incarnation),
            config: self.config.clone(),
            input,
            expected_anchor,
            model,
            tick,
            checkpoint,
            receipt,
            output,
        })
    }

    /// Consume a preparation owned by this live runtime. The host must repeat
    /// its current-use authorization immediately before this call. Identity,
    /// request, frontier and witness are rechecked without another model call.
    /// Journal/witness uncertainty retains the original recovery protocol.
    pub fn commit_prepared(
        &mut self,
        prepared: PreparedNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let started = Instant::now();
        if !Weak::ptr_eq(&prepared.owner, &Arc::downgrade(&self.owner_incarnation))
            || prepared.config != self.config
        {
            return Err(NeuronRuntimeError::PreparedOwnerMismatch);
        }
        self.inference.check_commit(prepared.inference_nonce)?;
        let (request, expected_anchor) = self.preflight(&prepared.input)?;
        if request.input_digest != prepared.tick.input_digest
            || expected_anchor != prepared.expected_anchor
        {
            return Err(NeuronRuntimeError::PreparedInputMismatch);
        }
        validate_model_output(&self.config, &prepared.model)?;
        self.inference
            .check_before_journal(prepared.inference_nonce)?;
        let receipt = self
            .journal
            .commit(prepared.input.checkpoint_digest, &prepared.tick)?;
        // Durable journal advancement transfers any CAS uncertainty to the
        // existing pending-witness reconciliation protocol.
        self.inference.journal_advanced();
        // The private token and exact frontier bind the deterministic preview
        // to this recomputation. No caller-controlled checkpoint is imported.
        let mut output = prepared.output;
        // Preserve V1 accounting: model, kernel and journal work up to witness
        // CAS. This excludes CAS/reconciliation latency and the Ready wait.
        output.tick.resource_receipt.execution_micros = output
            .tick
            .resource_receipt
            .execution_micros
            .saturating_add(u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX));
        if output.tick.resource_receipt.execution_micros
            > self.config.resource_envelope.p99_latency_micros
        {
            output.tick.abstain = true;
            output.signal.abstain = true;
        }
        let next_anchor = JournalAnchor {
            sequence: prepared.input.logical_sequence,
            checkpoint_digest: receipt.checkpoint_after,
        };
        if let Err(error) = self.witness.compare_and_swap(expected_anchor, next_anchor) {
            self.pending = Some(PendingWitness {
                input_digest: request.input_digest,
                expected: expected_anchor,
                next: next_anchor,
                output,
            });
            return Err(NeuronRuntimeError::WitnessAfterCommit {
                anchor: next_anchor,
                error,
            });
        }
        Ok(output)
    }

    /// Reconcile only a journal publication already retained as pending by
    /// this owner. The caller must revalidate current maintenance authority.
    /// No model executes and no journal frame is appended. The exact original
    /// input and expected anchor are required; errors leave pending untouched.
    pub fn reconcile_pending_tick(
        &mut self,
        input: &NeuronTickInputV1,
        expected_anchor: JournalAnchor,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let pending = self
            .pending
            .clone()
            .ok_or(NeuronRuntimeError::NoPendingReconciliation)?;
        if self.model_request(input)?.input_digest != pending.input_digest
            || pending.next != expected_anchor
        {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        if self.current_anchor()? != Some(expected_anchor) {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        match self
            .witness
            .compare_and_swap(pending.expected, pending.next)
        {
            Ok(()) => {
                self.pending = None;
                Ok(pending.output)
            }
            Err(error) => Err(NeuronRuntimeError::WitnessAfterCommit {
                anchor: pending.next,
                error,
            }),
        }
    }

    pub(super) fn preflight(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<(NeuronModelRequestV1, Option<JournalAnchor>), NeuronRuntimeError> {
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        let request = self.model_request(input)?;
        let current = self.journal.current()?;
        let expected_checkpoint = current.map_or(Digest32::ZERO, SparseCheckpoint::digest);
        if input.checkpoint_digest != expected_checkpoint {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        self.journal.verify_owner_context(
            subject_scope_digest(&input.subject_id)?,
            input.objective_digest,
        )?;
        if let Some(checkpoint) = current {
            if checkpoint.sequence().checked_add(1) != Some(input.logical_sequence) {
                return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                    crate::SparseError::Sequence,
                )));
            }
            if input.monotonic_time_micros <= checkpoint.monotonic_micros() {
                return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                    crate::SparseError::Clock,
                )));
            }
            if checkpoint.body_digest() != body_digest(&self.config, input) {
                return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                    crate::SparseError::ScopeDrift,
                )));
            }
        } else if input.logical_sequence != 1 {
            return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                crate::SparseError::Sequence,
            )));
        }
        if self.journal.remaining_capacity()? == 0 {
            return Err(NeuronRuntimeError::Journal(JournalError::Capacity));
        }
        let expected_anchor = current.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        });
        if self.witness.current()? != expected_anchor {
            return Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict));
        }
        Ok((request, expected_anchor))
    }
}
