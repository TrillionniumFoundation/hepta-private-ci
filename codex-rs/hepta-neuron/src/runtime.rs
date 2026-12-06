//! Stateful host lifecycle for canonical neuron ticks.

use std::fs::File;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::InferenceControlModelPort;
use crate::JournalAnchor;
use crate::JournalError;
use crate::JournalScope;
use crate::MemoryCellModelPortV1;
use crate::NeuronDeletionRebuildPlanV1;
use crate::NeuronDeletionRebuildReceiptV1;
use crate::SparseConfig;
use crate::SparseJournal;
use crate::SparseTick;
use crate::runtime_types::*;
use crate::validate_deletion_rebuild;

#[path = "runtime_bound.rs"]
mod bound;

#[path = "runtime_durable.rs"]
mod durable;
#[path = "runtime_durable_bound.rs"]
mod durable_bound;
#[path = "runtime_output.rs"]
mod output;

#[derive(Clone)]
struct PendingWitness {
    input_digest: Digest32,
    expected: Option<JournalAnchor>,
    next: JournalAnchor,
    output: NeuronRuntimeOutputV1,
}

pub struct NeuronRuntime<W: AnchorWitnessStore> {
    config: NeuronRuntimeConfigV1,
    journal: SparseJournal,
    witness: W,
    pending: Option<PendingWitness>,
    operations: Option<crate::operation_store::NeuronOperationStore>,
    durable_chain_pending: bool,
    binding: Option<crate::runtime_binding::RuntimeBindingRecordV2>,
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    pub fn bootstrap(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronRuntimeConfigV1,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        if file.metadata().map_err(JournalError::from)?.len() != 0 {
            return Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal);
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let journal = SparseJournal::open(file, native, scope, max_records)?;
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
            operations: None,
            durable_chain_pending: false,
            binding: None,
        })
    }

    /// Start a fresh generation after authenticated deletion/withdrawal
    /// processing. The predecessor checkpoint is bound for lineage only and is
    /// never loaded into the successor runtime.
    // The bootstrap tuple is atomic across generation, store, config, witness and lineage;
    // splitting it into independently reusable partial objects would permit mixed-generation use.
    #[allow(clippy::too_many_arguments)]
    pub fn bootstrap_after_deletion(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronRuntimeConfigV1,
        witness: W,
        predecessor: JournalAnchor,
        plan: &NeuronDeletionRebuildPlanV1,
    ) -> Result<(Self, NeuronDeletionRebuildReceiptV1), NeuronRuntimeError> {
        let receipt = validate_deletion_rebuild(plan)?;
        if receipt.predecessor_checkpoint_digest != predecessor.checkpoint_digest {
            return Err(NeuronRuntimeError::Deletion(
                crate::DeletionRebuildError::PredecessorMismatch,
            ));
        }
        if receipt.successor_generation != config.generation
            || receipt.successor_generation != native.generation
        {
            return Err(NeuronRuntimeError::Deletion(
                crate::DeletionRebuildError::SuccessorMismatch,
            ));
        }
        let runtime = Self::bootstrap(file, native, scope, max_records, config, witness)?;
        Ok((runtime, receipt))
    }

    pub fn recover(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronRuntimeConfigV1,
        anchor: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        if witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let journal = SparseJournal::open_anchored(file, native, scope, max_records, anchor)?;
        let recovered = journal
            .current()?
            .map(|checkpoint| JournalAnchor {
                sequence: checkpoint.sequence(),
                checkpoint_digest: checkpoint.digest(),
            })
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if recovered.sequence < anchor.sequence {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        if recovered != anchor {
            witness.compare_and_swap(Some(anchor), recovered)?;
        }
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
            operations: None,
            durable_chain_pending: false,
            binding: None,
        })
    }

    /// Recover a first commit whose publication was interrupted, using an
    /// independently retained expected first checkpoint supplied by the host.
    ///
    /// The host must authenticate this initialization intent and bind it to the
    /// same subject, objective, generation, config and model before calling.
    /// It must never derive `expected_first` from the journal being recovered.
    /// An absent/unavailable intent is not permission for unanchored recovery.
    /// The host must independently establish that initialization is still pending;
    /// an old first anchor cannot detect rollback of both journal and witness.
    /// This is not a deletion, revocation, or acknowledged-history repair API.
    /// The independent witness must positively report no published checkpoint;
    /// any existing witness continues to use ordinary anchored recovery.
    /// This entrypoint accepts only the first committed sequence and never
    /// changes the persistent V1 formats or the behavior of `recover`.
    #[allow(clippy::too_many_arguments)]
    pub fn recover_bootstrap_anchored(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronRuntimeConfigV1,
        expected_first: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        if expected_first.sequence != 1 || expected_first.checkpoint_digest.is_zero() {
            return Err(NeuronRuntimeError::Journal(JournalError::InvalidAnchor));
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let journal =
            SparseJournal::open_exact_anchored(file, native, scope, max_records, expected_first)?;
        witness.compare_and_swap(None, expected_first)?;
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
            operations: None,
            durable_chain_pending: false,
            binding: None,
        })
    }

    pub fn model_request(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronModelRequestV1, NeuronRuntimeError> {
        let input_digest = input.semantic_digest()?;
        if input.feature_vector_q24.len() != self.config.input_feature_dimension {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        Ok(NeuronModelRequestV1 {
            request_id: input.tick_id.clone(),
            config_id: self.config.config_id.clone(),
            generation: self.config.generation,
            model_id: self.config.model_id.clone(),
            encoder_digest: self.config.encoder_digest,
            head_digest: self.config.head_digest,
            weights_digest: self.config.weights_digest,
            input_digest,
            feature_vector_q24: input.feature_vector_q24.clone(),
            expected_output_width: self.config.state_width,
        })
    }

    /// Recover the first segment of a multi-segment chain. If the independent
    /// witness is beyond this segment, the segment must be complete; the next
    /// segment header will bind its exact final checkpoint before composition.
    pub fn recover_chain_root(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronRuntimeConfigV1,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        let latest = witness
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if latest.sequence <= max_records as u64 {
            return Self::recover(file, native, scope, max_records, config, latest, witness);
        }
        let journal = SparseJournal::recover_sealed_root(file, native, scope, max_records)?;
        let current = journal
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if current.sequence() != max_records as u64 {
            return Err(NeuronRuntimeError::Journal(
                JournalError::AcknowledgedHistoryMissing,
            ));
        }
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
            operations: None,
            durable_chain_pending: false,
            binding: None,
        })
    }

    /// Rotate to a fresh successor segment while preserving the exact current
    /// checkpoint as the new segment's immutable seed.
    pub fn rollover(&mut self, file: File, max_records: usize) -> Result<(), NeuronRuntimeError> {
        if self.operations.is_some() {
            self.reconcile_durable_frontier()?;
        }
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        self.journal = self.journal.start_successor(file, max_records)?;
        Ok(())
    }

    /// Recover the next segment in a chain. Intermediate segments must be full
    /// when the external witness lies beyond them. The segment containing the
    /// external witness is opened anchored before any tail repair.
    pub fn recover_next_segment(
        &mut self,
        file: File,
        max_records: usize,
    ) -> Result<(), NeuronRuntimeError> {
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        let latest = self
            .witness
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        let seed = self
            .journal
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        let segment_end = seed.sequence().saturating_add(max_records as u64);
        let length = file.metadata().map_err(JournalError::from)?.len();
        let next = if latest.sequence <= segment_end {
            self.journal.recover_successor(file, max_records, latest)?
        } else {
            if length == 0 {
                return Err(NeuronRuntimeError::Journal(
                    JournalError::AcknowledgedHistoryMissing,
                ));
            }
            let recovered = self.journal.recover_sealed_successor(file, max_records)?;
            let current = recovered
                .current()?
                .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
            if current.sequence() != segment_end {
                return Err(NeuronRuntimeError::Journal(
                    JournalError::AcknowledgedHistoryMissing,
                ));
            }
            recovered
        };
        self.journal = next;
        if self.operations.is_some() {
            let current = self
                .journal
                .current_anchor()?
                .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
            if current.sequence >= latest.sequence {
                self.durable_chain_pending = false;
                self.reconcile_durable_frontier()?;
            }
        }
        Ok(())
    }

    /// Reject arbitrary model callbacks outside this crate's mechanism tests.
    #[cfg(not(test))]
    pub fn tick(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::MissingFinalUseAuthorization)
    }

    #[cfg(test)]
    pub(crate) fn tick(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    /// Run a tick through the inference-control receipt adapter.
    pub fn tick_with_inference_control(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    /// Run the built-in reference memory model without external inference dispatch.
    pub fn tick_reference_memory(
        &mut self,
        model: &mut MemoryCellModelPortV1,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    fn apply_tick(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let model_request = self.model_request(&input)?;
        let input_digest = model_request.input_digest;
        if self.operations.is_some() {
            if let Some(output) = self.query_result(&input.tick_id, input_digest)? {
                return Ok(output);
            }
            self.operations
                .as_ref()
                .ok_or(crate::OperationStoreError::Corrupt)?
                .ensure_append_capacity()?;
        }
        if let Some(pending) = self.pending.clone() {
            if pending.input_digest != input_digest {
                return Err(NeuronRuntimeError::PendingReconciliation);
            }
            if self.witness.current().ok() == Some(Some(pending.next)) {
                self.pending = None;
                return Ok(pending.output);
            }
            match self
                .witness
                .compare_and_swap(pending.expected, pending.next)
            {
                Ok(()) => {
                    self.pending = None;
                    return Ok(pending.output);
                }
                Err(error) => {
                    return Err(NeuronRuntimeError::WitnessAfterCommit {
                        anchor: pending.next,
                        error,
                    });
                }
            }
        }

        let current = self.journal.current()?;
        let expected_checkpoint = current.map_or(Digest32::ZERO, crate::SparseCheckpoint::digest);
        if input.checkpoint_digest != expected_checkpoint {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        // Verify context against the journal's *registered* Scope/Objective,
        // not against caller-provided digests. Wrong identity must never
        // result in a model request, even for the very first tick.
        let source_scope_digest = subject_scope_digest(&input.subject_id)?;
        self.journal
            .verify_owner_context(source_scope_digest, input.objective_digest)?;
        // Validate the durable frontier BEFORE invoking the selected model.
        // SparseJournal::commit used to discover these stale/future inputs only
        // *after* model.execute(), wasting resources and potentially issuing
        // an external invocation for a tick that can never be committed.
        // Keep the same journal/mechanism error categories as sparse_tick.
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
            if checkpoint.body_digest() != body_digest(&self.config, &input) {
                return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                    crate::SparseError::ScopeDrift,
                )));
            }
        } else if input.logical_sequence != 1 {
            return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                crate::SparseError::Sequence,
            )));
        }
        // A full journal cannot commit even a valid successor. Do not consume
        // another model request until an authorized owner rolls the segment.
        if self.journal.remaining_capacity()? == 0 {
            return Err(NeuronRuntimeError::Journal(JournalError::Capacity));
        }
        let expected_anchor = current.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        });
        // A partially recovered chain or an already stale/unavailable witness
        // must not authorize another model invocation or journal append. This
        // read is only a preflight: the post-commit CAS still handles a witness
        // change or failure that occurs after this observation.
        if self.witness.current()? != expected_anchor {
            return Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict));
        }

        let started = Instant::now();
        let model_output = model.execute(&model_request)?;
        validate_model_output(&self.config, &model_output)?;
        let model_runtime_digest = digest_model_binding(&model_output)?;

        let sparse_tick = SparseTick {
            scope_digest: source_scope_digest,
            objective_digest: input.objective_digest,
            ndu_digest: input.ndu_snapshot_digest,
            body_digest: body_digest(&self.config, &input),
            input_digest,
            sequence: input.logical_sequence,
            monotonic_micros: input.monotonic_time_micros,
            drive_q24: model_output.drive_q24.clone(),
            prediction_q24: model_output.prediction_q24.clone(),
        };
        let (checkpoint, sparse_receipt) = if self.operations.is_some() {
            self.journal
                .preview(input.checkpoint_digest, &sparse_tick)?
        } else {
            let receipt = self.journal.commit(input.checkpoint_digest, &sparse_tick)?;
            let checkpoint = self
                .journal
                .current()?
                .ok_or(NeuronRuntimeError::CheckpointMismatch)?
                .clone();
            (checkpoint, receipt)
        };
        let (confidence_ppm, ood_ppm, mut abstain) = calibrate(
            &self.config.calibration,
            &sparse_receipt,
            input.logical_sequence,
        )?;
        let execution_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let checkpoint_bytes = checkpoint.bounded_encoded_bytes() as u64;
        let journal_bytes_written = u64::try_from(304_usize + 16 * self.config.state_width)
            .map_err(|_| NeuronRuntimeError::Arithmetic)?;
        let write_amplification_ppm = {
            let numerator = u128::from(journal_bytes_written)
                .checked_mul(1_000_000)
                .ok_or(NeuronRuntimeError::Arithmetic)?;
            let denominator = u128::from(checkpoint_bytes);
            let rounded_up = numerator
                .checked_add(denominator.saturating_sub(1))
                .ok_or(NeuronRuntimeError::Arithmetic)?
                / denominator;
            u32::try_from(rounded_up).map_err(|_| NeuronRuntimeError::Arithmetic)?
        };
        if execution_micros > self.config.resource_envelope.p99_latency_micros
            || model_output.transient_allocation_bytes
                > self.config.resource_envelope.transient_allocation_bytes
            || checkpoint_bytes > self.config.resource_envelope.checkpoint_bytes
            || write_amplification_ppm > self.config.resource_envelope.write_amplification_ppm
        {
            abstain = true;
        }
        let active_indices = checkpoint
            .activation_q24()
            .iter()
            .enumerate()
            .filter(|(_, value)| **value > 0)
            .map(|(index, _)| u32::try_from(index).map_err(|_| NeuronRuntimeError::Arithmetic))
            .collect::<Result<Vec<_>, _>>()?;
        let activation_digest = checkpoint.activation_digest();
        let threshold_digest = checkpoint.threshold_digest();
        let eligibility_digest = checkpoint.eligibility_digest();
        let resource_receipt = NeuronResourceReceiptV1 {
            execution_micros,
            transient_allocation_bytes: model_output.transient_allocation_bytes,
            checkpoint_bytes,
            journal_bytes_written,
            write_amplification_ppm,
            saturation_count: sparse_receipt.projection_count,
            queue_age_micros: model_output.queue_age_micros,
        };
        let tick_receipt = NeuronTickReceiptV1 {
            tick_id: input.tick_id.clone(),
            checkpoint_before: sparse_receipt.checkpoint_before,
            checkpoint_after: sparse_receipt.checkpoint_after,
            activation_digest,
            active_indices,
            sparsity_ppm: sparse_receipt.active_fraction_ppm,
            threshold_digest,
            eligibility_digest,
            prediction_error_q24: sparse_receipt.prediction_error_q24,
            confidence_ppm,
            ood_ppm,
            abstain,
            resource_receipt,
        };
        let signal = NeuronSignalReceiptV1 {
            signal_set_id: input.tick_id.clone(),
            model_runtime_digest,
            temporal_state_digest: checkpoint.temporal_state_digest(),
            signals_q24: sparse_receipt.activation_q24.clone(),
            activation_sparsity_ppm: sparse_receipt.active_fraction_ppm,
            ood_ppm,
            abstain,
            authority: AuthorityPosture::DENY_ALL,
        };
        let output = NeuronRuntimeOutputV1 {
            tick: tick_receipt,
            signal,
            model_runtime: model_output.runtime_receipt,
        };
        let next_anchor = JournalAnchor {
            sequence: input.logical_sequence,
            checkpoint_digest: sparse_receipt.checkpoint_after,
        };
        if let Some(operations) = self.operations.as_mut() {
            operations.append(crate::operation_store::NeuronPreparedOperationV1 {
                tick_id: input.tick_id,
                input_digest,
                expected: expected_anchor,
                next: next_anchor,
                sparse_tick,
                output,
            })?;
            return self
                .reconcile_durable_frontier()?
                .ok_or_else(|| crate::OperationStoreError::Corrupt.into());
        }
        if let Err(error) = self.witness.compare_and_swap(expected_anchor, next_anchor) {
            if self.witness.current().ok() == Some(Some(next_anchor)) {
                return Ok(output);
            }
            self.pending = Some(PendingWitness {
                input_digest,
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

    /// Publish the current witnessed state with its persisted V2 model tuple.
    /// Legacy numeric journals do not establish that tuple and cannot be
    /// relabelled by providing a new runtime config. The V1 wire DTO is retained.
    /// This check does not grant model-use authority or prevent a later witness
    /// change; the host still owns publication and authorization.
    pub fn canonical_checkpoint(
        &self,
        tick: &NeuronTickReceiptV1,
        expires_unix_ms: u64,
    ) -> Result<crate::NeuronCheckpointV1, crate::NeuronProtocolError> {
        let binding = self
            .binding
            .as_ref()
            .ok_or(crate::NeuronProtocolError::BindingMismatch(
                "runtime binding",
            ))?;
        if self.pending.is_some() {
            return Err(crate::NeuronProtocolError::BindingMismatch(
                "pending witness",
            ));
        }
        let checkpoint = self
            .journal
            .current()
            .map_err(|_| crate::NeuronProtocolError::BindingMismatch("journal"))?
            .ok_or(crate::NeuronProtocolError::BindingMismatch("checkpoint"))?;
        let anchor = JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        };
        if self
            .witness
            .current()
            .map_err(|_| crate::NeuronProtocolError::BindingMismatch("witness"))?
            != Some(anchor)
        {
            return Err(crate::NeuronProtocolError::BindingMismatch("witness"));
        }
        if let Some(operations) = self.operations.as_ref() {
            operations
                .ensure_healthy()
                .map_err(|_| crate::NeuronProtocolError::BindingMismatch("operation result"))?;
            if self.durable_chain_pending
                || operations.latest().map(|record| record.next) != Some(anchor)
                || operations
                    .find(&tick.tick_id)
                    .map(|record| &record.output.tick)
                    != Some(tick)
            {
                return Err(crate::NeuronProtocolError::BindingMismatch(
                    "operation result",
                ));
            }
        }
        crate::protocol::canonical_checkpoint_v1(
            &binding.binding,
            checkpoint,
            tick,
            expires_unix_ms,
        )
    }

    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
        Ok(self.journal.current()?.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        }))
    }

    pub fn current_eligibility_sample(
        &self,
    ) -> Result<Option<crate::EligibilityTraceSampleV1>, NeuronRuntimeError> {
        Ok(self
            .journal
            .current()?
            .map(crate::EligibilityTraceSampleV1::from_checkpoint))
    }
}

#[cfg(test)]
#[path = "runtime_tests.rs"]
mod tests;
