//! Agentd-owned Neuron runtime composition.
//!
//! This is the named product-host ownership boundary for neuron.runtime source
//! composition.  It owns the long-lived runtime and the inference.control port
//! together so callers cannot bypass the exact feature-receipt adapter by
//! supplying drive/prediction vectors directly. Constructing this owner does
//! not itself activate it in the daemon startup path.

use std::fs::File;

#[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
#[path = "neuron_runtime_authorized.rs"]
mod authorized;
#[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
pub use authorized::neuron_ndu_final_use_binding_v1;

use codex_hepta_neuron::AnchorWitnessStore;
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

pub struct AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    runtime: NeuronRuntime<W>,
    inference_control: P,
    #[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
    authorization: Option<authorized::NeuronAuthorizationV1>,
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
            #[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
            authorization: None,
        }
    }

    pub fn tick(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        #[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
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
        #[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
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
        #[cfg(any(test, all(unix, feature = "cell-split-operator-bridge")))]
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
        self.runtime.rollover(file, max_records)
    }

    /// Recover a successor journal segment using the owner's configured witness.
    pub fn recover_next_segment(
        &mut self,
        file: File,
        max_records: usize,
    ) -> Result<(), NeuronRuntimeError> {
        self.runtime.recover_next_segment(file, max_records)
    }
}

#[cfg(test)]
#[path = "neuron_runtime_tests.rs"]
mod tests;
