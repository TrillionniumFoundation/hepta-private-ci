//! CURRENT gates around the original Feature control, including its native
//! entry clock after both durable admission and dispatch fsyncs.

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_neuron::CellInferenceAdmissionV1;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::ControlledNeuronFeaturePortV1;
use codex_hepta_neuron::NeuronFeatureWorkerV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;

use super::*;

pub struct PublishedCircuitFeatureControlV1<P> {
    original: P,
    task: PublishedCircuitFeatureTaskV1,
}

impl PublishedCircuitFeatureTaskV1 {
    pub(crate) fn require_original_initial_run(
        &self,
        run_id: &StableId,
    ) -> Result<(), AgentdError> {
        // These binding fields belong to the immutable published task.
        // The active-owner read below already brackets the physical journal
        // and drain observation with CURRENT checks.
        if !matches!(&self.0.publication, Publication::Initial(_))
            || &self.source().scope.run_id != run_id
        {
            return Err(invalid("original Initial task run differs"));
        }
        // Hold the original task journal across both generation snapshots and
        // its drain read. Each journal API still performs its own health and
        // live-current checks. Independent CURRENT observations bracket the
        // entire locked read; no Root, FinalUse or revocation result is cached.
        self.0
            .current
            .check_current(self.0.publication.target())
            .map_err(invalid)?;
        let original = self.0.original.lock().map_err(invalid)?;
        OriginalVersion::require_current(original.as_ref())?;
        if original.is_drained()? {
            return Err(invalid("ordinary published Feature task is drained"));
        }
        OriginalVersion::require_current(original.as_ref())?;
        self.0
            .current
            .check_current(self.0.publication.target())
            .map_err(invalid)
    }

    pub fn control<W: NeuronFeatureWorkerV1>(
        &self,
        original: DurableInferenceControl,
        worker_generation: u64,
        worker: W,
        clock: Arc<dyn Fn() -> u64 + Send + Sync>,
    ) -> Result<PublishedCircuitFeatureControlV1<ControlledNeuronFeaturePortV1<W>>, NeuronModelError>
    {
        self.require_current()
            .map_err(|_| NeuronModelError::Rejected)?;
        let task = self.clone();
        let guarded_clock = Arc::new(move || {
            if task.require_active().is_err() {
                return u64::MAX;
            }
            clock()
        });
        let original = ControlledNeuronFeaturePortV1::new(
            original,
            self.definition().clone(),
            worker_generation,
            worker,
            guarded_clock,
        )?;
        self.require_current()
            .map_err(|_| NeuronModelError::Rejected)?;
        Ok(PublishedCircuitFeatureControlV1 {
            original,
            task: self.clone(),
        })
    }

    fn require_admission<K: CellKernelV1>(
        &self,
        admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), NeuronModelError> {
        self.require_current()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        let input = source_input(self.source(), admission.operation_id.clone());
        if admission.snapshot.scope != input.scope
            || admission.snapshot.source_frontier != input.source_frontier
            || admission.snapshot.writer_epoch != self.0.publication.target().writer_epoch()
            || admission.snapshot.revision != 0
            || admission.snapshot.checkpoint.is_some()
            || admission.snapshot.definition_digest
                != self
                    .definition()
                    .semantic_digest()
                    .map_err(|_| NeuronModelError::Rejected)?
            || admission.semantic_request_digest
                != canonical_cell_step_request_digest_v1(self.definition(), &input)
                    .map_err(|_| NeuronModelError::Rejected)?
            || admission.deadline_micros != input.deadline_micros
            || admission.admitted_at_micros < input.monotonic_micros
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(())
    }
}

impl<P: NeuronInferenceControlPort> NeuronInferenceControlPort
    for PublishedCircuitFeatureControlV1<P>
{
    fn bind_cell_inference<K: CellKernelV1>(
        &mut self,
        admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), NeuronModelError> {
        self.task
            .require_active()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        self.task.require_admission(admission)?;
        self.original.bind_cell_inference(admission)?;
        self.task
            .require_active()
            .map_err(|_| NeuronModelError::Indeterminate)
    }

    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.task
            .require_active()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        let result = self.original.execute_feature(request)?;
        self.task
            .require_current()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        Ok(result)
    }
}

impl<P: CellInferenceReadbackPortV1> CellInferenceReadbackPortV1
    for PublishedCircuitFeatureControlV1<P>
{
    fn bind_cell_readback<K: CellKernelV1>(
        &mut self,
        admission: &CellInferenceAdmissionV1<K>,
    ) -> Result<(), NeuronModelError> {
        self.task.require_admission(admission)?;
        self.original.bind_cell_readback(admission)?;
        self.task
            .require_current()
            .map_err(|_| NeuronModelError::Indeterminate)
    }

    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.task
            .require_current()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        let result = self.original.read_feature(request)?;
        self.task
            .require_current()
            .map_err(|_| NeuronModelError::Indeterminate)?;
        Ok(result)
    }
}
