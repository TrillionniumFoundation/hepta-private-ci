//! Descriptive completion requires the original captured synchronous process,
//! exact admitted request and full readback; it grants no Dataset or adoption.
use crate::SemanticPredictionResultV1 as Result;
use crate::learning_process_profile::LearningProcessProfileV1;
use crate::policy_tool_state_codec as codec;
use crate::policy_tool_state_process::{CapturedPolicyToolStateUpdateV1, PolicyToolStateProcessConfigV1};
use crate::policy_tool_state_request::{PolicyToolStateRequestV1, public_sources};
use crate::source_memory_raw::RawObject;
use codex_hepta_types::Digest32;
use serde_json::{Value, json};

pub(crate) struct CompletedPolicyToolStateUpdateV1 { artifact: Vec<u8>, request_digest: Digest32 }
impl CompletedPolicyToolStateUpdateV1 {
    pub(crate) fn artifact(&self) -> &[u8] { &self.artifact }
    pub(crate) fn artifact_digest(&self) -> Digest32 { Digest32::of_bytes(&self.artifact) }
    pub(crate) fn request_digest(&self) -> Digest32 { self.request_digest }
}
impl CapturedPolicyToolStateUpdateV1 {
    pub(crate) fn completed(&self, config: &PolicyToolStateProcessConfigV1, request: &PolicyToolStateRequestV1) -> Result<CompletedPolicyToolStateUpdateV1> {
        let original = self.original();
        let terminal = original.check_transport_profile(config.common(), LearningProcessProfileV1::ToolState)?;
        if original.request != request.bytes() || terminal.exit_code != Some(0) || terminal.signal.is_some()
            || terminal.refusal.is_some() || terminal.input_bytes_sent != original.request.len() as u64 + 65 {
            return Err("exact admitted request and complete successful original process required".into());
        }
        LearningProcessProfileV1::ToolState.validate_request(config.common(), request.bytes())?;
        let result = result_data(request.bytes(), &original.stdout)?;
        let response: RawObject = serde_json::from_slice(&original.stdout)?;
        let wall: f64 = serde_json::from_str(response.raw("wall_seconds")?)?;
        if wall > terminal.process_elapsed_nanos as f64 / 1e9 + 1e-6 {
            return Err("child partial timer exceeds its original transport interval".into());
        }
        Ok(result)
    }
}

/// Historical content validation only: no source right, native capture, lease
/// or Dataset is reconstructed from caller-supplied request/response bytes.
pub(crate) fn result_data(request_bytes: &[u8], response_bytes: &[u8]) -> Result<CompletedPolicyToolStateUpdateV1> {
    if !(1..=codec::MAX_BYTES).contains(&request_bytes.len()) || !(1..=codec::MAX_BYTES).contains(&response_bytes.len()) {
        return Err("bounded complete request/response originals required".into());
    }
    let input: Value = serde_json::from_slice(request_bytes)?;
    let request: RawObject = serde_json::from_slice(request_bytes)?;
    request.fields("schema operation_id mode expected_identity prior_artifact prior_artifact_sha256 sources stage_windows")?;
    if input["schema"] != "hepta.public-stage-window-child-request.v1" || codec::canonical_line(&input)? != request_bytes {
        return Err("registered canonical original request required".into());
    }
    let mode = request.text("mode")?;
    let prior_schema = match mode.as_str() { "migrate" => codec::LEGACY, "continue" | "restore" => codec::STATE, _ => return Err("registered state mode required".into()) };
    let prior_bytes = codec::canonical_line(&input["prior_artifact"])?;
    let prior = codec::artifact(&prior_bytes, &input["expected_identity"], prior_schema)?;
    if request.digest("prior_artifact_sha256")? != Digest32::of_bytes(&prior_bytes) { return Err("full original prior digest changed".into()); }
    let response: RawObject = serde_json::from_slice(response_bytes)?;
    response.fields("schema status mode operation_id request_sha256 request_bytes prior_artifact_sha256 artifact artifact_sha256 artifact_bytes actual_source_read_manifest actual_window_read_manifest prior_source_copies prior_window_records checkpoint_recomputations arithmetic_function_evaluations enumeration_nodes source_set_changed window_set_changed process_cpu_seconds wall_seconds cost_scope source_authorization native_authority qualified_risk adoption_status independent_science_n additional_tool_calls neural_forwards")?;
    if response.text("schema")? != "hepta.public-stage-window-child-response.v1" || response.text("status")? != "COMPLETED"
        || response.text("mode")? != mode || response.text("operation_id")? != request.text("operation_id")?
        || response.digest("request_sha256")? != Digest32::of_bytes(request_bytes) || response.count("request_bytes")? != request_bytes.len() as u64
        || response.digest("prior_artifact_sha256")? != Digest32::of_bytes(&prior_bytes) {
        return Err("result differs from exact request and full prior".into());
    }
    let mut artifact_bytes = response.raw("artifact")?.as_bytes().to_vec(); artifact_bytes.push(b'\n');
    let artifact = codec::artifact(&artifact_bytes, &input["expected_identity"], codec::STATE)?;
    if response.digest("artifact_sha256")? != Digest32::of_bytes(&artifact_bytes) || response.count("artifact_bytes")? != artifact_bytes.len() as u64 {
        return Err("complete output artifact bytes changed".into());
    }
    let current = &artifact["checkpoint"];
    let old = &prior["checkpoint"];
    let bodies = public_sources(&input["sources"])?;
    if codec::source_map(&current["sources"])? != bodies { return Err("checkpoint omitted or added a current public source".into()); }
    let wanted_windows = codec::windows(&input["stage_windows"], &bodies)?;
    let ordered = wanted_windows.iter().map(|pins| json!({"schema":"hepta.public-stage-read-window.v1","public_body_sha256":pins})).collect::<Vec<_>>();
    if current["stage_windows"] != json!(ordered) { return Err("checkpoint changed the complete ordered window set".into()); }
    let prior_bodies = codec::source_map(&old["sources"])?;
    let empty = json!([]);
    let prior_windows = if prior_schema == codec::LEGACY { &empty } else { &old["stage_windows"] };
    if prior_bodies.iter().any(|(key, value)| bodies.get(key) != Some(value))
        || !codec::windows(prior_windows, &prior_bodies)?.is_subset(&wanted_windows)
        || mode == "restore" && current != old { return Err("completion changed required retained prior state".into()); }
    let read: Vec<RawObject> = serde_json::from_str(response.raw("actual_source_read_manifest")?)?;
    let entries = codec::array(&input["sources"], 256)?;
    if read.len() != entries.len() { return Err("complete original source-read denominator required".into()); }
    for (entry, actual) in entries.iter().zip(&read) {
        actual.fields("source_id body_sha256 bytes")?;
        let raw = codec::text(&entry["body_utf8"])?.as_bytes();
        let digest = codec::text(&entry["body_sha256"])?;
        if actual.digest("body_sha256")? != Digest32::of_bytes(raw) || actual.count("bytes")? != raw.len() as u64
            || actual.text("source_id")? != codec::text(&bodies[digest]["source_id"])? {
            return Err("source-read manifest changed actual source bytes or order".into());
        }
    }
    let reads: Vec<RawObject> = serde_json::from_str(response.raw("actual_window_read_manifest")?)?;
    let windows = codec::array(&input["stage_windows"], 128)?;
    if reads.len() != windows.len() { return Err("complete original window-read denominator required".into()); }
    for (expected, actual) in windows.iter().zip(&reads) {
        actual.fields("descriptor descriptor_sha256")?;
        if serde_json::from_str::<Value>(actual.raw("descriptor")?)? != *expected
            || actual.digest("descriptor_sha256")? != Digest32::of_bytes(&codec::canonical(expected)?) {
            return Err("window-read manifest changed actual descriptor or order".into());
        }
    }
    if response.count("prior_source_copies")? != codec::array(&old["sources"], 256)?.len() as u64
        || response.count("prior_window_records")? != codec::array(prior_windows, 128)?.len() as u64
        || response.count("checkpoint_recomputations")? != if mode == "restore" { 1 } else { 2 } {
        return Err("prior reading or recomputation count changed".into());
    }
    for key in ["arithmetic_function_evaluations", "enumeration_nodes"] {
        let expected = codec::count(&old["derived"][key])?.checked_add(if mode == "restore" { 0 } else { codec::count(&current["derived"][key])? }).ok_or("derivation count overflow")?;
        if response.count(key)? != expected { return Err("complete derivation cost count changed".into()); }
    }
    response.require_literal("source_set_changed", if current["sources"] != old["sources"] { "true" } else { "false" })?;
    response.require_literal("window_set_changed", if current["stage_windows"] != *prior_windows { "true" } else { "false" })?;
    response.require_literal("native_authority", "false")?;
    for key in ["independent_science_n", "additional_tool_calls", "neural_forwards"] { response.require_literal(key, "0")?; }
    response.require_literal("qualified_risk", "null")?;
    if response.text("adoption_status")? != "NO_ADOPTION"
        || response.text("cost_scope")? != "complete stdin validation, declared identity reads, all prior/current derivations and artifact encoding; imports/stdin read/response encoding excluded"
        || response.text("source_authorization")? != "external owner must authorize sources and bind historical windows; child grants no custody or current rights" {
        return Err("result changed its actual partial-cost or authority scope".into());
    }
    for key in ["process_cpu_seconds", "wall_seconds"] {
        let value: f64 = serde_json::from_str(response.raw(key)?)?;
        if !value.is_finite() || value < 0.0 { return Err("finite nonnegative original partial timer required".into()); }
    }
    Ok(CompletedPolicyToolStateUpdateV1 { artifact:artifact_bytes, request_digest:Digest32::of_bytes(request_bytes) })
}

#[cfg(test)]
#[path = "policy_tool_state_completed_tests.rs"]
mod tests;
