//! Preview and validate the complete observation before appending its frame.

use std::time::Instant;

use codex_hepta_types::Digest32;

use super::NeuronShadowRuntimeV1;
use super::PendingShadowWitness;
use crate::JournalAnchor;
use crate::JournalError;
use crate::SparseCheckpoint;
use crate::SparseTick;
use crate::runtime_shadow_types::NeuronShadowOutputV1;
use crate::runtime_types::*;

impl<W: AnchorWitnessStore> NeuronShadowRuntimeV1<W> {
    /// Execute one admitted model callback. The host owns current-use authority;
    /// this API only produces an uncalibrated, effect-denying observation.
    pub fn tick_shadow(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        if self.pending.is_some() {
            return self.reconcile_pending(&input);
        }
        let (request, expected_anchor) = self.preflight(&input)?;
        let started = Instant::now();
        let model_output = model.execute(&request)?;
        crate::runtime_shadow_types::validate_shadow_model_output(&self.config, &model_output)?;
        let tick = SparseTick {
            scope_digest: subject_scope_digest(&input.subject_id)?,
            objective_digest: input.objective_digest,
            ndu_digest: input.ndu_snapshot_digest,
            body_digest: body_digest_for_profile(
                self.config.head_digest,
                self.config.generation,
                &input,
            ),
            input_digest: request.input_digest,
            sequence: input.logical_sequence,
            monotonic_micros: input.monotonic_time_micros,
            drive_q24: model_output.drive_q24.clone(),
            prediction_q24: model_output.prediction_q24.clone(),
        };
        let (checkpoint, preview) = self.journal.preview(input.checkpoint_digest, &tick)?;
        let execution_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let mut output = super::output::prepare_shadow_output(
            &self.config,
            &input,
            &model_output,
            &checkpoint,
            &preview,
            execution_micros,
        )?;
        // The synchronous borrow keeps preparation in this owner. Recheck its
        // frontier and independent witness after the callback, before append.
        let (current_request, current_anchor) = self.preflight(&input)?;
        if current_request != request || current_anchor != expected_anchor {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        crate::runtime_shadow_types::validate_shadow_model_output(&self.config, &model_output)?;
        let receipt = self.journal.commit(input.checkpoint_digest, &tick)?;
        output.resource_receipt.execution_micros =
            u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let next = JournalAnchor {
            sequence: input.logical_sequence,
            checkpoint_digest: receipt.checkpoint_after,
        };
        if let Err(error) = self.witness.compare_and_swap(expected_anchor, next) {
            self.pending = Some(PendingShadowWitness {
                input_digest: request.input_digest,
                expected: expected_anchor,
                next,
                output,
            });
            return Err(NeuronRuntimeError::WitnessAfterCommit {
                anchor: next,
                error,
            });
        }
        Ok(output)
    }

    fn reconcile_pending(
        &mut self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        let pending = self
            .pending
            .clone()
            .ok_or(NeuronRuntimeError::PendingReconciliation)?;
        if self.model_request(input)?.input_digest != pending.input_digest {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        if self.current_anchor()? != Some(pending.next) {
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

    fn preflight(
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
            if checkpoint.body_digest()
                != body_digest_for_profile(self.config.head_digest, self.config.generation, input)
            {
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
        let anchor = current.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        });
        if self.witness.current()? != anchor {
            return Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict));
        }
        Ok((request, anchor))
    }
}
