//! Async acquisition for an already assigned ordinary feature request.
//!
//! No source selection, Cell/Circuit admission, reservation, assignment, token
//! settlement or implicit retry occurs here. Those remain real host-owner
//! dependencies. This entry does not activate Agentd or implement its synchronous
//! Cell port, and the returned model receipt excludes issuer/host queue time.

use std::fmt;
use std::fs::File;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::NeuronFeatureControlErrorV2;
use super::NeuronFeaturePlanV2;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchWorkerV1;
use super::recover_neuron_feature_v2;
use super::system_unix_ms;
use crate::SequenceProviderErrorV1;
use crate::SequenceReaderDispatchV1;
use crate::SequenceReaderPlanContextV1;
use crate::SequenceReaderProviderV1;
use crate::final_use_authorizer::NeuronFeatureGrantAcquisitionErrorV2;
use crate::final_use_authorizer::UnixFinalUseAuthorizer;

#[path = "neuron_feature_acquisition_fence_v2.rs"]
mod acquisition_fence;
use acquisition_fence::AcquisitionFenceV2;
pub use acquisition_fence::NeuronFeatureAcquisitionFenceErrorV2;

/// Internal selected material reconstructs its complete plan and enters the
/// original authorized worker. This trait is not an external backend API.
pub(crate) trait SequenceHostMaterialV1 {
    fn freeze_plan(
        &self,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1>;
    fn run_authorized(
        &mut self,
        dispatch: SequenceReaderDispatchV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, SequenceProviderErrorV1>;
}

struct ScalarMaterial<'a>(&'a SequenceReaderProviderV1);

impl SequenceHostMaterialV1 for ScalarMaterial<'_> {
    fn freeze_plan(
        &self,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.0.freeze_plan(context)
    }
    fn run_authorized(
        &mut self,
        dispatch: SequenceReaderDispatchV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, SequenceProviderErrorV1> {
        self.0.run_authorized(dispatch)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceReaderHostOutcomeV2 {
    Executed(Box<NeuronFeatureReceiptV1>),
    Recovered(Box<NeuronFeatureReceiptV1>),
    ReconcileOnly,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceReaderHostErrorV2 {
    Provider(SequenceProviderErrorV1),
    Control(NeuronFeatureControlErrorV2),
    Worker(NeuronMicrobatchErrorV1),
    Fence(NeuronFeatureAcquisitionFenceErrorV2),
    Acquisition(NeuronFeatureGrantAcquisitionErrorV2),
}

impl fmt::Display for SequenceReaderHostErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for SequenceReaderHostErrorV2 {}

/// One original worker and the exact authorizer whose shared verifier it owns.
/// No verifier getter, replacement worker, new signer or authority store exists.
pub struct SequenceReaderHostV2 {
    authorizer: UnixFinalUseAuthorizer,
    worker: NeuronMicrobatchWorkerV1,
}

impl UnixFinalUseAuthorizer {
    pub fn into_sequence_reader_host(
        self,
        worker_id: StableId,
        generation: Generation,
        scope_digest: Digest32,
        metrics: NeuronMetricsGroupCommitWriterV1,
    ) -> Result<SequenceReaderHostV2, NeuronMicrobatchErrorV1> {
        let worker =
            self.new_neuron_feature_worker(worker_id, generation, scope_digest, metrics)?;
        Ok(SequenceReaderHostV2 {
            authorizer: self,
            worker,
        })
    }
}

impl SequenceReaderHostV2 {
    /// Use the host's original attempt file, including after cancellation or
    /// restart. Existing facts are read back without contacting the issuer.
    /// Missing/uncertain results never permit another acquire or computation.
    /// Each contender must independently open the same host-owned file; do not
    /// pass cloned/duplicated/inherited aliases that can concurrently manipulate
    /// its lock, seek position or bytes. The host preserves the directory entry.
    /// Resources are supplied before the async wait and retain only their own
    /// sample semantics; they do not measure this entire host invocation.
    pub async fn run_existing(
        &mut self,
        provider: &SequenceReaderProviderV1,
        context: &SequenceReaderPlanContextV1,
        control: &mut DurableInferenceControl,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<SequenceReaderHostOutcomeV2, SequenceReaderHostErrorV2> {
        self.run_existing_material(
            &mut ScalarMaterial(provider),
            context,
            control,
            attempt_file,
            resources,
        )
        .await
    }

    async fn run_existing_material<M: SequenceHostMaterialV1>(
        &mut self,
        material: &mut M,
        context: &SequenceReaderPlanContextV1,
        control: &mut DurableInferenceControl,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<SequenceReaderHostOutcomeV2, SequenceReaderHostErrorV2> {
        let plan = material
            .freeze_plan(context)
            .map_err(SequenceReaderHostErrorV2::Provider)?;
        let mut fence = AcquisitionFenceV2::open(attempt_file, plan.digest())
            .map_err(SequenceReaderHostErrorV2::Fence)?;
        if let Some(receipt) = recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(SequenceReaderHostErrorV2::Control)?
        {
            return Ok(SequenceReaderHostOutcomeV2::Recovered(Box::new(receipt)));
        }
        if fence.has_attempt()
            || control
                .neuron_feature_record(plan.request())
                .map_err(NeuronFeatureControlErrorV2::Control)
                .map_err(SequenceReaderHostErrorV2::Control)?
                .is_some()
            || self.worker.attempted.contains(&plan.digest())
            || self.worker.metrics.contains_recorded_plan(plan.digest())
            || control
                .get(context.request_id.as_str())
                .is_none_or(|record| record.state != RequestState::Assigned)
        {
            return Ok(SequenceReaderHostOutcomeV2::ReconcileOnly);
        }
        self.worker
            .preflight(
                system_unix_ms().map_err(SequenceReaderHostErrorV2::Worker)?,
                &plan.plan,
                /*frames*/ 2,
            )
            .map_err(SequenceReaderHostErrorV2::Worker)?;
        // This is the first durable host-attempt write, NOT worker dispatch or
        // a numerical fact. It must finish before polling the issuer future.
        fence
            .record_attempt()
            .map_err(SequenceReaderHostErrorV2::Fence)?;
        let acquired = self
            .authorizer
            .acquire_neuron_feature_v2(&plan)
            .await
            .map_err(SequenceReaderHostErrorV2::Acquisition)?;
        let rebuilt = material
            .freeze_plan(context)
            .map_err(SequenceReaderHostErrorV2::Provider)?;
        if rebuilt.digest() != plan.digest() {
            return Err(SequenceReaderHostErrorV2::Control(
                NeuronFeatureControlErrorV2::BindingMismatch,
            ));
        }
        // C reconstructs again; B checks the ordinary owner and the original
        // worker owns the sole claim, current revocation fence and both WALs.
        let receipt = material
            .run_authorized(SequenceReaderDispatchV1 {
                worker: &mut self.worker,
                control,
                context,
                signed: acquired.signed(),
                resources,
            })
            .map_err(SequenceReaderHostErrorV2::Provider)?;
        drop(fence);
        Ok(SequenceReaderHostOutcomeV2::Executed(Box::new(receipt)))
    }
}

#[path = "cell_sequence_bridge_v1.rs"]
mod cell_bridge;
pub use cell_bridge::CellSequenceBridgeErrorV1;
pub use cell_bridge::CellSequenceDispatchV1;

#[path = "neuron_sequence_bridge_v1.rs"]
mod neuron_bridge;
pub use neuron_bridge::NeuronSequenceBridgeErrorV1;
pub use neuron_bridge::NeuronSequenceCommitV1;
pub use neuron_bridge::NeuronSequenceDispatchV1;
pub use neuron_bridge::NeuronSequenceOriginV1;
pub use neuron_bridge::NeuronSequencePublicationV1;
pub use neuron_bridge::PreparedNeuronSequenceV1;
pub use neuron_bridge::SequenceNeuronOwnerV1;
