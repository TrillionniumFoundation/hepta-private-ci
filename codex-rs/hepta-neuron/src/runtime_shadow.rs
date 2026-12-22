//! Uncalibrated runtime with a distinct output and no canonical publication API.
//!
//! The host must authenticate the profile and private journal/witness namespace.
//! Legacy journal recovery does not establish a persisted V2 model binding or
//! grant production model-use permission.

use std::fs::File;
use std::sync::Arc;
use std::sync::Weak;
use std::time::Instant;

use super::NeuronRuntime;
use super::PendingWitness;
use super::transaction;
use super::transaction::PreparedPublication;
use crate::InferenceControlModelPort;
use crate::JournalAnchor;
use crate::JournalError;
use crate::JournalScope;
use crate::MemoryCellModelPortV1;
use crate::NeuronShadowConfigV1;
use crate::NeuronShadowOutputV1;
use crate::SparseConfig;
use crate::SparseJournal;
use crate::SparseTick;
use crate::runtime_shadow_types::validate_shadow_model_output;
use crate::runtime_types::*;

#[path = "runtime_shadow_output.rs"]
mod output;

#[path = "runtime_shadow_tick.rs"]
mod versioned;
pub use versioned::NeuronShadowRuntimeV1;

pub struct NeuronShadowRuntime<W: AnchorWitnessStore> {
    profile: NeuronShadowConfigV1,
    owner_incarnation: Arc<()>,
    journal: SparseJournal,
    witness: W,
    pending: Option<PendingWitness<NeuronShadowOutputV1>>,
}

/// Private unpublished work bound to one live owner, complete profile, input,
/// frontier and actual model result. It cannot be cloned or imported.
struct PreparedShadowTickV1 {
    owner: Weak<()>,
    profile: NeuronShadowConfigV1,
    input: NeuronTickInputV1,
    expected_anchor: Option<JournalAnchor>,
    model: NeuronModelOutputV1,
    tick: SparseTick,
    output: NeuronShadowOutputV1,
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Calibrated owners cannot be relabelled as shadow owners.
    pub fn tick_shadow(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::InvalidConfig)
    }

    /// Open a fresh uncalibrated runtime in a host-authorized private namespace.
    /// This returns a distinct type without calibrated publication methods.
    pub fn bootstrap_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        profile: NeuronShadowConfigV1,
        witness: W,
    ) -> Result<NeuronShadowRuntime<W>, NeuronRuntimeError> {
        NeuronShadowRuntime::bootstrap(file, native, scope, max_records, profile, witness)
    }

    /// Recover the host's same profile/namespace using an independently retained
    /// anchor. The journal alone cannot authenticate the supplied full profile.
    /// This legacy path neither creates a V2 binding nor grants model authority.
    pub fn recover_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        profile: NeuronShadowConfigV1,
        anchor: JournalAnchor,
        witness: W,
    ) -> Result<NeuronShadowRuntime<W>, NeuronRuntimeError> {
        NeuronShadowRuntime::recover(file, native, scope, max_records, profile, anchor, witness)
    }
}

impl<W: AnchorWitnessStore> NeuronShadowRuntime<W> {
    /// Uncalibrated owners cannot publish calibrated output.
    pub fn tick(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::InvalidCalibration)
    }

    fn bootstrap(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        profile: NeuronShadowConfigV1,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        profile.validate_native(&native)?;
        if file.metadata().map_err(JournalError::from)?.len() != 0 {
            return Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal);
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let journal = SparseJournal::open(file, native, scope, max_records)?;
        Ok(Self {
            profile,
            owner_incarnation: Arc::new(()),
            journal,
            witness,
            pending: None,
        })
    }

    fn recover(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        profile: NeuronShadowConfigV1,
        anchor: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        profile.validate_native(&native)?;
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
            profile,
            owner_incarnation: Arc::new(()),
            journal,
            witness,
            pending: None,
        })
    }

    /// Descriptive execution identity; this is not calibration or permission.
    pub fn shadow_profile(&self) -> &NeuronShadowConfigV1 {
        &self.profile
    }

    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
        Ok(self.journal.current()?.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        }))
    }

    pub fn model_request(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronModelRequestV1, NeuronRuntimeError> {
        let input_digest = input.semantic_digest()?;
        if input.feature_vector_q24.len() != self.profile.input_feature_dimension {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        Ok(NeuronModelRequestV1 {
            request_id: input.tick_id.clone(),
            config_id: self.profile.config_id.clone(),
            generation: self.profile.generation,
            model_id: self.profile.model_id.clone(),
            encoder_digest: self.profile.encoder_digest,
            head_digest: self.profile.head_digest,
            weights_digest: self.profile.weights_digest,
            input_digest,
            feature_vector_q24: input.feature_vector_q24.clone(),
            expected_output_width: self.profile.state_width,
        })
    }

    /// As with calibrated ticks, arbitrary callbacks are not production ports.
    #[cfg(not(test))]
    pub fn tick_shadow(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::MissingFinalUseAuthorization)
    }

    #[cfg(test)]
    pub(crate) fn tick_shadow(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    /// Use the existing inference-control receipt adapter and its checks.
    pub fn tick_shadow_with_inference_control(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    /// Run the built-in reference memory model without external dispatch.
    pub fn tick_shadow_reference_memory(
        &mut self,
        model: &mut MemoryCellModelPortV1,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.apply_tick(model, input)
    }

    fn apply_tick(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        if let Some(anchor) = self.pending.as_ref().map(|pending| pending.next) {
            return self.reconcile_pending_tick(&input, anchor);
        }
        let prepared = self.prepare_model(model, input)?;
        self.commit_prepared(prepared)
    }

    fn preflight(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<(NeuronModelRequestV1, Option<JournalAnchor>), NeuronRuntimeError> {
        if self.pending.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        let request = self.model_request(input)?;
        let expected_anchor = transaction::verify_tick_frontier(
            &self.journal,
            &self.witness,
            self.profile.head_digest,
            self.profile.generation,
            input,
        )?;
        Ok((request, expected_anchor))
    }

    fn prepare_model(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<PreparedShadowTickV1, NeuronRuntimeError> {
        let (request, expected_anchor) = self.preflight(&input)?;
        let started = Instant::now();
        let model = model.execute(&request)?;
        validate_shadow_model_output(&self.profile, &model)?;
        let tick = SparseTick {
            scope_digest: subject_scope_digest(&input.subject_id)?,
            objective_digest: input.objective_digest,
            ndu_digest: input.ndu_snapshot_digest,
            body_digest: body_digest_for_profile(
                self.profile.head_digest,
                self.profile.generation,
                &input,
            ),
            input_digest: request.input_digest,
            sequence: input.logical_sequence,
            monotonic_micros: input.monotonic_time_micros,
            drive_q24: model.drive_q24.clone(),
            prediction_q24: model.prediction_q24.clone(),
        };
        let (checkpoint, receipt) = self.journal.preview(input.checkpoint_digest, &tick)?;
        let execution_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let output = output::prepare_output(
            &self.profile,
            &input,
            &model,
            &checkpoint,
            &receipt,
            execution_micros,
        )?;
        Ok(PreparedShadowTickV1 {
            owner: Arc::downgrade(&self.owner_incarnation),
            profile: self.profile.clone(),
            input,
            expected_anchor,
            model,
            tick,
            output,
        })
    }

    fn commit_prepared(
        &mut self,
        prepared: PreparedShadowTickV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        let started = Instant::now();
        if !Weak::ptr_eq(&prepared.owner, &Arc::downgrade(&self.owner_incarnation))
            || prepared.profile != self.profile
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        let (request, expected_anchor) = self.preflight(&prepared.input)?;
        if request.input_digest != prepared.tick.input_digest
            || expected_anchor != prepared.expected_anchor
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        validate_shadow_model_output(&self.profile, &prepared.model)?;
        transaction::publish_prepared(
            &mut self.journal,
            &mut self.witness,
            &mut self.pending,
            PreparedPublication {
                input: prepared.input,
                input_digest: request.input_digest,
                tick: prepared.tick,
                expected_anchor,
                output: prepared.output,
                started,
                p99_latency_micros: self.profile.resource_envelope.p99_latency_micros,
            },
        )
    }

    fn reconcile_pending_tick(
        &mut self,
        input: &NeuronTickInputV1,
        expected_anchor: JournalAnchor,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        let pending = self
            .pending
            .clone()
            .ok_or(NeuronRuntimeError::PendingReconciliation)?;
        let input_digest = self.model_request(input)?.input_digest;
        transaction::reconcile_pending(
            &self.journal,
            &mut self.witness,
            &mut self.pending,
            pending,
            input_digest,
            expected_anchor,
        )
    }
}
