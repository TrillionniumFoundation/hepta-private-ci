//! Agentd-owned Neuron runtime composition.
//!
//! This is the named product-host ownership boundary for neuron.runtime source
//! composition.  It owns the long-lived runtime and the inference.control port
//! together so callers cannot bypass the exact feature-receipt adapter by
//! supplying drive/prediction vectors directly. Constructing this owner does
//! not itself activate it in the daemon startup path.

use std::fs::File;
use std::time::Instant;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::DispatchedNeuronInferenceV1;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::PendingNeuronInferenceV1;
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

    /// Compute through this owner's configured feature adapter without
    /// publishing journal or witness state. Only this live owner can commit it.
    pub fn prepare(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime
            .prepare_with_inference_control(&mut model, input)
    }

    /// The composing host must revalidate current use immediately before
    /// publication. This consumes an actual model preparation, not a checkpoint.
    pub fn commit_prepared(
        &mut self,
        prepared: PreparedNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.runtime.commit_prepared(prepared)
    }

    /// Finish only this owner's already-pending witness publication. This
    /// never falls back to inference or to a fresh journal append.
    pub fn reconcile_pending_tick(
        &mut self,
        input: &NeuronTickInputV1,
        anchor: codex_hepta_neuron::JournalAnchor,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.runtime.reconcile_pending_tick(input, anchor)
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

/// Only this owner's existing readback-capable control port participates. No
/// externally supplied receipt or replacement control port is accepted here.
impl<W, P> AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort + CellInferenceReadbackPortV1,
{
    pub fn begin_inference(
        &mut self,
        input: NeuronTickInputV1,
        deadline: Instant,
    ) -> Result<PendingNeuronInferenceV1, NeuronRuntimeError> {
        self.runtime
            .begin_inference_with_readback(input, deadline, &self.inference_control)
    }
    pub fn cancel_before_dispatch(
        &mut self,
        pending: &PendingNeuronInferenceV1,
    ) -> Result<(), NeuronRuntimeError> {
        self.runtime.cancel_before_dispatch(pending)
    }
    pub fn mark_inference_dispatched(
        &mut self,
        pending: &PendingNeuronInferenceV1,
    ) -> Result<DispatchedNeuronInferenceV1, NeuronRuntimeError> {
        self.runtime.mark_inference_dispatched(pending)
    }
    /// Replace a spent port only after the old port confirms its original
    /// durable terminal withdrawal. No model or checkpoint is issued here.
    pub fn retire_withdrawn_inference(
        &mut self,
        dispatched: &DispatchedNeuronInferenceV1,
        replacement: &mut P,
    ) -> Result<codex_hepta_neuron::RecordedNeuronWithdrawalV1, NeuronRuntimeError> {
        let record = self.runtime.retire_withdrawn_inference(
            dispatched,
            &self.inference_control,
            replacement,
        )?;
        std::mem::swap(&mut self.inference_control, replacement);
        Ok(record)
    }
    pub fn finish_inference(
        &mut self,
        dispatched: &DispatchedNeuronInferenceV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        self.runtime
            .finish_inference(dispatched, &mut self.inference_control)
    }
}

#[cfg(test)]
#[path = "neuron_runtime_tests.rs"]
mod tests;
