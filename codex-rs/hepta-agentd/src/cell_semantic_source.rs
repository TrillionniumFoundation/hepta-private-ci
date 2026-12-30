//! Source-bound measured semantic activations. The full signed FP32 vector,
//! exact producer bytes and original operation prefix are retained together.
//! This module neither projects into the V1 head nor manufactures an outcome.

#[cfg(unix)]
use std::collections::BTreeMap;
#[cfg(unix)]
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use serde::Deserialize;

use super::cell_semantic_wire::*;

#[cfg(unix)]
#[path = "cell_semantic_source_cost.rs"]
mod source_cost;

#[cfg(unix)]
pub(super) struct SemanticSourceExpectationV1<'a> {
    pub encoder: &'a SemanticEncoderIdentityV1,
    pub checkpoint: Digest32,
    pub base: Digest32,
    pub width: usize,
    pub implementation_manifest: &'a [u8],
}

#[cfg(unix)]
pub(super) struct SemanticProcessSourceV1<'a> {
    pub response: &'a [u8],
    pub operations: &'a [u8],
    pub plan: &'a [u8],
    pub elapsed_nanos: u128,
}

#[cfg(unix)]
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct CandidatePrediction {
    candidate_id: String,
    evidence_sha256: String,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64_vector")]
    features: Vec<f64>,
    features_f32le_sha256: String,
    feature_operation_id: String,
    prediction_operation_id: String,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    estimated_goal_error: f64,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    estimated_success: f64,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    raw_goal_error_score: f64,
}

#[cfg(unix)]
#[derive(Deserialize)]
struct OriginalReadoutNumbers {
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    estimated_goal_error: f64,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    raw_goal_error_score: f64,
}

#[cfg(unix)]
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct JournalPrefix {
    name: String,
    prefix_bytes: u64,
    prefix_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct SemanticInferenceCostV1 {
    pub assessments: u64,
    pub forward_passes: u64,
    pub input_tokens: u64,
}

#[cfg(unix)]
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct PredictionResponse {
    schema: String,
    status: String,
    request_id: String,
    request_sha256: String,
    journal_id: String,
    checkpoint_sha256: String,
    encoder_identity: SemanticEncoderIdentityV1,
    candidates: [CandidatePrediction; 2],
    score_semantics: String,
    source_journal: JournalPrefix,
    inference_cost: SemanticInferenceCostV1,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    request_wall_seconds: f64,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    session_wall_seconds: f64,
}

/// Actual complete tensor plus its original operation identity. An estimated
/// success probability is descriptive, not a certified confidence or effect
/// permission. Raw vectors are never overwritten by projections or Q24 values.
pub struct SemanticActivationV1 {
    candidate_id: String,
    values: Vec<f32>,
    tensor_digest: Digest32,
    evidence_digest: Digest32,
    feature_operation_id: String,
    prediction_operation_id: String,
    estimated_success: f64,
    raw_goal_error_score: f64,
}

impl SemanticActivationV1 {
    pub fn candidate_id(&self) -> &str {
        &self.candidate_id
    }
    pub fn values(&self) -> &[f32] {
        &self.values
    }
    pub fn tensor_digest(&self) -> Digest32 {
        self.tensor_digest
    }
    pub fn evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }
    pub fn feature_operation_id(&self) -> &str {
        &self.feature_operation_id
    }
    pub fn prediction_operation_id(&self) -> &str {
        &self.prediction_operation_id
    }
    pub fn estimated_success(&self) -> f64 {
        self.estimated_success
    }
    pub fn raw_goal_error_score(&self) -> f64 {
        self.raw_goal_error_score
    }
}

/// Constructed only after the live child has terminated and its exact output
/// and journal prefix have been checked. Source content is descriptive until
/// admitted by the existing Memory and evidence owners.
pub struct SoftwarePredictionObservationV1 {
    request: SoftwareInferenceRequestV1,
    encoder: SemanticEncoderIdentityV1,
    checkpoint_digest: Digest32,
    base_digest: Digest32,
    implementation_digest: Digest32,
    activations: [SemanticActivationV1; 2],
    cost: SemanticInferenceCostV1,
    source: Vec<u8>,
    source_digest: Digest32,
    process_elapsed_nanos: u128,
    request_wall_seconds: f64,
    session_wall_seconds: f64,
}

impl SoftwarePredictionObservationV1 {
    pub fn request(&self) -> &SoftwareInferenceRequestV1 {
        &self.request
    }
    pub fn encoder(&self) -> &SemanticEncoderIdentityV1 {
        &self.encoder
    }
    pub fn checkpoint_digest(&self) -> Digest32 {
        self.checkpoint_digest
    }
    pub fn base_digest(&self) -> Digest32 {
        self.base_digest
    }
    pub fn implementation_digest(&self) -> Digest32 {
        self.implementation_digest
    }
    pub fn activations(&self) -> &[SemanticActivationV1; 2] {
        &self.activations
    }
    pub fn cost(&self) -> &SemanticInferenceCostV1 {
        &self.cost
    }
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    /// Includes actual process start, model load, inference, termination and I/O.
    pub fn process_elapsed_nanos(&self) -> u128 {
        self.process_elapsed_nanos
    }
    pub fn measured_service_seconds(&self) -> (f64, f64) {
        (self.request_wall_seconds, self.session_wall_seconds)
    }

    #[cfg(unix)]
    pub(super) fn from_completed_process(
        request: SoftwareInferenceRequestV1,
        expected: SemanticSourceExpectationV1<'_>,
        original: SemanticProcessSourceV1<'_>,
    ) -> SemanticPredictionResultV1<Self> {
        let SemanticProcessSourceV1 {
            response: response_bytes,
            operations: source_prefix,
            plan: plan_bytes,
            elapsed_nanos: process_elapsed_nanos,
        } = original;
        let feature_width = expected.width;
        if response_bytes.len() > 256 * 1024
            || source_prefix.len() > 512 * 1024
            || !(1..=1024).contains(&feature_width)
            || process_elapsed_nanos == 0
            || source_prefix.last() != Some(&b'\n')
            || plan_bytes.len() > 64 * 1024
        {
            return Err("bounded actual semantic source required".into());
        }
        let response: PredictionResponse = serde_json::from_slice(response_bytes)?;
        let request_bytes = request.canonical_bytes()?;
        response.encoder_identity.validate()?;
        let plan = plan_bytes
            .strip_suffix(b"\n")
            .ok_or("original plan must retain its complete line")?;
        let plan_value: serde_json::Value = serde_json::from_slice(plan)?;
        if response.schema != "hepta.software-inference-response.v1"
            || response.status != "COMPLETED"
            || response.request_id != request.request_id
            || require_digest(&response.request_sha256)? != Digest32::of_bytes(&request_bytes)
            || require_digest(&response.checkpoint_sha256)? != expected.checkpoint
            || require_digest(&response.journal_id)? != Digest32::of_bytes(plan)
            || plan_value["checkpoint_sha256"] != response.checkpoint_sha256
            || plan_value["schema"] != "hepta.software-live-pred-plan.v1"
            || &response.encoder_identity != expected.encoder
            || response.source_journal.name != "operations.jsonl"
            || response.source_journal.prefix_bytes != source_prefix.len() as u64
            || require_digest(&response.source_journal.prefix_sha256)?
                != Digest32::of_bytes(source_prefix)
            || response.inference_cost.assessments != 2
            || response.inference_cost.forward_passes != 2
            || !(1..=1024).contains(&response.inference_cost.input_tokens)
            || response.score_semantics
                != "development-calibrated estimated goal_error; not a correctness certificate"
            || !response.request_wall_seconds.is_finite()
            || !response.session_wall_seconds.is_finite()
            || response.request_wall_seconds < 0.0
            || response.session_wall_seconds < response.request_wall_seconds
        {
            return Err("live semantic response differs from its original request, encoder, checkpoint or cost".into());
        }
        let mut operations = BTreeMap::new();
        let mut readout_numbers = BTreeMap::new();
        let mut ordered = Vec::new();
        for line in source_prefix
            .split(|b| *b == b'\n')
            .filter(|line| !line.is_empty())
        {
            let value: serde_json::Value = serde_json::from_slice(line)?;
            let id = value["operation_id"]
                .as_str()
                .ok_or("operation identity missing")?
                .to_owned();
            if value["kind"] == "trained_pred_readout" {
                readout_numbers.insert(
                    id.clone(),
                    serde_json::from_slice::<OriginalReadoutNumbers>(line)?,
                );
            }
            ordered.push(value.clone());
            if !identifier(&id) || operations.insert(id, value).is_some() {
                return Err("duplicate original source operation".into());
            }
        }
        source_cost::require_actual_cost(&ordered, &request.request_id, &response.inference_cost)?;
        let mut used = BTreeSet::new();
        let mut activations = Vec::new();
        for (candidate, original) in response.candidates.into_iter().zip(&request.candidates) {
            let view_digest = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
                &original.view,
            )?)?);
            if candidate.candidate_id != original.candidate_id
                || candidate.features.len() != feature_width
                || require_digest(&candidate.evidence_sha256)? != view_digest
                || [
                    &candidate.feature_operation_id,
                    &candidate.prediction_operation_id,
                ]
                .into_iter()
                .any(|id| !identifier(id) || !used.insert(id.clone()))
                || [
                    candidate.estimated_goal_error,
                    candidate.estimated_success,
                    candidate.raw_goal_error_score,
                ]
                .into_iter()
                .any(|p| !p.is_finite() || !(0.0..=1.0).contains(&p))
                || (candidate.estimated_success - (1.0 - candidate.estimated_goal_error)).abs()
                    > f64::EPSILON
            {
                return Err("semantic candidate or probability binding changed".into());
            }
            let mut values = Vec::with_capacity(feature_width);
            let mut tensor = Vec::with_capacity(feature_width * 4);
            for value in &candidate.features {
                let exact = *value as f32;
                if !value.is_finite() || f64::from(exact) != *value {
                    return Err(
                        "semantic vector is not exact finite FP32; clipping is forbidden".into(),
                    );
                }
                tensor.extend_from_slice(&exact.to_le_bytes());
                values.push(exact);
            }
            let tensor_digest = Digest32::of_bytes(&tensor);
            if require_digest(&candidate.features_f32le_sha256)? != tensor_digest {
                return Err("actual complete FP32 tensor digest changed".into());
            }
            let feature = operations
                .get(&candidate.feature_operation_id)
                .ok_or("feature operation absent")?;
            let prediction = operations
                .get(&candidate.prediction_operation_id)
                .ok_or("prediction operation absent")?;
            let numbers = readout_numbers
                .get(&candidate.prediction_operation_id)
                .ok_or("original numerical readout operation absent")?;
            for (operation, kind) in [
                (feature, "model_features"),
                (prediction, "trained_pred_readout"),
            ] {
                if operation["kind"] != kind
                    || operation["status"] != "completed"
                    || operation["context"]["request_id"] != request.request_id
                    || operation["context"]["candidate_id"] != candidate.candidate_id
                    || operation["context"]["stage"] != "predecision"
                    || operation["wall_ns"].as_u64().is_none()
                    || operation["cpu_ns"].as_u64().is_none()
                {
                    return Err("actual semantic operation context or cost mismatch".into());
                }
            }
            let feature_view: SoftwarePublicViewV1 =
                serde_json::from_value(feature["view"].clone())?;
            if feature_view != original.view
                || feature["evidence_sha256"] != candidate.evidence_sha256
                || feature["feature_dimension"].as_u64() != Some(feature_width as u64)
                || feature["model"] != "qwen"
                || feature["role"] != "neutral"
                || feature["inference_kind"] != "frozen_final_hidden"
                || feature["base_sha256"].as_str() != Some(expected.base.to_string().as_str())
                || prediction["feature_operation_id"] != candidate.feature_operation_id
                || prediction["checkpoint_sha256"] != response.checkpoint_sha256
                || prediction["features_f32le_sha256"] != candidate.features_f32le_sha256
                || numbers.estimated_goal_error != candidate.estimated_goal_error
                || numbers.raw_goal_error_score != candidate.raw_goal_error_score
            {
                return Err(
                    "prediction does not consume the original measured feature operation".into(),
                );
            }
            activations.push(SemanticActivationV1 {
                candidate_id: candidate.candidate_id,
                values,
                tensor_digest,
                evidence_digest: view_digest,
                feature_operation_id: candidate.feature_operation_id,
                prediction_operation_id: candidate.prediction_operation_id,
                estimated_success: candidate.estimated_success,
                raw_goal_error_score: candidate.raw_goal_error_score,
            });
        }
        let mut source = b"hepta.agentd.complete-live-semantic-source.v2".to_vec();
        for bytes in [
            &request_bytes[..],
            response_bytes,
            source_prefix,
            plan_bytes,
            expected.implementation_manifest,
            &process_elapsed_nanos.to_le_bytes(),
        ] {
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            source.extend_from_slice(bytes);
        }
        let source_digest = Digest32::of_bytes(&source);
        Ok(Self {
            request,
            encoder: response.encoder_identity,
            checkpoint_digest: expected.checkpoint,
            base_digest: expected.base,
            implementation_digest: Digest32::of_bytes(expected.implementation_manifest),
            activations: activations
                .try_into()
                .map_err(|_| "two measured activations required")?,
            cost: response.inference_cost,
            source,
            source_digest,
            process_elapsed_nanos,
            request_wall_seconds: response.request_wall_seconds,
            session_wall_seconds: response.session_wall_seconds,
        })
    }
}
