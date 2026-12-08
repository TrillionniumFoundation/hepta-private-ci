//! Complete original feature-only process material. This parses content, not
//! CURRENT, source permission, a training label, or an adopted prediction.
use crate::{FrozenSoftwareFeatureBasisV1, SemanticInferenceCostV1, SemanticPredictionResultV1 as Result, SoftwareInferenceRequestV1, SoftwarePublicViewV1};
use crate::cell_semantic_wire::{identifier, public_canonical_bytes, require_digest};
use crate::frozen_software_feature_basis::{FEATURE_SEMANTICS, WIDTH};
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::{Value, value::RawValue};
use std::collections::{BTreeMap, BTreeSet};

#[path="frozen_software_feature_original.rs"]
mod original;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Candidate {
    candidate_id: String, evidence_sha256: String, features: Box<RawValue>,
    features_f32le_sha256: String, feature_operation_id: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Prefix { name: String, prefix_bytes: u64, prefix_sha256: String }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Response {
    schema: String, status: String, request_id: String, request_sha256: String,
    basis_sha256: String, journal_id: String,
    encoder_identity: crate::SemanticEncoderIdentityV1, base_sha256: String,
    feature_semantics: String, candidates: [Candidate; 2], source_journal: Prefix,
    inference_cost: SemanticInferenceCostV1, measured_service_elapsed_nanos: u128,
}

pub struct FrozenSoftwareActivationV1 {
    candidate_id: String, values: Vec<f32>, tensor_digest: Digest32,
    evidence_digest: Digest32, feature_operation_id: String,
}
impl FrozenSoftwareActivationV1 {
    pub fn candidate_id(&self) -> &str { &self.candidate_id }
    pub fn values(&self) -> &[f32] { &self.values }
    pub fn tensor_digest(&self) -> Digest32 { self.tensor_digest }
    pub fn evidence_digest(&self) -> Digest32 { self.evidence_digest }
    pub fn feature_operation_id(&self) -> &str { &self.feature_operation_id }
}

pub struct FrozenSoftwareFeaturesV1 {
    request: SoftwareInferenceRequestV1,
    basis: FrozenSoftwareFeatureBasisV1,
    activations: [FrozenSoftwareActivationV1; 2],
    cost: SemanticInferenceCostV1,
    source: Vec<u8>,
    implementation_manifest: Vec<u8>,
    process_elapsed_nanos: u128,
    measured_service_elapsed_nanos: u128,
}

pub(crate) struct FrozenFeatureProcessSourceV1<'a> {
    pub response: &'a [u8], pub operations: &'a [u8], pub plan: &'a [u8],
    pub implementation_manifest: &'a [u8], pub assets_digest: Digest32,
    pub process_elapsed_nanos: u128,
}

impl FrozenSoftwareFeaturesV1 {
    pub fn request(&self) -> &SoftwareInferenceRequestV1 { &self.request }
    pub fn basis(&self) -> &FrozenSoftwareFeatureBasisV1 { &self.basis }
    pub fn activations(&self) -> &[FrozenSoftwareActivationV1; 2] { &self.activations }
    pub fn cost(&self) -> &SemanticInferenceCostV1 { &self.cost }
    pub fn source_bytes(&self) -> &[u8] { &self.source }
    pub fn source_digest(&self) -> Digest32 { Digest32::of_bytes(&self.source) }
    pub(crate) fn implementation_manifest(&self) -> &[u8] { &self.implementation_manifest }
    pub fn process_elapsed_nanos(&self) -> u128 { self.process_elapsed_nanos }
    pub fn measured_service_elapsed_nanos(&self) -> u128 { self.measured_service_elapsed_nanos }

    pub(crate) fn from_completed_process(request: SoftwareInferenceRequestV1, basis: FrozenSoftwareFeatureBasisV1,
        original: FrozenFeatureProcessSourceV1<'_>) -> Result<Self> {
        if original.response.len() > 256 * 1024 || original.operations.len() > 512 * 1024
            || original.plan.len() > 64 * 1024 || original.implementation_manifest.len() > 64 * 1024
            || original.process_elapsed_nanos == 0 || original.operations.last() != Some(&b'\n') {
            return Err("bounded complete feature-only source required".into());
        }
        let request_bytes = request.canonical_bytes()?;
        let response: Response = serde_json::from_slice(original.response)?;
        let plan = original.plan.strip_suffix(b"\n").ok_or("complete original feature plan line required")?;
        let plan_value: Value = serde_json::from_slice(plan)?;
        let manifest: BTreeMap<String, String> = serde_json::from_slice(original.implementation_manifest)?;
        if !(7..=64).contains(&manifest.len()) {
            return Err("bounded complete feature implementation manifest required".into());
        }
        for name in ["software_feature_service.py", "software_backend.py", "torch_backend.py", "model_backend.py", "model_protocol.py", "software_tasks.py", "__init__.py"] {
            let pin = manifest.get(&format!("experiments/verification_cell_verify1/{name}")).ok_or("feature implementation dependency absent")?;
            require_digest(pin)?;
            if plan_value["source_sha256"][name].as_str() != Some(pin.as_str()) {
                return Err("feature source plan differs from actual pinned implementation".into());
            }
        }
        if response.schema != "hepta.frozen-software-feature-response.v1" || response.status != "COMPLETED"
            || response.request_id != request.request_id || require_digest(&response.request_sha256)? != Digest32::of_bytes(&request_bytes)
            || require_digest(&response.basis_sha256)? != basis.digest() || require_digest(&response.base_sha256)? != basis.base_digest()?
            || response.encoder_identity != *basis.encoder() || response.feature_semantics != FEATURE_SEMANTICS
            || require_digest(&response.journal_id)? != Digest32::of_bytes(plan)
            || plan_value["schema"] != "hepta.frozen-software-feature-plan.v1" || plan_value["basis_sha256"] != response.basis_sha256
            || plan_value["assets_sha256"].as_str() != Some(original.assets_digest.to_string().as_str())
            || plan_value["limits"] != serde_json::json!({"assessments":2,"forward_passes":2,"input_tokens":1024,"prompt_tokens":512,"elapsed_seconds":600})
            || response.source_journal.name != "operations.jsonl" || response.source_journal.prefix_bytes != original.operations.len() as u64
            || require_digest(&response.source_journal.prefix_sha256)? != Digest32::of_bytes(original.operations)
            || response.measured_service_elapsed_nanos == 0 || response.measured_service_elapsed_nanos > original.process_elapsed_nanos {
            return Err("actual feature response differs from original request, full encoder, basis, source, or elapsed cost".into());
        }
        let operations = check_operations(original.operations, &request.request_id, &response.inference_cost)?;
        let mut used = BTreeSet::new();
        let mut activations = Vec::new();
        for (candidate, public) in response.candidates.into_iter().zip(&request.candidates) {
            let evidence = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&public.view)?)?);
            if candidate.candidate_id != public.candidate_id || require_digest(&candidate.evidence_sha256)? != evidence
                || !identifier(&candidate.feature_operation_id) || !used.insert(candidate.feature_operation_id.clone()) {
                return Err("original candidate/feature identity differs".into());
            }
            let raw: Vec<Box<RawValue>> = serde_json::from_str(candidate.features.get())?;
            if raw.len() != WIDTH { return Err("full original 1024 signed features required".into()); }
            let mut values = Vec::with_capacity(WIDTH);
            let mut tensor = Vec::with_capacity(WIDTH * 4);
            for number in raw {
                let original: f64 = number.get().parse()?;
                let value = original as f32;
                if !original.is_finite() || f64::from(value) != original {
                    return Err("original features are not exact finite FP32; no projection or clipping".into());
                }
                values.push(value); tensor.extend_from_slice(&value.to_le_bytes());
            }
            let tensor_digest = Digest32::of_bytes(&tensor);
            if tensor_digest != require_digest(&candidate.features_f32le_sha256)? { return Err("original full tensor bytes differ".into()); }
            let operation = operations.get(&candidate.feature_operation_id).ok_or("original feature operation absent")?;
            let view: SoftwarePublicViewV1 = serde_json::from_value(operation["view"].clone())?;
            let prompt = operation["prompt"].as_str().ok_or("actual prompt absent")?;
            if view != public.view || operation["kind"] != "model_features" || operation["context"]["candidate_id"] != public.candidate_id
                || operation["context"]["stage"] != "predecision" || operation["model"] != "qwen" || operation["role"] != "neutral"
                || operation["inference_kind"] != "frozen_final_hidden" || !operation["adapter_sha256"].is_null()
                || operation["base_sha256"] != response.base_sha256 || operation["evidence_sha256"] != candidate.evidence_sha256
                || operation["feature_dimension"].as_u64() != Some(WIDTH as u64)
                || operation["feature_sha256"].as_str() != Some(Digest32::of_bytes(candidate.features.get().as_bytes()).to_string().as_str())
                || prompt.len() > 64 * 1024
                || operation["prompt_sha256"].as_str() != Some(Digest32::of_bytes(&public_canonical_bytes(&Value::String(prompt.into()))?).to_string().as_str()) {
                return Err("original complete feature operation or exact public input differs".into());
            }
            activations.push(FrozenSoftwareActivationV1 { candidate_id: candidate.candidate_id, values, tensor_digest,
                evidence_digest: evidence, feature_operation_id: candidate.feature_operation_id });
        }
        let mut source = b"hepta.agentd.complete-frozen-software-feature-source.v1".to_vec();
        for bytes in [basis.original_bytes(), &request_bytes, original.response, original.operations, original.plan,
            original.implementation_manifest, &original.process_elapsed_nanos.to_le_bytes()] {
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes()); source.extend_from_slice(bytes);
        }
        if source.len() > 1024 * 1024 { return Err("complete source exceeds owner single-source bound".into()); }
        Ok(Self { request, basis, activations: activations.try_into().map_err(|_| "two complete original activations required")?,
            cost: response.inference_cost, source, implementation_manifest: original.implementation_manifest.to_vec(), process_elapsed_nanos: original.process_elapsed_nanos,
            measured_service_elapsed_nanos: response.measured_service_elapsed_nanos })
    }
}

fn check_operations(bytes: &[u8], request: &str, reported: &SemanticInferenceCostV1) -> Result<BTreeMap<String, Value>> {
    let mut operations = BTreeMap::new();
    let mut previous = SemanticInferenceCostV1 { assessments: 0, forward_passes: 0, input_tokens: 0 };
    let mut assets = 0;
    let mut loaded = BTreeSet::new();
    let mut features = 0;
    for line in bytes.split(|b| *b == b'\n').filter(|line| !line.is_empty()) {
        if operations.len() >= 5 { return Err("single actual bounded feature transaction required".into()); }
        let value: Value = serde_json::from_slice(line)?;
        let id = value["operation_id"].as_str().ok_or("operation identity missing")?.to_owned();
        let next: SemanticInferenceCostV1 = serde_json::from_value(value["counters"].clone())?;
        if !identifier(&id) || value["status"] != "completed" || value["wall_ns"].as_u64().is_none() || value["cpu_ns"].as_u64().is_none() {
            return Err("original feature operation failed or lost cost".into());
        }
        match value["kind"].as_str() {
            Some("asset_verification") => {
                if features != 0 || !loaded.is_empty() || assets != 0 || next != previous { return Err("original asset verification order/cost differs".into()); }
                assets += 1;
            }
            Some("model_load") => {
                if assets != 1 || features != 0 || next != previous || value["dtype"] != "float32"
                    || !loaded.insert(value["context"]["model"].as_str().ok_or("loaded base absent")?.to_owned()) {
                    return Err("original model load or its cost differs".into());
                }
            }
            Some("model_features") => {
                let tokens = value["prompt_token_ids"].as_array().ok_or("actual prompt token IDs absent")?;
                if assets != 1 || loaded != BTreeSet::from(["qwen".into(), "smol".into()]) || value["context"]["request_id"] != request
                    || !(1..=512).contains(&tokens.len()) || tokens.iter().any(|v| v.as_u64().is_none())
                    || value["prompt_tokens"].as_u64() != Some(tokens.len() as u64)
                    || next != (SemanticInferenceCostV1 { assessments: previous.assessments + 1,
                        forward_passes: previous.forward_passes + 1, input_tokens: previous.input_tokens + tokens.len() as u64 }) {
                    return Err("actual feature forward/token increments differ".into());
                }
                features += 1;
            }
            _ => return Err("feature-only source contains a readout or another operation".into()),
        }
        previous = next;
        if operations.insert(id, value).is_some() { return Err("duplicate original operation identity".into()); }
    }
    if features != 2 || previous != *reported || reported.assessments != 2 || reported.forward_passes != 2 {
        return Err("complete original two-forward cost differs".into());
    }
    Ok(operations)
}

#[cfg(test)]
#[path = "frozen_software_feature_source_tests.rs"]
mod tests;

