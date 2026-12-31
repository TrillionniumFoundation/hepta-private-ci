//! Bounded external-source classification, never a source/learning permission.
//! The host must supply its original opaque, freshly admitted Memory Replay.
use std::fmt;
use std::time::Instant;

use codex_hepta_types::{AuthorityPosture, Digest32};
use serde::Deserialize;
use serde_json::Value;
use crate::{TrajectoryHeadErrorV1, TrajectoryHeadObservationV1, TrajectoryHeadSampleV1,
    TrajectorySourceV1, canonical_shared_encoder_input_digest_v1, native_mcp_single_call_label_v1};

pub fn external_mcp_single_call_schema_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.external-cell.original-single-mcp-call.v1\0")
}

/// Bytes supplied, JSON decode attempts, lifecycle records checked and elapsed
/// adapter time. This excludes original capture, Memory I/O and Encoder work.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct ExternalMcpParseAttemptV1 {
    pub payload_bytes: u64,
    pub decode_attempts: u64,
    pub lifecycle_records_checked: u64,
    pub elapsed_micros: u64,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExternalMcpParseErrorV1 {
    pub failure: TrajectoryHeadErrorV1,
    pub attempt: ExternalMcpParseAttemptV1,
}
impl fmt::Display for ExternalMcpParseErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "external MCP record: {:?}", self.failure) }
}
impl std::error::Error for ExternalMcpParseErrorV1 {}

#[derive(Clone, Debug)]
pub struct ExternalMcpSingleCallLabelV1 {
    source: TrajectorySourceV1,
    label: String,
    source_record_digest: Digest32,
    input_digest: Digest32,
    attempt: ExternalMcpParseAttemptV1,
}
impl ExternalMcpSingleCallLabelV1 {
    pub fn parse(source: &TrajectorySourceV1, payload: &[u8]) -> Result<Self, ExternalMcpParseErrorV1> {
        let began = Instant::now();
        let mut attempt = ExternalMcpParseAttemptV1 { payload_bytes: payload.len() as u64, ..Default::default() };
        let parsed = parse(source, payload, &mut attempt);
        attempt.elapsed_micros = u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX);
        let (label, input_digest) = parsed.map_err(|failure| ExternalMcpParseErrorV1 { failure, attempt: attempt.clone() })?;
        Ok(Self { source: source.clone(), label, input_digest, attempt,
            source_record_digest: Digest32::of_parts(&[b"hepta.external-mcp.exact-memory-row.v1\0", payload]) })
    }
    pub fn label(&self) -> &str { &self.label }
    pub fn source_record_digest(&self) -> Digest32 { self.source_record_digest }
    pub fn input_digest(&self) -> Digest32 { self.input_digest }
    pub fn attempt(&self) -> &ExternalMcpParseAttemptV1 { &self.attempt }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}
impl TrajectoryHeadSampleV1 {
    /// Keeps the original real-feature/generation/action-row checks. The parsed
    /// record does not authenticate its own external capture or Memory grant.
    pub fn from_external_mcp_record(observed: &TrajectoryHeadObservationV1<'_>,
        parsed: &ExternalMcpSingleCallLabelV1) -> Result<Self, TrajectoryHeadErrorV1>
    {
        if *observed.source != parsed.source || observed.projection.input_digest != parsed.input_digest {
            return Err(TrajectoryHeadErrorV1::SourceBindingMismatch);
        }
        Self::from_label(observed, parsed.source_record_digest, &parsed.label)
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: String,
    // Canonical 64-character lowercase hex at this JSON boundary only.
    observation_digest: String,
    namespace: String,
    owner: String,
    request_id: String,
    thread_id: String,
    turn_id: String,
    server_version: String,
    model: String,
    provider: String,
    server: String,
    tool: String,
    request_params_json: String,
    public_lifecycle_json: String,
    original_effect_receipt_json: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Lifecycle { schema: String, started: Item, completed: Item, progress_events: u64 }
#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Item { id: String, server: String, tool: String, status: String, arguments: Value, result: Option<Value> }

fn parse(source: &TrajectorySourceV1, payload: &[u8], work: &mut ExternalMcpParseAttemptV1)
    -> Result<(String, Digest32), TrajectoryHeadErrorV1>
{
    use TrajectoryHeadErrorV1 as E;
    if payload.is_empty() || payload.len() > 64 * 1024 { return Err(E::Capacity); }
    if source.schema_digest != external_mcp_single_call_schema_v1() { return Err(E::InvalidSource); }
    work.decode_attempts += 1;
    let document: Document = serde_json::from_slice(payload).map_err(|_| E::InvalidWire)?;
    let observation_digest = document.observation_digest.parse::<Digest32>().map_err(|_| E::InvalidWire)?;
    let namespace = document.namespace.parse::<Digest32>().map_err(|_| E::InvalidWire)?;
    if document.schema != "hepta.external.public-mcp-replay-document.v1"
        || observation_digest.is_zero() || namespace != source.namespace_digest
        || document.owner != source.teacher_id.as_str() || document.model != source.teacher_model.as_str()
        || document.provider != source.teacher_provider.as_str() || document.thread_id != source.episode_id.as_str()
        || document.request_id != source.occurrence_id.as_str() || document.turn_id.is_empty()
        || Digest32::of_bytes(document.server_version.as_bytes()) != source.host_version_digest
        || document.request_params_json.is_empty() || document.request_params_json.len() > 4096
    { return Err(E::SourceBindingMismatch); }
    work.decode_attempts += 1;
    let request: Value = serde_json::from_str(&document.request_params_json).map_err(|_| E::InvalidWire)?;
    if request.get("threadId").and_then(Value::as_str) != Some(document.thread_id.as_str())
        || request.get("clientUserMessageId").and_then(Value::as_str) != Some(document.request_id.as_str())
        || request.get("input").and_then(Value::as_array).is_none_or(|rows| rows.is_empty()
            || rows.iter().any(|row| row.get("type").and_then(Value::as_str) != Some("text")))
    { return Err(E::SourceBindingMismatch); }
    work.decode_attempts += 1;
    let lifecycle: Lifecycle = serde_json::from_str(&document.public_lifecycle_json).map_err(|_| E::InvalidWire)?;
    if lifecycle.schema != "hepta.external.public-single-mcp-lifecycle.v1" || lifecycle.progress_events > 4096 {
        return Err(E::InvalidWire);
    }
    let first = &lifecycle.started;
    work.lifecycle_records_checked += 1;
    if first.id.is_empty() || first.id.len() > 256 || first.server != document.server || first.tool != document.tool
        || first.status != "inProgress" || first.result.is_some()
    { return Err(E::InvalidWire); }
    let last = &lifecycle.completed;
    work.lifecycle_records_checked += 1;
    if last.id != first.id || last.server != first.server || last.tool != first.tool || last.arguments != first.arguments
        || last.status != "completed" || !last.result.as_ref().is_some_and(Value::is_object)
    { return Err(E::InvalidWire); }
    work.decode_attempts += 1;
    let (sequence, receipt): (i64, Value) = serde_json::from_str(&document.original_effect_receipt_json).map_err(|_| E::InvalidWire)?;
    if sequence <= 0 || receipt.get("host_accepted") != Some(&Value::Bool(true))
        || receipt.pointer("/outcome/outcome").and_then(Value::as_str) != Some("handler_completed")
        || receipt.pointer("/outcome/reported_success") != Some(&Value::Bool(true))
    { return Err(E::SourceBindingMismatch); }
    for phase in ["admission", "authorization"] {
        let decision = receipt.get(phase).ok_or(E::SourceBindingMismatch)?;
        let action = decision.get("action").ok_or(E::SourceBindingMismatch)?;
        if decision.get("phase").and_then(Value::as_str) != Some(phase)
            || action.get("thread_id").and_then(Value::as_str) != Some(document.thread_id.as_str())
            || action.get("turn_id").and_then(Value::as_str) != Some(document.turn_id.as_str())
            || action.get("call_id").and_then(Value::as_str) != Some(first.id.as_str())
        { return Err(E::SourceBindingMismatch); }
    }
    let input = document.request_params_json.bytes().map(|byte| i64::from(byte) << 16).collect::<Vec<_>>();
    Ok((native_mcp_single_call_label_v1(&document.server, &document.tool)?, canonical_shared_encoder_input_digest_v1(&input)))
}

#[cfg(test)]
#[path = "trajectory_external_mcp_tests.rs"]
mod tests;
