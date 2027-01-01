//! Complete issuer proposal. This new JSON profile does not change V1 wire
//! encodings or digests and does not establish source/Cell/Circuit admission.

use std::sync::Arc;

use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::NeuronFeaturePlanV2;
use super::NeuronFrozenFeatureV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronSnapshotIdentityV1;

/// Bounded by the authority transport before deserialization. Every field is
/// proposal data; even a valid reconstruction is not an executable grant.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureGrantProposalV2 {
    pub worker_id: String,
    pub reservation_id: String,
    pub deadline_unix_ms: u64,
    pub subject_id: String,
    pub generation: u64,
    pub authority_epoch: u64,
    pub scope_digest: [u8; 32],
    pub ndu_snapshot_digest: [u8; 32],
    pub encoder_digest: [u8; 32],
    pub source_tokenizer_digest: [u8; 32],
    pub source_normalizer_digest: [u8; 32],
    pub source_digest: [u8; 32],
    pub request_id: String,
    pub model_id: String,
    pub head_digest: [u8; 32],
    pub weights_digest: [u8; 32],
    pub input_digest: [u8; 32],
    pub features_q24: Vec<i64>,
    pub expected_output_width: usize,
    pub model_manifest_digest: [u8; 32],
    pub model_tokenizer_digest: [u8; 32],
    pub model_preprocessor_digest: [u8; 32],
    pub quantization_digest: [u8; 32],
    pub runtime_digest: [u8; 32],
    pub device_digest: [u8; 32],
}

impl NeuronFeatureGrantProposalV2 {
    pub fn from_plan(plan: &NeuronFeaturePlanV2) -> Result<Self, NeuronMicrobatchErrorV1> {
        let [head] = plan.plan.heads.as_slice() else {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        };
        let source = plan.plan.snapshot.identity();
        let request = plan.request();
        let runtime = plan.runtime();
        Ok(Self {
            worker_id: plan.plan.worker_id.as_str().to_owned(),
            reservation_id: head.reservation_id.as_str().to_owned(),
            deadline_unix_ms: plan.plan.deadline_unix_ms,
            subject_id: source.subject_id.as_str().to_owned(),
            generation: source.generation.get(),
            authority_epoch: source.authority_epoch,
            scope_digest: source.scope_digest.into_array(),
            ndu_snapshot_digest: source.ndu_snapshot_digest.into_array(),
            encoder_digest: source.encoder_digest.into_array(),
            source_tokenizer_digest: source.tokenizer_digest.into_array(),
            source_normalizer_digest: source.normalizer_digest.into_array(),
            source_digest: source.source_digest.into_array(),
            request_id: request.request_id.as_str().to_owned(),
            model_id: request.model_id.as_str().to_owned(),
            head_digest: request.head_digest.into_array(),
            weights_digest: request.weights_digest.into_array(),
            input_digest: request.input_digest.into_array(),
            features_q24: request.feature_vector_q24.clone(),
            expected_output_width: request.expected_output_width,
            model_manifest_digest: runtime.model_manifest_digest.into_array(),
            model_tokenizer_digest: runtime.tokenizer_digest.into_array(),
            model_preprocessor_digest: runtime.preprocessor_digest.into_array(),
            quantization_digest: runtime.quantization_digest.into_array(),
            runtime_digest: runtime.runtime_digest.into_array(),
            device_digest: runtime.device_digest.into_array(),
        })
    }

    /// Recompute through the existing complete V2 constructors. An independent
    /// issuer must additionally consult its current owner/lease/policy state.
    pub fn freeze(&self) -> Result<NeuronFeaturePlanV2, NeuronMicrobatchErrorV1> {
        let id =
            |value: &str| StableId::new(value).map_err(|_| NeuronMicrobatchErrorV1::InvalidPlan);
        let generation =
            Generation::new(self.generation).map_err(|_| NeuronMicrobatchErrorV1::InvalidPlan)?;
        let digest = Digest32::from_array;
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id(&self.subject_id)?,
                scope_digest: digest(self.scope_digest),
                ndu_snapshot_digest: digest(self.ndu_snapshot_digest),
                generation,
                authority_epoch: self.authority_epoch,
                encoder_digest: digest(self.encoder_digest),
                tokenizer_digest: digest(self.source_tokenizer_digest),
                normalizer_digest: digest(self.source_normalizer_digest),
                source_digest: digest(self.source_digest),
            },
            self.features_q24.clone(),
        )?;
        NeuronFeaturePlanV2::freeze(
            id(&self.worker_id)?,
            Arc::new(snapshot),
            self.deadline_unix_ms,
            id(&self.reservation_id)?,
            NeuronFeatureRequestV1 {
                request_id: id(&self.request_id)?,
                generation,
                model_id: id(&self.model_id)?,
                encoder_digest: digest(self.encoder_digest),
                head_digest: digest(self.head_digest),
                weights_digest: digest(self.weights_digest),
                input_digest: digest(self.input_digest),
                feature_vector_q24: self.features_q24.clone(),
                expected_output_width: self.expected_output_width,
            },
            NeuronModelRuntimeTupleV1 {
                model_id: id(&self.model_id)?,
                model_manifest_digest: digest(self.model_manifest_digest),
                weights_digest: digest(self.weights_digest),
                tokenizer_digest: digest(self.model_tokenizer_digest),
                preprocessor_digest: digest(self.model_preprocessor_digest),
                quantization_digest: digest(self.quantization_digest),
                runtime_digest: digest(self.runtime_digest),
                device_digest: digest(self.device_digest),
            },
        )
    }
}
