//! Bounded, opt-in validation of the original one-audio request artifact.
//! This consumes a current ModelDriver observation; it does not dispatch Python,
//! authenticate an untrusted producer, or create a transition/cost model.
use std::path::PathBuf;
use codex_hepta_ndu::{GenerationActionV1, GenerationExecutionConfigV1, GenerationExecutionDecisionV1};
use codex_hepta_types::Digest32;
use serde::{Deserialize, Serialize};
use crate::model_worker::{ExecutionStatus, GenerationOutputValidatorV1,
    GenerationWorkerEvidenceV1, GenerationWorkerInterpretationV1,
    InferenceExecutionObservation, ModelManifest, WorkerRequest};

#[path = "audio_text_artifact.rs"]
mod artifact;
#[cfg(target_os = "linux")]
#[path = "audio_owner_driver.rs"]
mod owner_driver;
#[cfg(target_os = "linux")]
pub use owner_driver::{AudioMemoryAdmissionV1, AudioOwnerControlV1, AudioOwnerDriverV1};

pub const AUDIO_TEXT_PAYLOAD_SHA256_V1: &str = "73b5e5762c8b2c1553e99c142ffbd6aa57c6c8ab5fdd8c511242e9c31b0b0569";
pub const AUDIO_TEXT_MEDIA_TYPE_V1: &str = "text/plain; charset=utf-8";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Binding {
    schema: String, action: String, requested_media_type: String,
    session_id: u64, decision_version: u64, predecessor_version: u64, state: usize,
    remaining_refinements: u16, remaining_units: u32, observation_digest: String,
    value_bits: u64, modeled_cost_units: u32, task_digest: String, validator_digest: String,
    worker_generation: u64, request_id: String, reservation_id: String,
    model_digest: String, model_manifest_digest: String, payload_digest: String,
    maximum_tokens: u32, deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AudioTextCompletionReceiptV1 {
    pub request_id: String,
    pub report_sha256: Digest32,
    pub report_bytes: usize,
    pub text_sha256: Digest32,
    pub text_bytes: usize,
    pub media_type: &'static str,
    pub consumed_token_slots: u32,
    pub actual_backbone_calls: usize,
    pub completed_linear_macs: u64,
    pub completed_conv1d_macs: u64,
    pub request_wall_ns: u64,
    pub request_cpu_ns: u64,
    pub owner_binding_wall_ns: u64, pub owner_binding_cpu_ns: u64,
    pub payload_projection_wall_ns: u64, pub payload_projection_cpu_ns: u64,
    pub driver_observed_memory_bytes: u64,
    /// Attention, normalization, preprocessing, quantization and other work
    /// are outside the Linear/Conv tally, so no complete MAC value is emitted.
    pub full_physical_mac: Option<u64>,
    pub semantic_accuracy_evaluated: bool,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct AudioTextValidationIoV1 {
    pub read_calls_attempted: u32,
    pub read_bytes_returned: u64,
    pub wall_ns: u128,
    pub complete: bool,
    pub error: Option<String>,
}

/// The existing worker callback supplies the observation checked below.
/// The constructor accepts a request contract, never completion/usage.
/// The trusted host must use the frozen producer and bind its returned whole
/// AUDIO_REQUEST.json digest as the driver's actual output identity.
pub struct AudioTextCompletionValidatorV1 {
    config: GenerationExecutionConfigV1,
    decision: GenerationExecutionDecisionV1,
    binding: Binding,
    report_path: PathBuf,
    attempted: bool,
    receipt: Option<AudioTextCompletionReceiptV1>,
    io: AudioTextValidationIoV1,
}

impl AudioTextCompletionValidatorV1 {
    pub fn for_emit(
        config: GenerationExecutionConfigV1,
        decision: GenerationExecutionDecisionV1,
        worker_generation: u64,
        manifest: &ModelManifest,
        request: &WorkerRequest,
        report_path: PathBuf,
    ) -> Result<Self, String> {
        need(decision.action == GenerationActionV1::Emit && decision.value.is_finite()
            && decision.before.session_id == config.session_id && config.session_id != 0
            && !config.task_digest.is_zero() && !config.validator_digest.is_zero()
            && !decision.before.observation_digest.is_zero()
            && decision.before.version.checked_add(1) == Some(decision.version)
            && decision.cost_units <= decision.before.remaining_units
            && worker_generation != 0 && !request.cancelled
            && request.maximum_tokens == 32 && request.reservation_maximum_tokens >= 32
            && request.deadline_ms != 0 && manifest.maximum_tokens >= 32
            && request.model_digest == manifest.model_digest
            && request.reservation_model_digest == manifest.model_digest
            && request.payload_digest == AUDIO_TEXT_PAYLOAD_SHA256_V1
            && request.lease_payload_digest == request.payload_digest,
            "fixed audio Emit request")?;
        for value in [&request.request_id, &request.reservation_id, &manifest.model_id] {
            need(!value.is_empty() && value.len() <= 128 && value.bytes().all(|b|
                b.is_ascii_alphanumeric() || b"-_.".contains(&b)), "request identity")?;
        }
        for value in [&manifest.model_digest, &manifest.weights_digest,
            &manifest.tokenizer_digest, &manifest.preprocessor_digest,
            &manifest.quantization_digest, &manifest.runtime_digest, &manifest.device_digest] {
            let digest: Digest32 = value.parse().map_err(|_| "manifest digest")?;
            need(!digest.is_zero(), "nonzero manifest digest")?;
        }
        need(report_path.is_absolute() && report_path.as_os_str().len() <= 4096 && report_path.file_name().is_some_and(|x|
            x == "AUDIO_REQUEST.json"), "fixed report filename")?;
        let manifest_fields = std::collections::BTreeMap::from([
            ("model_id", serde_json::json!(manifest.model_id)),
            ("model_digest", serde_json::json!(manifest.model_digest)),
            ("weights_digest", serde_json::json!(manifest.weights_digest)),
            ("tokenizer_digest", serde_json::json!(manifest.tokenizer_digest)),
            ("preprocessor_digest", serde_json::json!(manifest.preprocessor_digest)),
            ("quantization_digest", serde_json::json!(manifest.quantization_digest)),
            ("runtime_digest", serde_json::json!(manifest.runtime_digest)),
            ("device_digest", serde_json::json!(manifest.device_digest)),
            ("maximum_tokens", serde_json::json!(manifest.maximum_tokens)),
        ]);
        let manifest_raw = serde_json::to_vec(&manifest_fields).map_err(|e| e.to_string())?;
        let binding = Binding {
            schema: "hepta.omni.audio-text.owner-binding.v1".into(), action: "emit".into(),
            requested_media_type: AUDIO_TEXT_MEDIA_TYPE_V1.into(), session_id: config.session_id,
            decision_version: decision.version, predecessor_version: decision.before.version,
            state: decision.before.state, remaining_refinements: decision.before.remaining_refinements,
            remaining_units: decision.before.remaining_units,
            observation_digest: decision.before.observation_digest.to_string(),
            value_bits: decision.value.to_bits(), modeled_cost_units: decision.cost_units,
            task_digest: config.task_digest.to_string(), validator_digest: config.validator_digest.to_string(),
            worker_generation, request_id: request.request_id.clone(),
            reservation_id: request.reservation_id.clone(), model_digest: manifest.model_digest.clone(),
            model_manifest_digest: Digest32::of_bytes(&manifest_raw).to_string(),
            payload_digest: request.payload_digest.clone(), maximum_tokens: 32,
            deadline_ms: request.deadline_ms,
        };
        Ok(Self { config, decision, binding, report_path, attempted: false, receipt: None, io: AudioTextValidationIoV1::default() })
    }

    /// Pass this exact object to the opt-in producer before dispatch. It carries
    /// identities and declared modeled units only, not observed result fields.
    pub fn binding_json(&self) -> Result<String, String> {
        let raw = serde_json::to_string(&self.binding).map_err(|e| e.to_string())?;
        need(raw.len() <= 4096, "binding size")?;
        Ok(raw)
    }

    pub fn validation_io(&self) -> &AudioTextValidationIoV1 { &self.io }

    pub fn receipt(&self) -> Option<&AudioTextCompletionReceiptV1> {
        self.receipt.as_ref()
    }
}

impl GenerationOutputValidatorV1 for AudioTextCompletionValidatorV1 {
    fn validate(&mut self, decision: &GenerationExecutionDecisionV1,
        observation: &InferenceExecutionObservation) -> Result<GenerationWorkerEvidenceV1, String> {
        need(!self.attempted, "one artifact validation attempt")?;
        self.attempted = true;
        let started = std::time::Instant::now();
        let result = (|| {
            need(*decision == self.decision && observation.status == ExecutionStatus::Succeeded
                && observation.terminal_observed && observation.request_id == self.binding.request_id
                && observation.reservation_id == self.binding.reservation_id
                && observation.worker_generation == self.binding.worker_generation
                && observation.model_digest == self.binding.model_digest
                && observation.payload_digest == self.binding.payload_digest
                && observation.consumed_tokens == 32, "current worker observation")?;
            let expected: Digest32 = observation.output_digest.as_deref().ok_or("missing output")?
                .parse().map_err(|_| "output digest")?;
            let raw = artifact::read_report(&self.report_path, &mut self.io)?;
            need(Digest32::of_bytes(&raw) == expected, "whole actual report digest")?;
            let checked = artifact::check(&raw, &self.binding)?;
            need(started.elapsed().as_secs_f64() <= 5.0, "artifact validation deadline")?;
            self.receipt = Some(AudioTextCompletionReceiptV1 {
                request_id: observation.request_id.clone(), report_sha256: expected, report_bytes: raw.len(),
                text_sha256: checked.text_sha256, text_bytes: checked.text_bytes,
                media_type: AUDIO_TEXT_MEDIA_TYPE_V1, consumed_token_slots: observation.consumed_tokens,
                actual_backbone_calls: checked.body_calls, completed_linear_macs: checked.linear_macs,
                completed_conv1d_macs: checked.conv_macs, request_wall_ns: checked.wall_ns,
                request_cpu_ns: checked.cpu_ns, owner_binding_wall_ns: checked.binding_wall_ns,
                owner_binding_cpu_ns: checked.binding_cpu_ns, payload_projection_wall_ns: checked.payload_wall_ns,
                payload_projection_cpu_ns: checked.payload_cpu_ns, driver_observed_memory_bytes: observation.observed_memory_bytes,
                full_physical_mac: None, semantic_accuracy_evaluated: false,
            });
            Ok(GenerationWorkerEvidenceV1 { task_digest: self.config.task_digest,
                validator_digest: self.config.validator_digest, output_digest: expected,
                interpretation: GenerationWorkerInterpretationV1::Completed })
        })();
        self.io.wall_ns = started.elapsed().as_nanos();
        self.io.complete = result.is_ok();
        self.io.error = result.as_ref().err().cloned();
        result
    }
}

fn need(ok: bool, message: &str) -> Result<(), String> {
    if ok { Ok(()) } else { Err(message.into()) }
}

#[cfg(test)]
#[path = "audio_text_completion_tests.rs"]
mod tests;
