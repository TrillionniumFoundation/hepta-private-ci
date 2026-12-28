//! Agentd-owned Neuron runtime composition.
//!
//! This is the named product-host ownership boundary for neuron.runtime source
//! composition.  It owns the long-lived runtime and the inference.control port
//! together so callers cannot bypass the exact feature-receipt adapter by
//! supplying drive/prediction vectors directly. Constructing this owner does
//! not itself activate it in the daemon startup path.

#[path = "neuron_runtime_durable.rs"]
mod durable;
#[cfg(unix)]
use durable::NeuronMetricPathV1;
#[cfg(test)]
use durable::observe_phase_v1;

use std::fs::File;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;

use crate::neuron_ndu_read::NduReadVerifierV1;
use crate::neuron_ndu_read::SignedNduSnapshotReadV1;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::StableId;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::DurableNeuronEffectIntentV1;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::PreparedNeuronTickV1;

use crate::neuron_selected_artifact::NeuronCandidateModelArtifactErrorV1;
use crate::neuron_selected_artifact::NeuronCandidateModelArtifactV1;
use crate::neuron_selected_artifact::NeuronModelArtifactOwnerContextV1;
use crate::neuron_selected_artifact::read_owner_neuron_model_descriptor_v1;

/// Unpublished work created by one live Agentd Neuron owner.
/// Only that owner can commit it. There is no checkpoint import, public
/// constructor or serialization path. Dropping it leaves the journal and
/// witness unchanged, but the preparation's model work has already occurred.
pub struct PreparedAgentdNeuronTickV1 {
    prepared: PreparedNeuronTickV1,
}

impl PreparedAgentdNeuronTickV1 {
    /// Inspect the input bound to this preparation.
    pub fn input(&self) -> &NeuronTickInputV1 {
        self.prepared.input()
    }

    /// Inspect provisional output without a durable acknowledgement or grant
    /// to use the model, signal or checkpoint. Journal sizes remain projected.
    pub fn preview(&self) -> &NeuronRuntimeOutputV1 {
        self.prepared.preview()
    }
}

/// Recompute the request and independently verified NDU read for the issuer.
pub fn neuron_ndu_final_use_binding_v1(
    neuron_owner_id: &StableId,
    input: &NeuronTickInputV1,
    snapshot: &NduSnapshotRefV1,
    authenticated_read_receipt_digest: Digest32,
) -> Result<FinalUseBinding, NeuronRuntimeError> {
    codex_hepta_neuron::neuron_tick_final_use_binding_v1(
        neuron_owner_id,
        input,
        snapshot,
        authenticated_read_receipt_digest,
    )
}

struct AuthorizedNeuronNduV1 {
    final_use: FinalUseAuthority,
    neuron_owner_id: StableId,
    ndu_read_verifier: NduReadVerifierV1,
}

pub struct AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    runtime: NeuronRuntime<W>,
    inference_control: P,
    authorization: Option<AuthorizedNeuronNduV1>,
    // This private field fixes the production mode for the owner's lifetime.
    // A durable failure must never fall back to the snapshot-only mechanism.
    effect_intent: Option<DurableNeuronEffectIntentV1>,
    metric_sink: Option<Arc<DurablePhaseMetricSinkV1>>,
    #[cfg(unix)]
    metric_path: Option<NeuronMetricPathV1>,
    failed_metrics: AtomicU64,
}

impl<W, P> AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    pub fn new(runtime: NeuronRuntime<W>, inference_control: P) -> Self {
        Self {
            runtime,
            inference_control,
            authorization: None,
            effect_intent: None,
            metric_sink: None,
            #[cfg(unix)]
            metric_path: None,
            failed_metrics: AtomicU64::new(/*v*/ 0),
        }
    }

    /// Compose a snapshot-bound owner with independently pinned authority and
    /// NDU verifier. This mode has no unsigned model or preparation entry.
    /// This compatibility mode has no durable business-tick replay claim.
    /// Production callers use `new_authorized_durable_from_path` or the
    /// production bootstrap, which permanently selects the durable entry.
    /// Existing mechanism owners created with `new` retain their host-owned
    /// authorization and preparation contract.
    pub fn new_authorized(
        runtime: NeuronRuntime<W>,
        inference_control: P,
        neuron_owner_id: StableId,
        final_use: FinalUseAuthority,
        ndu_read_verifier: NduReadVerifierV1,
    ) -> Self {
        Self {
            runtime,
            inference_control,
            authorization: Some(AuthorizedNeuronNduV1 {
                final_use,
                neuron_owner_id,
                ndu_read_verifier,
            }),
            effect_intent: None,
            metric_sink: None,
            #[cfg(unix)]
            metric_path: None,
            failed_metrics: AtomicU64::new(/*v*/ 0),
        }
    }

    /// Execute one independently signed read and exact final-use grant.
    /// Owners constructed with a durable intent always use the durable path.
    /// The same verifier is called again after the durable nonce claim and
    /// before the existing inference-control entry.
    pub fn tick_bound(
        &mut self,
        input: NeuronTickInputV1,
        signed_read: &SignedNduSnapshotReadV1,
        signed_grant: &SignedFinalUseGrant,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if self.effect_intent.is_some() {
            return self.tick_bound_durable(input, signed_read, signed_grant);
        }
        let authorization = self
            .authorization
            .as_ref()
            .ok_or(NeuronRuntimeError::MissingFinalUseAuthorization)?;
        let read_verifier = &authorization.ndu_read_verifier;
        let authenticated_read_receipt_digest = read_verifier
            .verify(signed_read)
            .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        let snapshot = &signed_read.snapshot;
        if signed_grant.grant.authority_epoch != snapshot.revocation_epoch {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let binding = neuron_ndu_final_use_binding_v1(
            &authorization.neuron_owner_id,
            &input,
            snapshot,
            authenticated_read_receipt_digest,
        )?;
        if signed_grant.grant.binding != binding {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime.tick_with_ndu_snapshot(
            &mut model,
            input,
            snapshot,
            authenticated_read_receipt_digest,
            &authorization.neuron_owner_id,
            &authorization.final_use,
            signed_grant,
            || {
                read_verifier
                    .verify(signed_read)
                    .map_err(|_| NeuronRuntimeError::InvalidInput)
            },
        )
    }

    pub fn tick(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if self.authorization.is_some() {
            return Err(NeuronRuntimeError::MissingFinalUseAuthorization);
        }
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime.tick_with_inference_control(&mut model, input)
    }

    /// Execute through this owner's inference-control port without publishing.
    /// Model work executes during preparation; dropping the token does not
    /// undo it. The host still owns model-use and publication authorization.
    pub fn prepare(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<PreparedAgentdNeuronTickV1, NeuronRuntimeError> {
        if self.authorization.is_some() {
            return Err(NeuronRuntimeError::MissingFinalUseAuthorization);
        }
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        let prepared = self
            .runtime
            .prepare_with_inference_control(&mut model, input)?;
        Ok(PreparedAgentdNeuronTickV1 { prepared })
    }

    /// Consume this live owner's token after rechecking its input, journal
    /// frontier and witness. No model runs again. The Ready wait retains the
    /// runtime's existing accounting; pending publication uses `tick` recovery.
    pub fn commit(
        &mut self,
        prepared: PreparedAgentdNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if self.authorization.is_some() {
            return Err(NeuronRuntimeError::MissingFinalUseAuthorization);
        }
        self.runtime.commit_prepared(prepared.prepared)
    }

    /// Query a complete historical result from an explicitly terminal-enabled
    /// owner. This invokes no model or witness CAS and provides no fresh
    /// final-use, Memory-admission or delivery authority.
    pub fn query_terminal_result(
        &mut self,
        tick_id: &codex_hepta_types::StableId,
        input_digest: codex_hepta_types::Digest32,
    ) -> Result<Option<NeuronRuntimeOutputV1>, NeuronRuntimeError> {
        self.runtime.query_terminal_result(tick_id, input_digest)
    }

    /// Read the actual bound Neuron owner's current diagnostic checkpoint.
    /// This read grants no route, model-loading or final-use authority.
    pub fn read_local_checkpoint_binding_v1(
        &self,
    ) -> Result<codex_hepta_neuron::NeuronLocalCheckpointBindingV1, NeuronRuntimeError> {
        self.runtime.read_local_checkpoint_binding_v1()
    }

    /// Read a small Model descriptor through the live artifact owner and its
    /// installed clock. Both owners must be serialized by the embedding host.
    /// The result is only a diagnostic and is never an activation capability.
    pub fn read_model_artifact_candidate_v1(
        &self,
        registry_snapshot: File,
        descriptor_payload: File,
        context: NeuronModelArtifactOwnerContextV1<'_>,
    ) -> Result<NeuronCandidateModelArtifactV1, NeuronCandidateModelArtifactErrorV1> {
        read_owner_neuron_model_descriptor_v1(
            || self.read_local_checkpoint_binding_v1(),
            registry_snapshot,
            descriptor_payload,
            context,
        )
    }

    /// Re-read both owners and compare the entire fresh diagnostic. A failed
    /// call cannot refresh the old diagnostic or fall back to its cached bytes.
    pub fn revalidate_model_artifact_candidate_v1(
        &self,
        previous: &NeuronCandidateModelArtifactV1,
        registry_snapshot: File,
        descriptor_payload: File,
        context: NeuronModelArtifactOwnerContextV1<'_>,
    ) -> Result<(), NeuronCandidateModelArtifactErrorV1> {
        if !previous.validate_integrity() {
            return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
                "previous candidate diagnostic integrity",
            ));
        }
        let fresh =
            self.read_model_artifact_candidate_v1(registry_snapshot, descriptor_payload, context)?;
        if &fresh != previous {
            return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
                "candidate model or current artifact frontier changed",
            ));
        }
        Ok(())
    }

    /// Inspect the runtime without providing another way to invoke a model.
    pub fn runtime(&self) -> &NeuronRuntime<W> {
        &self.runtime
    }

    /// Start a successor journal segment while preserving the owner boundary.
    pub fn rollover(&mut self, file: File, max_records: usize) -> Result<(), NeuronRuntimeError> {
        // The independent effect WAL is scope/generation bound. A production
        // handoff must provision both journals together, not rotate one alone.
        if self.effect_intent.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        self.runtime.rollover(file, max_records)
    }

    /// Recover a successor journal segment using the owner's configured witness.
    pub fn recover_next_segment(
        &mut self,
        file: File,
        max_records: usize,
    ) -> Result<(), NeuronRuntimeError> {
        if self.effect_intent.is_some() {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        self.runtime.recover_next_segment(file, max_records)
    }
}

#[cfg(test)]
#[path = "neuron_runtime_tests.rs"]
mod tests;
