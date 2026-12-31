//! One bounded classification label from the Native public MCP projection.
//! This parser validates data, not capture authenticity, source permission,
//! tool utility, training authority or adoption. The host must supply bytes from
//! its original opaque Replay; caller-authored JSON never creates that capability.
use std::fmt;
use std::time::Instant;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::{AuthorityPosture, Digest32};
use serde::Deserialize;
use serde_json::Value;
use crate::{TrajectoryHeadErrorV1, TrajectoryHeadObservationV1,
    TrajectoryHeadSampleV1, TrajectorySourceV1};
use crate::trajectory_head::validated_native_label_v1;

const MAX_BYTES: usize = 64 * 1024;
const MAX_EVENTS: usize = 256;

pub fn native_mcp_single_call_schema_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.native-cell.single-successful-mcp-call.v1\0")
}

/// Exact JSON string pair, bounded by the existing action-map label contract.
pub fn native_mcp_single_call_label_v1(server: &str, tool: &str)
    -> Result<String, TrajectoryHeadErrorV1>
{
    if !valid_id(server) || !valid_id(tool) { return Err(TrajectoryHeadErrorV1::InvalidSource); }
    let label = serde_json::to_string(&(server, tool)).map_err(|_| TrajectoryHeadErrorV1::InvalidWire)?;
    if label.len() > 256 { return Err(TrajectoryHeadErrorV1::Capacity); }
    Ok(label)
}

/// Actual work of this bounded parsing attempt. Bytes are the supplied input
/// length, not bytes consumed by serde on an early syntax error. Events decoded
/// are recorded only after successful JSON decoding; checked events include the
/// event that failed validation. This excludes capture, Memory I/O and Encoder.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeMcpProjectionAttemptV1 {
    payload_bytes: u64,
    decode_attempts: u64,
    events_decoded: u64,
    events_checked: u64,
    elapsed_micros: u64,
}
impl NativeMcpProjectionAttemptV1 {
    pub fn payload_bytes(&self) -> u64 { self.payload_bytes }
    pub fn decode_attempts(&self) -> u64 { self.decode_attempts }
    pub fn events_decoded(&self) -> u64 { self.events_decoded }
    pub fn events_checked(&self) -> u64 { self.events_checked }
    pub fn elapsed_micros(&self) -> u64 { self.elapsed_micros }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeMcpProjectionFailureV1 {
    Capacity,
    Schema,
    InvalidWire,
    CallCount,
    Lifecycle,
    UnsuccessfulCall,
    Native(TrajectoryHeadErrorV1),
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeMcpProjectionErrorV1 {
    failure: NativeMcpProjectionFailureV1,
    attempt: NativeMcpProjectionAttemptV1,
}
impl NativeMcpProjectionErrorV1 {
    pub fn failure(&self) -> NativeMcpProjectionFailureV1 { self.failure }
    pub fn attempt(&self) -> &NativeMcpProjectionAttemptV1 { &self.attempt }
}
impl fmt::Display for NativeMcpProjectionErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Native MCP classification: {:?}", self.failure)
    }
}
impl std::error::Error for NativeMcpProjectionErrorV1 {}

/// Parsed immutable source data. It cannot be deserialized or promoted to an
/// observed turn, and carries no authority. No raw result text is retained.
#[derive(Clone, Debug)]
pub struct NativeMcpSingleCallLabelV1 {
    source: TrajectorySourceV1,
    label: String,
    source_record_digest: Digest32,
    attempt: NativeMcpProjectionAttemptV1,
}
impl NativeMcpSingleCallLabelV1 {
    pub fn parse(source: &TrajectorySourceV1, record: &NativeRunRecord, payload: &[u8])
        -> Result<Self, NativeMcpProjectionErrorV1>
    {
        let began = Instant::now();
        let mut attempt = NativeMcpProjectionAttemptV1 {
            payload_bytes: payload.len() as u64, decode_attempts: 0,
            events_decoded: 0, events_checked: 0, elapsed_micros: 0,
        };
        let parsed = parse_label(source, record, payload, &mut attempt);
        attempt.elapsed_micros = u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX);
        let (label, source_record_digest) = parsed.map_err(|failure| NativeMcpProjectionErrorV1 {
            failure, attempt: attempt.clone(),
        })?;
        Ok(Self { source: source.clone(), label, source_record_digest, attempt })
    }
    pub fn label(&self) -> &str { &self.label }
    pub fn source_record_digest(&self) -> Digest32 { self.source_record_digest }
    pub fn attempt(&self) -> &NativeMcpProjectionAttemptV1 { &self.attempt }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

impl TrajectoryHeadSampleV1 {
    /// Reuses the original fixed-generation/actual-feature/action-map checks.
    /// The host must separately establish the parsed bytes' observed provenance.
    pub fn from_native_mcp_projection(
        observed: &TrajectoryHeadObservationV1<'_>, parsed: &NativeMcpSingleCallLabelV1,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        if *observed.source != parsed.source {
            return Err(TrajectoryHeadErrorV1::SourceBindingMismatch);
        }
        Self::from_label(observed, parsed.source_record_digest, &parsed.label)
    }
}

fn parse_label(source: &TrajectorySourceV1, record: &NativeRunRecord, payload: &[u8],
    attempt: &mut NativeMcpProjectionAttemptV1)
    -> Result<(String, Digest32), NativeMcpProjectionFailureV1>
{
    use NativeMcpProjectionFailureV1 as E;
    if payload.is_empty() || payload.len() > MAX_BYTES { return Err(E::Capacity); }
    if source.schema_digest != native_mcp_single_call_schema_v1() { return Err(E::Schema); }
    let (record_digest, _) = validated_native_label_v1(source, record).map_err(E::Native)?;
    let output = record.observation.as_ref().ok_or(E::Native(TrajectoryHeadErrorV1::MissingObservation))?;
    attempt.decode_attempts = 1;
    let document: Document = serde_json::from_slice(payload).map_err(|_| E::InvalidWire)?;
    attempt.events_decoded = document.events.len() as u64;
    if document.schema != "hepta.native.authorized-public-mcp-projection.v1"
        || document.coverage != "app-server-public-notification-projection"
        || document.excluded_result_fields != ["_meta"]
        || document.excluded_content_block_fields != ["_meta"]
        || document.excluded_item_fields != ["appContext", "mcpAppResourceUri", "pluginId", "readOnlyHint"]
        || document.selected_notification_kinds != ["item/started", "item/completed", "item/mcpToolCall/progress"]
    { return Err(E::Schema); }
    if document.events.len() > MAX_EVENTS { return Err(E::Capacity); }
    let mut started: Option<&Item> = None;
    let mut completed = false;
    for (ordinal, event) in document.events.iter().enumerate() {
        attempt.events_checked += 1;
        let notification = &event.notification;
        if event.ordinal != ordinal || notification.thread_id != output.thread_id
            || notification.turn_id != output.turn_id
        { return Err(E::Lifecycle); }
        match notification.method.as_str() {
            "item/started" => {
                if started.is_some() { return Err(E::CallCount); }
                let item = notification.item.as_ref().ok_or(E::Lifecycle)?;
                if notification.item_id.is_some() || notification.message.is_some()
                    || notification.timestamp_ms.is_none() || !valid_id(&item.id)
                    || !valid_id(&item.server) || !valid_id(&item.tool)
                    || item.status != "inProgress" || item.result.is_some()
                    || item.error.is_some() || item.duration_ms.is_some()
                { return Err(E::Lifecycle); }
                started = Some(item);
            }
            "item/completed" => {
                let first = started.ok_or(E::Lifecycle)?;
                let item = notification.item.as_ref().ok_or(E::Lifecycle)?;
                if completed || notification.item_id.is_some() || notification.message.is_some()
                    || notification.timestamp_ms.is_none() || item.id != first.id
                    || item.server != first.server || item.tool != first.tool
                    || item.arguments != first.arguments
                { return Err(E::Lifecycle); }
                if item.status == "failed" { return Err(E::UnsuccessfulCall); }
                if item.status != "completed" || item.result.is_none() || item.error.is_some()
                { return Err(E::Lifecycle); }
                completed = true;
            }
            "item/mcpToolCall/progress" => {
                let first = started.ok_or(E::Lifecycle)?;
                if completed || notification.item.is_some()
                    || notification.item_id.as_deref() != Some(first.id.as_str())
                    || notification.message.is_none() || notification.timestamp_ms.is_some()
                { return Err(E::Lifecycle); }
            }
            _ => return Err(E::Lifecycle),
        }
    }
    let first = started.ok_or(E::CallCount)?;
    if !completed { return Err(E::Lifecycle); }
    let label = native_mcp_single_call_label_v1(&first.server, &first.tool).map_err(E::Native)?;
    let digest = Digest32::of_parts(&[
        b"hepta.native-cell.original-record-public-mcp-source.v1\0",
        record_digest.as_array(), &(payload.len() as u64).to_be_bytes(), payload,
    ]);
    Ok((label, digest))
}

fn valid_id(value: &str) -> bool {
    !value.is_empty() && value.len() <= 256 && !value.bytes().any(|byte| byte.is_ascii_control())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: String, coverage: String, excluded_result_fields: Vec<String>,
    excluded_content_block_fields: Vec<String>, excluded_item_fields: Vec<String>,
    selected_notification_kinds: Vec<String>, events: Vec<Event>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Event { ordinal: usize, notification: Notification }
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Notification {
    method: String, thread_id: String, turn_id: String,
    item: Option<Item>, item_id: Option<String>, message: Option<String>, timestamp_ms: Option<i64>,
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Item {
    id: String, server: String, tool: String, status: String, arguments: Value,
    result: Option<ResultData>, error: Option<ErrorData>, duration_ms: Option<i64>,
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ResultData {
    // Exact visible shape is checked even though result content is not a label.
    #[serde(rename = "content")]
    _content: Vec<Value>,
    #[serde(rename = "structuredContent")]
    _structured_content: Option<Value>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ErrorData { #[serde(rename = "message")] _message: String }

#[cfg(test)]
#[path = "trajectory_native_mcp_tests.rs"]
mod tests;
