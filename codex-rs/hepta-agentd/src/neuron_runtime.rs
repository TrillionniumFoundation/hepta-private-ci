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

    /// Prepare using this owner's inference-control port without publishing.
    /// Dropping the token leaves the neuron journal and witness unchanged.
    pub fn prepare(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime
            .prepare_with_inference_control(&mut model, input)
    }

    /// Publish one preparation after the host's current-request checks.
    /// The native owner rechecks incarnation, request, frontier and witness.
    pub fn commit_prepared(
        &mut self,
        prepared: PreparedNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.runtime.commit_prepared(prepared)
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
