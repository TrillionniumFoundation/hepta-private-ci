//! Owner-incarnation-bound preparation over the existing journal and witness.

use std::sync::Arc;
use std::sync::Weak;
use std::time::Instant;

use codex_hepta_types::Digest32;

use super::NeuronRuntime;
use super::PendingWitness;
use super::transaction::PreparedPublication;
use crate::JournalAnchor;
use crate::JournalError;
use crate::SparseCheckpoint;
use crate::SparseTick;
use crate::runtime_types::*;

/// Unpublished computation from one live runtime and its actual model adapter.
/// Fields are private; this token cannot be cloned, decoded or constructed from
/// a checkpoint. Reopening even the same journal creates a different owner.
/// Preparation already executes the model. Dropping a token performs no journal
/// or witness operation, but does not undo or refund that computation.
pub struct PreparedNeuronTickV1 {
    owner: Weak<()>,
    config: NeuronRuntimeConfigV1,
    input: NeuronTickInputV1,
    expected_anchor: Option<JournalAnchor>,
    model: NeuronModelOutputV1,
    tick: SparseTick,
    #[cfg(test)]
    checkpoint: SparseCheckpoint,
    output: NeuronRuntimeOutputV1,
}

impl PreparedNeuronTickV1 {
    /// Inspect the original input without changing the prepared computation.
    pub fn input(&self) -> &NeuronTickInputV1 {
        &self.input
    }

    #[cfg(test)]
    pub(super) fn checkpoint(&self) -> &SparseCheckpoint {
        &self.checkpoint
    }

    /// Provisional measurements omit journal publication time. Neither this
    /// receipt nor its checkpoint is a durable acknowledgement. Journal bytes
    /// and write amplification are projected commit sizes until publication.
    /// Inspection grants no model-use, signal-use or publication authority.
    pub fn preview(&self) -> &NeuronRuntimeOutputV1 {
        &self.output
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Prepare through the same inference-control receipt adapter as `tick`.
    /// The actual model runs now; dropping the returned token only declines
    /// journal publication and does not refund model work. The host retains
    /// responsibility for model-use and publication authorization.
    /// The token belongs to this live owner. Before `commit_prepared`, the host
    /// must recheck current request authority, deadline and RunStart. A pending
    /// witness must be reconciled through the original tick entry; a new
    /// preparation cannot repeat its model execution.
    pub fn prepare_with_inference_control(
        &mut self,
        model: &mut crate::InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        self.prepare_model(model, input)
    }

    pub(super) fn prepare_model(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        if self.terminals.is_some() {
            if self.pending.is_some() {
                return Err(NeuronRuntimeError::PendingReconciliation);
            }
            self.model_request(&input)?;
            self.terminals
                .as_mut()
                .ok_or(crate::NeuronTerminalStoreErrorV1::Disabled)?
                .ensure_new(&input.tick_id)?;
        }
        let (request, expected_anchor) = self.preflight(&input)?;
        let started = Instant::now();
        let model = model.execute(&request)?;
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
            owner: Arc::downgrade(&self.owner_incarnation),
            config: self.config.clone(),
            input,
            expected_anchor,
            model,
            tick,
            #[cfg(test)]
            checkpoint,
            output,
        })
    }

    /// Consume a preparation within its live runtime. Identity, request,
    /// frontier and witness are rechecked without another model call.
    /// Journal/witness uncertainty retains the original recovery protocol.
    /// The Ready wait remains outside the existing execution-time accounting;
    /// it does not extend the original latency envelope or confer authority.
    pub fn commit_prepared(
        &mut self,
        prepared: PreparedNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if self.terminals.is_some() {
            return self.commit_terminal_prepared(prepared);
        }
        let started = Instant::now();
        if !Weak::ptr_eq(&prepared.owner, &Arc::downgrade(&self.owner_incarnation))
            || prepared.config != self.config
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        let (request, expected_anchor) = self.preflight(&prepared.input)?;
        if request.input_digest != prepared.tick.input_digest
            || expected_anchor != prepared.expected_anchor
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        validate_model_output(&self.config, &prepared.model)?;
        let receipt = self
            .journal
            .commit(prepared.input.checkpoint_digest, &prepared.tick)?;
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
    /// this owner, through the same tick entry point.
    /// No model executes and no journal frame is appended. The exact original
    /// input and expected anchor are required; errors leave pending untouched.
    pub(super) fn reconcile_pending_tick(
        &mut self,
        input: &NeuronTickInputV1,
        expected_anchor: JournalAnchor,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if self.terminals.is_some() {
            self.verify_terminal_pending()?;
        }
        let pending = self
            .pending
            .clone()
            .ok_or(NeuronRuntimeError::PendingReconciliation)?;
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
        self.witness.check_append_capacity()?;
        Ok((request, expected_anchor))
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    pub(super) fn commit_terminal_prepared(
        &mut self,
        prepared: PreparedNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let started = Instant::now();
        if !Weak::ptr_eq(&prepared.owner, &Arc::downgrade(&self.owner_incarnation))
            || prepared.config != self.config
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        let (request, expected_anchor) = self.preflight(&prepared.input)?;
        if request.input_digest != prepared.tick.input_digest
            || expected_anchor != prepared.expected_anchor
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        validate_model_output(&self.config, &prepared.model)?;
        let terminals = self
            .terminals
            .as_mut()
            .ok_or(crate::NeuronTerminalStoreErrorV1::Disabled)?;
        terminals.ensure_new(&prepared.input.tick_id)?;
        super::terminal::publish_terminal(
            &self.config,
            &mut self.journal,
            &mut self.witness,
            &mut self.pending,
            terminals,
            PreparedPublication {
                input: prepared.input,
                input_digest: request.input_digest,
                tick: prepared.tick,
                expected_anchor,
                output: prepared.output,
                started,
                p99_latency_micros: self.config.resource_envelope.p99_latency_micros,
            },
        )
    }
}
