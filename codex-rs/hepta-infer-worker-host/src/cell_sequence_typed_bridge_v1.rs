//! Typed fixed-profile Cell pending -> original Unix/Reader -> actual commit.
//! The original Sparse bridge and source/ACK wrappers remain unchanged.
//! Global profiles support sealed kernels. Split profiles additionally require
//! their original TemporalV2 genesis owner before entering the shared path.

use std::fs::File;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::TemporalTraceConfigV2;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::NeuronModelError;

use super::SequenceReaderHostOutcomeV2;
use super::SequenceReaderHostV2;
use crate::CellSequenceTypedReaderV1;
use crate::CellSequenceBridgeErrorV1;
use crate::SequenceReaderPlanContextV1;
use crate::neuron_microbatch::NeuronFeatureControlErrorV2;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;
use crate::neuron_microbatch::recover_neuron_feature_v2;

/// Already selected source/profile, ordinary Assigned owner and opaque Cell
/// preparation. The attempt file follows E's independent-open/stable-path
/// contract; resources retain their supplied sample semantics across the await.
pub struct CellSequenceTypedDispatchV1<'a, 'source, K: CellKernelV1 = SparseConfig> {
    pub reader: &'a CellSequenceTypedReaderV1<'source>,
    pub context: &'a SequenceReaderPlanContextV1,
    pub control: &'a mut DurableInferenceControl,
    pub attempt_file: File,
    pub resources: NeuronHostResourceSampleV1,
    pub prepared: CellPreparedDispatchV1<K>,
}

impl SequenceReaderHostV2 {
    /// Full-coordinate profile over any sealed kernel, using the same original
    /// control owner, worker, authority and Cell journal supplied by the host.
    pub async fn dispatch_prepared_typed_cell<W: AnchorWitnessStore, K: CellKernelV1>(
        &mut self,
        run: &mut CellPopulationRunV1<W, K>,
        dispatch: CellSequenceTypedDispatchV1<'_, '_, K>,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        dispatch.reader.require_global().map_err(CellSequenceBridgeErrorV1::Cell)?;
        self.dispatch_typed_inner(run, dispatch, clock_micros).await
    }

    /// The profile was bound from the original live/reopened split owner.
    /// Check that same genesis and target before any new pending/control write.
    pub async fn dispatch_prepared_split_cell<W: AnchorWitnessStore>(
        &mut self,
        run: &mut CellPopulationRunV1<W, TemporalTraceConfigV2>,
        dispatch: CellSequenceTypedDispatchV1<'_, '_, TemporalTraceConfigV2>,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        dispatch.reader.require_split(run, &dispatch.prepared.input().scope)
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        self.dispatch_typed_inner(run, dispatch, clock_micros).await
    }

    pub fn recover_typed_cell_step<W: AnchorWitnessStore, K: CellKernelV1>(
        &self,
        run: &mut CellPopulationRunV1<W, K>,
        reader: &CellSequenceTypedReaderV1<'_>,
        context: &SequenceReaderPlanContextV1,
        control: &DurableInferenceControl,
        input: CellStepInputV1,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        reader.require_global().map_err(CellSequenceBridgeErrorV1::Cell)?;
        self.recover_typed_inner(run, reader, context, control, input, clock_micros)
    }

    /// Cold retry uses this already-open original genesis and its actual
    /// control/worker facts. It does not acquire a new grant or dispatch math.
    pub fn recover_split_cell_step<W: AnchorWitnessStore>(
        &self,
        run: &mut CellPopulationRunV1<W, TemporalTraceConfigV2>,
        reader: &CellSequenceTypedReaderV1<'_>,
        context: &SequenceReaderPlanContextV1,
        control: &DurableInferenceControl,
        input: CellStepInputV1,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        reader.require_split(run, &input.scope).map_err(CellSequenceBridgeErrorV1::Cell)?;
        self.recover_typed_inner(run, reader, context, control, input, clock_micros)
    }

    /// Dispatch only a fresh opaque preparation. The host supplies the SAME
    /// original Cell clock epoch after reopening. Cancellation during issuer
    /// await retains witnessed Cell pending(queue=None) and E's durable fence.
    /// A lost queue sample is never synthesized on recovery. No await occurs
    /// between the actual backend boundary and recording its original sample.
    async fn dispatch_typed_inner<W: AnchorWitnessStore, K: CellKernelV1>(
        &mut self,
        run: &mut CellPopulationRunV1<W, K>,
        dispatch: CellSequenceTypedDispatchV1<'_, '_, K>,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        let CellSequenceTypedDispatchV1 {
            reader,
            context,
            control,
            attempt_file,
            resources,
            prepared,
        } = dispatch;
        reader
            .validate_prepared(&prepared)
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        let input = prepared.input().clone();
        if context.scope_digest != input.scope.digest()
            || context.ndu_snapshot_digest != input.ndu_snapshot_digest
        {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        let request = prepared.feature_request();
        let plan = reader
            .freeze_cell_plan(&request, context)
            .map_err(CellSequenceBridgeErrorV1::Provider)?;
        // Validate the existing ordinary owner BEFORE recording Cell pending.
        // An old worker/control fact cannot become this fresh Cell dispatch.
        let previous = recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(CellSequenceBridgeErrorV1::Control)?;
        if previous.is_some()
            || control
                .neuron_feature_record(&request)
                .map_err(NeuronFeatureControlErrorV2::Control)
                .map_err(CellSequenceBridgeErrorV1::Control)?
                .is_some()
            || self.worker.attempted.contains(&plan.digest())
            || self.worker.metrics.contains_recorded_plan(plan.digest())
            || control
                .get(context.request_id.as_str())
                .is_none_or(|record| record.state != RequestState::Assigned)
        {
            return Err(CellSequenceBridgeErrorV1::ReconcileOnly);
        }
        let pending = run
            .admit_deferred_step(prepared, clock_micros())
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        let mut timing = None;
        let mut cell_error = None;
        let outcome = {
            let mut material = reader.bind_request(request, || {
                match run.sample_deferred_dispatch(&pending, clock_micros()) {
                    Ok(sample) => {
                        timing = Some(sample);
                        Ok(())
                    }
                    Err(error) => {
                        cell_error = Some(error);
                        Err(NeuronMicrobatchErrorV1::BackendRejected)
                    }
                }
            });
            self.run_existing_material(&mut material, context, control, attempt_file, resources)
                .await
        };
        if let Some(sample) = timing {
            // Also retain genuine measurements on a numerical/WAL error. An
            // uncertain Cell write takes precedence and requires journal repair.
            run.record_deferred_dispatch(&pending, sample)
                .map_err(CellSequenceBridgeErrorV1::Cell)?;
        }
        if let Some(error) = cell_error {
            return Err(CellSequenceBridgeErrorV1::Cell(error));
        }
        match outcome.map_err(CellSequenceBridgeErrorV1::Host)? {
            SequenceReaderHostOutcomeV2::Executed(_) => {
                self.recover_typed_inner(run, reader, context, control, input, clock_micros)
            }
            SequenceReaderHostOutcomeV2::Recovered(_)
            | SequenceReaderHostOutcomeV2::ReconcileOnly => {
                Err(CellSequenceBridgeErrorV1::ReconcileOnly)
            }
        }
    }

    /// Read ONLY original control+worker facts, then use the unmodified Cell
    /// recover/decide/commit. Exact completed Cell retries return their receipt
    /// without touching source, issuer, worker or clock. None/unknown remains
    /// pending; this function cannot acquire, execute, reset or change cohorts.
    fn recover_typed_inner<W: AnchorWitnessStore, K: CellKernelV1>(
        &self,
        run: &mut CellPopulationRunV1<W, K>,
        reader: &CellSequenceTypedReaderV1<'_>,
        context: &SequenceReaderPlanContextV1,
        control: &DurableInferenceControl,
        input: CellStepInputV1,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        let scope = input.scope.digest();
        let ndu = input.ndu_snapshot_digest;
        let mut readback = TypedCellSequenceReadbackV1 {
            reader,
            context,
            control,
            worker: &self.worker,
            expected_context: context.scope_digest == scope && context.ndu_snapshot_digest == ndu,
            error: None,
        };
        let encoder = reader.typed_encoder::<K>();
        let result = run.recover_step(&encoder, &mut readback, input, clock_micros);
        if let Some(error) = readback.error {
            return Err(error);
        }
        result.map_err(CellSequenceBridgeErrorV1::Cell)
    }
}

struct TypedCellSequenceReadbackV1<'a, 'source> {
    reader: &'a CellSequenceTypedReaderV1<'source>,
    context: &'a SequenceReaderPlanContextV1,
    control: &'a DurableInferenceControl,
    worker: &'a NeuronMicrobatchWorkerV1,
    expected_context: bool,
    error: Option<CellSequenceBridgeErrorV1>,
}

impl CellInferenceReadbackPortV1 for TypedCellSequenceReadbackV1<'_, '_> {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let result = (|| {
            if !self.expected_context {
                return Err(CellSequenceBridgeErrorV1::Cell(
                    CellExecutionError::ScopeMismatch,
                ));
            }
            let plan = self
                .reader
                .freeze_cell_plan(request, self.context)
                .map_err(CellSequenceBridgeErrorV1::Provider)?;
            recover_neuron_feature_v2(self.control, self.worker, &plan)
                .map_err(CellSequenceBridgeErrorV1::Control)
        })();
        match result {
            Ok(receipt) => Ok(receipt),
            Err(error) => {
                self.error = Some(error);
                Err(NeuronModelError::Indeterminate)
            }
        }
    }
}
