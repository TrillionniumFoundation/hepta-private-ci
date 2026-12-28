//! Stateful host lifecycle for canonical neuron ticks.

use std::fs::File;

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
use crate::runtime_types::*;
use crate::validate_deletion_rebuild;

#[path = "runtime_bound.rs"]
mod bound;

#[path = "runtime_durable.rs"]
mod durable;
#[path = "runtime_ndu.rs"]
mod ndu;
pub use durable::NeuronDurableTickAdmissionV1;
#[path = "runtime_output.rs"]
mod output;
pub use ndu::neuron_tick_final_use_binding_v1;
#[path = "runtime_prepared.rs"]
mod prepared;
#[path = "runtime_shadow.rs"]
mod shadow;
#[path = "runtime_shadow_legacy.rs"]
mod shadow_legacy;
#[path = "runtime_terminal.rs"]
mod terminal;
#[path = "runtime_transaction.rs"]
mod transaction;
pub use prepared::PreparedNeuronTickV1;
pub use shadow::NeuronShadowRuntimeV1;
pub use shadow_legacy::NeuronShadowRuntime;

pub use prepared::PreparedNeuronTickV1;

#[derive(Clone)]
struct PendingWitness<O = NeuronRuntimeOutputV1> {
    input_digest: Digest32,
    expected: Option<JournalAnchor>,
    next: JournalAnchor,
    output: O,
}

pub struct NeuronRuntime<W: AnchorWitnessStore> {
    config: NeuronRuntimeConfigV1,
    owner_incarnation: std::sync::Arc<()>,
    journal: SparseJournal,
    witness: W,
    pending: Option<PendingWitness>,
    binding: Option<crate::runtime_binding::RuntimeBindingRecordV2>,
    terminals: Option<crate::terminal_store::NeuronTerminalStore>,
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
            owner_incarnation: std::sync::Arc::new(()),
            binding: None,
            terminals: None,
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
            owner_incarnation: std::sync::Arc::new(()),
            binding: None,
            terminals: None,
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
        witness.compare_and_swap(/*expected*/ None, expected_first)?;
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
            owner_incarnation: std::sync::Arc::new(()),
            binding: None,
            terminals: None,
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
            owner_incarnation: std::sync::Arc::new(()),
            binding: None,
            terminals: None,
        })
    }

    /// Rotate to a fresh successor segment while preserving the exact current
    /// checkpoint as the new segment's immutable seed.
    pub fn rollover(&mut self, file: File, max_records: usize) -> Result<(), NeuronRuntimeError> {
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        self.ensure_terminal_single_segment()?;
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
        self.ensure_terminal_single_segment()?;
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

    /// Prepare through the same inference-control adapter without publishing.
    ///
    /// The token belongs to this live owner. The host must recheck current
    /// request authority, deadline and RunStart before `commit_prepared`.
    /// A pending witness must instead be reconciled through the original tick
    /// entry; a new preparation cannot repeat its model execution.
    pub fn prepare_with_inference_control(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        self.prepare_model(model, input)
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
        if self.terminals.is_some() {
            return self.apply_terminal_tick(model, input);
        }
        if let Some(anchor) = self.pending.as_ref().map(|pending| pending.next) {
            return self.reconcile_pending_tick(&input, anchor);
        }

        let prepared = self.prepare_model(model, input)?;
        self.commit_prepared(prepared)
    }

    /// Inspect the exact persisted V2 binding. This is descriptive identity,
    /// not a grant to use the model or publish a checkpoint.
    pub fn runtime_binding_v2(&self) -> Option<&crate::NeuronRuntimeBindingV2> {
        self.binding.as_ref().map(|record| &record.binding)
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
        crate::protocol::canonical_checkpoint_v1(
            &binding.binding,
            checkpoint,
            tick,
            expires_unix_ms,
        )
    }

    /// Read the persisted complete V2 binding at the actual witnessed journal frontier.
    /// This returns descriptive DENY_ALL data and grants no model or publication authority.
    pub fn read_local_checkpoint_binding_v1(
        &self,
    ) -> Result<crate::NeuronLocalCheckpointBindingV1, NeuronRuntimeError> {
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        let bound = self
            .binding
            .as_ref()
            .ok_or(crate::NeuronRuntimeBindingErrorV2::Missing)?;
        if bound.binding.config != self.config {
            return Err(crate::NeuronRuntimeBindingErrorV2::Mismatch.into());
        }
        let anchor = self
            .journal
            .current_anchor()?
            .ok_or(NeuronRuntimeError::CheckpointMismatch)?;
        if self.witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        Ok(crate::NeuronLocalCheckpointBindingV1::from_owner(
            self.config.clone(),
            self.journal.registered_scope(),
            anchor,
        ))
    }

    /// Observe the current owner's original journal and witness files.
    /// This qualification-only read retains both locks and their cursors;
    /// it grants no publication or model-use authority.
    #[cfg(any(test, feature = "qualification-owned-file-read"))]
    pub fn qualification_file_bytes(
        &mut self,
        max_bytes: usize,
    ) -> Result<(Vec<u8>, Vec<u8>), NeuronRuntimeError> {
        let journal = self.journal.qualification_file_bytes(max_bytes)?;
        let witness = self.witness.qualification_file_bytes(max_bytes)?;
        Ok((journal, witness))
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
