//! Agentd-owned Neuron runtime composition.
//!
//! This is the named product-host ownership boundary for neuron.runtime source
//! composition.  It owns the long-lived runtime and the inference.control port
//! together so callers cannot bypass the exact feature-receipt adapter by
//! supplying drive/prediction vectors directly. Constructing this owner does
//! not itself activate it in the daemon startup path.

use std::fs::File;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::PreparedNeuronTickV1;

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
        }
    }

    pub fn tick(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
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
        self.runtime.commit_prepared(prepared.prepared)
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
