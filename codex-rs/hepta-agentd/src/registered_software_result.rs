//! Lossless descriptive recovery of an actually completed registered program.
//! Neither these original receipts nor their hashes confer current authority.

use crate::RegisteredSoftwareActionRequestV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_wire::public_canonical_bytes;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::path::Path;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct TerminalReceipt {
    pub(crate) schema: String,
    pub(crate) request_digest: String,
    pub(crate) stdout_digest: String,
    pub(crate) stderr_digest: String,
    pub(crate) witness_digest: String,
    pub(crate) grant_digest: String,
    pub(crate) exit_code: Option<i32>,
    pub(crate) elapsed_nanos: u128,
    pub(crate) completed_unix_ms: u64,
    pub(crate) interrupted: bool,
}

/// Actual selected-program observation, not a permission or a training label.
/// UNKNOWN infrastructure outcomes never become binary success/failure facts.
pub struct RegisteredSoftwareActionObservationV1 {
    request: RegisteredSoftwareActionRequestV1,
    source: Vec<u8>,
    source_digest: Digest32,
    goal_error: Option<bool>,
    operation_id: Option<Digest32>,
    elapsed_nanos: u128,
    completed_unix_ms: u64,
}

impl RegisteredSoftwareActionObservationV1 {
    pub fn request(&self) -> &RegisteredSoftwareActionRequestV1 {
        &self.request
    }
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn goal_error(&self) -> Option<bool> {
        self.goal_error
    }
    pub fn operation_id(&self) -> Option<Digest32> {
        self.operation_id
    }
    pub fn elapsed_nanos(&self) -> u128 {
        self.elapsed_nanos
    }
    pub fn completed_unix_ms(&self) -> u64 {
        self.completed_unix_ms
    }
}

pub(crate) fn observe_terminal(
    path: &Path,
    request: &RegisteredSoftwareActionRequestV1,
    qualification: Digest32,
    workload: Digest32,
) -> SemanticPredictionResultV1<RegisteredSoftwareActionObservationV1> {
    let request_bytes = public_canonical_bytes(&serde_json::to_value(request)?)?;
    let stored = read_bounded(&path.join("request.json"), 65536)?;
    if stored.strip_suffix(b"\n") != Some(request_bytes.as_slice()) {
        return Err("stored actor request changed".into());
    }
    read_pinned(
        &path.join("qualification.bin"),
        qualification,
        24 * 1024 * 1024,
    )?;
    read_pinned(&path.join("workload.json"), workload, 1024 * 1024)?;
    let terminal = read_bounded(&path.join("terminal.json"), 65536)?;
    let receipt: TerminalReceipt = serde_json::from_slice(&terminal)?;
    let stdout = read_pinned(
        &path.join("stdout.json"),
        receipt.stdout_digest.parse()?,
        512 * 1024,
    )?;
    let stderr = read_pinned(
        &path.join("stderr.log"),
        receipt.stderr_digest.parse()?,
        128 * 1024,
    )?;
    let witness = read_pinned(
        &path.join("final-use-witness.json"),
        receipt.witness_digest.parse()?,
        65536,
    )?;
    let grant = read_pinned(
        &path.join("signed-grant.json"),
        receipt.grant_digest.parse()?,
        65536,
    )?;
    let signed: SignedFinalUseGrant = serde_json::from_slice(&grant)?;
    let binding: codex_hepta_contracts::FinalUseBinding =
        serde_json::from_slice(&read_bounded(&path.join("binding.json"), 65536)?)?;
    if signed.grant.binding != binding
        || binding.request_sha256 != Digest32::of_bytes(&request_bytes).into_array()
        || binding.payload_sha256
            != request
                .public_evidence_sha256
                .parse::<Digest32>()?
                .into_array()
        || binding.destination_id != format!("registered-pure-software:{workload}")
        || binding.scope_sha256
            != Digest32::of_parts(&[
                b"hepta.explicit-registered-fixture-program-execution.v1",
                qualification.as_array(),
                workload.as_array(),
            ])
            .into_array()
    {
        return Err("stored original actor grant or effect scope changed".into());
    }
    if receipt.schema != "hepta.agentd.registered-program-terminal.v1"
        || receipt.request_digest != Digest32::of_bytes(&request_bytes).to_string()
        || receipt.exit_code != Some(0)
        || receipt.interrupted
        || receipt.elapsed_nanos == 0
        || receipt.completed_unix_ms == 0
    {
        return Err("registered program has no completed original transport receipt".into());
    }
    let result_bytes = read_bounded(&path.join("actor-result/result.json"), 256 * 1024)?;
    if stdout != result_bytes {
        return Err("actor stdout differs from its original durable observation".into());
    }
    let result: serde_json::Value = serde_json::from_slice(&result_bytes)?;
    let descriptor = serde_json::to_value(request)?;
    for field in [
        "run_id",
        "action_id",
        "episode_id",
        "candidate_id",
        "public_evidence_sha256",
        "policy_receipt_sha256",
    ] {
        if result[field] != descriptor[field] {
            return Err("actor output changed the selected action binding".into());
        }
    }
    if result["schema"] != "hepta.registered-software-action-result.v1"
        || result["request_sha256"] != Digest32::of_bytes(&request_bytes).to_string()
        || result["workload_sha256"] != workload.to_string()
        || result["child_attempts"] != 1
        || result["wall_ns"].as_u64().is_none_or(|v| v == 0)
    {
        return Err("actual actor receipt or cost invalid".into());
    }
    let (goal_error, operation_id) = match result["status"].as_str() {
        Some("COMPLETED") => {
            let outcome = &result["outcome"];
            let error = outcome["goal_error"]
                .as_bool()
                .ok_or("actual outcome missing")?;
            if result["verdict"] != if error { "FAIL" } else { "PASS" }
                || result["completed_observations"] != 1
                || outcome["schema"] != "hepta.software-outcome.v1"
                || outcome["task_id"] != request.public_evidence_sha256
                || outcome["evidence_sha256"] != request.public_evidence_sha256
                || outcome["checked_cases"]
                    .as_u64()
                    .is_none_or(|v| v == 0 || v > 128)
                || outcome["returncode"].as_i64().is_none()
                || outcome["wall_ns"].as_u64().is_none_or(|v| v == 0)
            {
                return Err("selected program's independent observation mismatch".into());
            }
            for field in ["tests_sha256", "expected_sha256"] {
                super::cell_semantic_wire::require_digest(
                    outcome[field]
                        .as_str()
                        .ok_or("actual test evidence absent")?,
                )?;
            }
            (
                Some(error),
                Some(super::cell_semantic_wire::require_digest(
                    outcome["operation_id"]
                        .as_str()
                        .ok_or("actual outcome operation absent")?,
                )?),
            )
        }
        Some("UNKNOWN")
            if result["verdict"] == "NO_VERDICT"
                && result["completed_observations"] == 0
                && result["outcome"].is_null() =>
        {
            (None, None)
        }
        _ => {
            return Err(
                "actual actor completion must be binary observation or explicit UNKNOWN".into(),
            );
        }
    };
    let mut source = b"hepta.agentd.selected-registered-program-observation.v1".to_vec();
    for bytes in [
        &request_bytes,
        &terminal,
        &stdout,
        &stderr,
        &witness,
        &grant,
    ] {
        source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
        source.extend_from_slice(bytes);
    }
    source.extend_from_slice(qualification.as_array());
    source.extend_from_slice(workload.as_array());
    Ok(RegisteredSoftwareActionObservationV1 {
        request: request.clone(),
        source_digest: Digest32::of_bytes(&source),
        source,
        goal_error,
        operation_id,
        elapsed_nanos: receipt.elapsed_nanos,
        completed_unix_ms: receipt.completed_unix_ms,
    })
}
