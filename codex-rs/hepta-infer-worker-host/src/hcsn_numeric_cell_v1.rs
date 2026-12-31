//! Real two-model Cell dispatch through the existing Unix/FinalUse worker host.
//! No assignment, reservation, grant issuer, source admission or authority owner
//! is created here. Completed retries inspect original facts before any acquire.

use std::fmt;
use std::fs::File;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::HcsnProjectedNumeric32KernelV1;
use codex_hepta_neuron::NeuronModelError;

use super::SequenceReaderHostErrorV2;
use super::SequenceReaderHostOutcomeV2;
use super::SequenceReaderHostV2;
use crate::HcsnNumeric32ProviderV1;
use crate::HcsnNumeric32SourceV1;
use crate::SequenceProviderErrorV1;
use crate::SequenceReaderPlanContextV1;
use crate::neuron_microbatch::NeuronFeatureControlErrorV2;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;
use crate::neuron_microbatch::recover_neuron_feature_v2;

pub struct HcsnNumeric32DispatchV1<'a> {
    pub provider: &'a HcsnNumeric32ProviderV1,
    pub source: &'a HcsnNumeric32SourceV1,
    pub context: &'a SequenceReaderPlanContextV1,
    pub control: &'a mut DurableInferenceControl,
    pub attempt_file: File,
    pub resources: NeuronHostResourceSampleV1,
    pub prepared: CellPreparedDispatchV1<HcsnProjectedNumeric32KernelV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnNumeric32BridgeErrorV1 {
    Cell(CellExecutionError),
    Provider(SequenceProviderErrorV1),
    Host(SequenceReaderHostErrorV2),
    Control(NeuronFeatureControlErrorV2),
    ReconcileOnly,
}
impl fmt::Display for HcsnNumeric32BridgeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for HcsnNumeric32BridgeErrorV1 {}

impl SequenceReaderHostV2 {
    /// Selected real affine provider, original immutable event and full typed
    /// Cell preparation. The existing host owns the sole grant acquisition and
    /// the existing worker owns the sole claim. The original monotonic clock
    /// epoch must survive recovery; it is never substituted with Unix time.
    pub async fn dispatch_hcsn_numeric32<W: AnchorWitnessStore>(
        &mut self,
        run: &mut CellPopulationRunV1<W, HcsnProjectedNumeric32KernelV1>,
        dispatch: HcsnNumeric32DispatchV1<'_>,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, HcsnNumeric32BridgeErrorV1> {
        let HcsnNumeric32DispatchV1 {
            provider,
            source,
            context,
            control,
            attempt_file,
            resources,
            prepared,
        } = dispatch;
        provider
            .validate_prepared(source, &prepared)
            .map_err(HcsnNumeric32BridgeErrorV1::Cell)?;
        let request = prepared.feature_request();
        let plan = provider
            .freeze_plan(source, &request, context)
            .map_err(HcsnNumeric32BridgeErrorV1::Provider)?;
        // Read original control/worker facts before Cell pending or acquisition.
        let previous = recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(HcsnNumeric32BridgeErrorV1::Control)?;
        if previous.is_some()
            || control
                .neuron_feature_record(&request)
                .map_err(NeuronFeatureControlErrorV2::Control)
                .map_err(HcsnNumeric32BridgeErrorV1::Control)?
                .is_some()
            || self.worker.attempted.contains(&plan.digest())
            || self.worker.metrics.contains_recorded_plan(plan.digest())
            || control
                .get(context.request_id.as_str())
                .is_none_or(|record| record.state != RequestState::Assigned)
        {
            return Err(HcsnNumeric32BridgeErrorV1::ReconcileOnly);
        }
        let pending = run
            .admit_deferred_step(prepared, clock_micros())
            .map_err(HcsnNumeric32BridgeErrorV1::Cell)?;
        let mut timing = None;
        let mut cell_error = None;
        let outcome = {
            let mut material = provider.bind_request(source, request, || {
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
            // Retain actual host wait on numerical or WAL failure as well.
            // If this write is uncertain, no fabricated zero replaces it.
            run.record_deferred_dispatch(&pending, sample)
                .map_err(HcsnNumeric32BridgeErrorV1::Cell)?;
        }
        if let Some(error) = cell_error {
            return Err(HcsnNumeric32BridgeErrorV1::Cell(error));
        }
        match outcome.map_err(HcsnNumeric32BridgeErrorV1::Host)? {
            SequenceReaderHostOutcomeV2::Executed(_) => {
                self.recover_hcsn_numeric32(run, provider, source, context, control, clock_micros)
            }
            SequenceReaderHostOutcomeV2::Recovered(_)
            | SequenceReaderHostOutcomeV2::ReconcileOnly => {
                Err(HcsnNumeric32BridgeErrorV1::ReconcileOnly)
            }
        }
    }

    /// Read original control/worker facts, then use existing Cell recovery and
    /// local HCSN decide/commit. No affine invocation, acquire or claim repeats.
    /// Exact completed Cell retries return before source/worker readback, clock
    /// sampling or issuer contact. Pending work with missing cost or uncertain
    /// WAL facts stays unresolved, and source expiry is never renewed.
    pub fn recover_hcsn_numeric32<W: AnchorWitnessStore>(
        &self,
        run: &mut CellPopulationRunV1<W, HcsnProjectedNumeric32KernelV1>,
        provider: &HcsnNumeric32ProviderV1,
        source: &HcsnNumeric32SourceV1,
        context: &SequenceReaderPlanContextV1,
        control: &DurableInferenceControl,
        clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, HcsnNumeric32BridgeErrorV1> {
        let mut readback = Numeric32ReadbackV1 {
            provider,
            source,
            context,
            control,
            worker: &self.worker,
            error: None,
        };
        let result = run.recover_step(
            provider.projection().input_profile(),
            &mut readback,
            source.event().input().clone(),
            clock_micros,
        );
        if let Some(error) = readback.error {
            return Err(error);
        }
        result.map_err(HcsnNumeric32BridgeErrorV1::Cell)
    }
}

struct Numeric32ReadbackV1<'a> {
    provider: &'a HcsnNumeric32ProviderV1,
    source: &'a HcsnNumeric32SourceV1,
    context: &'a SequenceReaderPlanContextV1,
    control: &'a DurableInferenceControl,
    worker: &'a NeuronMicrobatchWorkerV1,
    error: Option<HcsnNumeric32BridgeErrorV1>,
}

impl CellInferenceReadbackPortV1 for Numeric32ReadbackV1<'_> {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let result = (|| {
            let plan = self
                .provider
                .freeze_plan(self.source, request, self.context)
                .map_err(HcsnNumeric32BridgeErrorV1::Provider)?;
            recover_neuron_feature_v2(self.control, self.worker, &plan)
                .map_err(HcsnNumeric32BridgeErrorV1::Control)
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

#[cfg(all(test, target_os = "linux"))]
#[path = "hcsn_numeric_cell_tests.rs"]
mod tests;
