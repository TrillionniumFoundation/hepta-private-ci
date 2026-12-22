//! Named product composition caller for neuron.runtime.
//!
//! The caller accepts a model port that is already bound to inference.control.
//! It does not depend on worker-private APIs, mint grants or bypass the runtime's
//! journal/witness/calibration checks.

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;

pub fn run_neuron_tick_v1<W, P>(
    runtime: &mut NeuronRuntime<W>,
    model: &mut InferenceControlModelPort<'_, P>,
    tick: NeuronTickInputV1,
) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    runtime.tick_with_inference_control(model, tick)
}

#[cfg(test)]
#[path = "neuron_runtime_tests.rs"]
pub(crate) mod tests;
