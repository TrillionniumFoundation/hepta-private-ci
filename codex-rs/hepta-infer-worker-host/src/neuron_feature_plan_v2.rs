//! Complete, non-authorizing identity for one feature request. V1 batch plans
//! retain their original meaning; they cannot be promoted into this profile.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::neuron_feature_runtime_tuple_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;

use super::BindingProfile;
use super::NeuronBatchHeadV1;
use super::NeuronFrozenFeatureV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchPlanV1;

/// A single bounded feature request and its exact selected runtime. The inner
/// legacy-shaped batch is private so callers cannot downgrade this to the
/// unsigned reference path or omit the complete feature binding.
#[derive(Clone, Debug)]
pub struct NeuronFeaturePlanV2 {
    pub(super) plan: NeuronMicrobatchPlanV1,
    pub(super) request: NeuronFeatureRequestV1,
    pub(super) runtime: NeuronModelRuntimeTupleV1,
}

impl NeuronFeaturePlanV2 {
    /// Freeze complete request/runtime identity and the existing principal,
    /// scope, source/NDU, authority epoch, worker, reservation and deadline.
    /// The source tokenizer/normalizer and selected model runtime are bound
    /// separately; this does not assume they describe the same pipeline stage.
    /// Host selection and current lease evidence remain external requirements.
    pub fn freeze(
        worker_id: StableId,
        snapshot: Arc<NeuronFrozenFeatureV1>,
        deadline_unix_ms: u64,
        reservation_id: StableId,
        request: NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
    ) -> Result<Self, NeuronMicrobatchErrorV1> {
        if request.generation != snapshot.identity().generation {
            return Err(NeuronMicrobatchErrorV1::GenerationMismatch);
        }
        if request.encoder_digest != snapshot.identity().encoder_digest
            || request.feature_vector_q24 != snapshot.features_q24()
        {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        }
        let request_digest = neuron_feature_request_digest_v1(&request)
            .map_err(|_| NeuronMicrobatchErrorV1::InvalidPlan)?;
        let runtime_digest = neuron_feature_runtime_tuple_digest_v1(&(&request).into(), &runtime)
            .map_err(|_| NeuronMicrobatchErrorV1::InvalidPlan)?;
        let head = NeuronBatchHeadV1 {
            request_id: request.request_id.clone(),
            reservation_id,
            head_digest: request.head_digest,
            expected_width: request.expected_output_width,
        };
        let mut plan =
            NeuronMicrobatchPlanV1::freeze(worker_id, snapshot, deadline_unix_ms, vec![head])?;
        let mut bytes = b"hepta.neuron.feature-plan.v2\0".to_vec();
        bytes.extend_from_slice(plan.digest.as_array());
        bytes.extend_from_slice(request_digest.as_array());
        bytes.extend_from_slice(runtime_digest.as_array());
        plan.digest = Digest32::of_bytes(&bytes);
        plan.binding_profile = BindingProfile::FeatureV2;
        Ok(Self {
            plan,
            request,
            runtime,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.plan.digest()
    }

    /// An issuer proposal, never an executable grant. V2 has a distinct
    /// destination plus scope/payload domains; a V1 grant cannot authorize it.
    pub fn final_use_binding(&self) -> FinalUseBinding {
        self.plan.final_use_binding()
    }

    pub fn request(&self) -> &NeuronFeatureRequestV1 {
        &self.request
    }

    pub fn runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }
}

#[cfg(test)]
#[path = "neuron_feature_plan_v2_tests.rs"]
mod tests;
