//! Bounded public MCP fields; no reasoning items, transport credentials or _meta.
use std::io::Write;

use codex_app_server_protocol::{McpToolCallStatus, ServerNotification, ThreadItem};
use codex_hepta_types::Digest32;
use serde::Serialize;
use serde::ser::{SerializeMap, SerializeSeq};
use serde_json::Value;

use super::{ExternalMcpCaptureProfileV1, ExternalMcpPublicToolV1};

pub(super) struct PublicCall {
    pub id: String,
    pub binding: ExternalMcpPublicToolV1,
    identity: Digest32,
    start: Vec<u8>,
    completed: Option<Vec<u8>>,
}

pub(super) struct PublicLifecycle {
    pub call: Option<PublicCall>,
    pub events: u64,
    maximum: usize,
    retained: usize,
    progress: usize,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct PublicItem<'a> {
    id: &'a str,
    server: &'a str,
    tool: &'a str,
    status: &'a McpToolCallStatus,
    arguments: &'a Value,
    result: Option<PublicResult<'a>>,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct PublicResult<'a> {
    content: PublicContent<'a>,
    structured_content: Option<&'a Value>,
}
struct PublicContent<'a>(&'a [Value]);
impl Serialize for PublicContent<'_> {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut sequence = serializer.serialize_seq(Some(self.0.len()))?;
        for block in self.0 { sequence.serialize_element(&PublicBlock(block))?; }
        sequence.end()
    }
}
struct PublicBlock<'a>(&'a Value);
impl Serialize for PublicBlock<'_> {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let Some(fields) = self.0.as_object() else { return self.0.serialize(serializer); };
        let mut map = serializer.serialize_map(None)?;
        for (key, value) in fields {
            if key != "_meta" { map.serialize_entry(key, value)?; }
        }
        map.end()
    }
}

impl PublicLifecycle {
    pub fn new(maximum: usize) -> Self {
        Self { call: None, events: 0, maximum, retained: 0, progress: 0 }
    }
    /// Returns true only for a selected event for this exact thread/turn.
    pub fn observe(&mut self, value: &ServerNotification, profile: &ExternalMcpCaptureProfileV1,
        thread_id: &str, turn_id: &str) -> Result<bool, &'static str>
    {
        let (item, started) = match value {
            ServerNotification::ItemStarted(value) if value.thread_id == thread_id && value.turn_id == turn_id => (&value.item, true),
            ServerNotification::ItemCompleted(value) if value.thread_id == thread_id && value.turn_id == turn_id => (&value.item, false),
            ServerNotification::McpToolCallProgress(value) if value.thread_id == thread_id && value.turn_id == turn_id => {
                self.events += 1;
                if self.call.as_ref().is_none_or(|call| call.id != value.item_id || call.completed.is_some()) {
                    return Err("external MCP progress outside original lifecycle");
                }
                self.progress += 1;
                return Ok(true);
            }
            _ => return Ok(false),
        };
        let ThreadItem::McpToolCall { id, server, tool, status, arguments, result, error, .. } = item else { return Ok(false); };
        self.events += 1;
        if id.is_empty() || id.len() > 256 || id.bytes().any(|b| b.is_ascii_control()) {
            return Err("external MCP call identity");
        }
        let binding = profile.public_tools.iter().find(|entry| entry.server == *server && entry.tool == *tool)
            .ok_or("external MCP tool is not explicitly public in this source profile")?;
        if result.as_ref().is_some_and(|value| value.content.iter().any(|block|
            block.get("type").and_then(Value::as_str) != Some("text"))) {
            return Err("external MCP profile only permits public text result blocks");
        }
        let identity = Digest32::of_bytes(&bounded(&(server, tool, arguments), self.maximum)?);
        let projected = PublicItem {
            id, server, tool, status, arguments,
            result: result.as_ref().map(|value| PublicResult {
                content: PublicContent(&value.content), structured_content: value.structured_content.as_ref(),
            }),
        };
        let payload = bounded(&projected, self.maximum.saturating_sub(self.retained))?;
        self.retained += payload.len();
        if started {
            if self.call.is_some() { return Err("external MCP zero-or-multiple-call classification refuses multiple calls"); }
            if *status != McpToolCallStatus::InProgress || result.is_some() || error.is_some() {
                return Err("external MCP invalid actual start");
            }
            self.call = Some(PublicCall { id: id.clone(), binding: binding.clone(), identity, start: payload, completed: None });
        } else {
            let call = self.call.as_mut().ok_or("external MCP missing actual start")?;
            if call.id != *id || call.identity != identity || call.completed.is_some() {
                return Err("external MCP changed or duplicate actual completion");
            }
            if *status != McpToolCallStatus::Completed || result.is_none() || error.is_some() {
                return Err("external MCP failed or incomplete call is not a successful label");
            }
            call.completed = Some(payload);
        }
        Ok(true)
    }
    pub fn bytes(&self) -> usize { self.retained }
    pub fn finish(self) -> Result<(PublicCall, Vec<u8>), &'static str> {
        let call = self.call.ok_or("external MCP classification requires exactly one call")?;
        let completed = call.completed.as_ref().ok_or("external MCP missing actual completion")?;
        // Only the two original lifecycle records are retained. Progress is
        // counted/validated; its free-text body is deliberately not captured.
        let start: Value = serde_json::from_slice(&call.start).map_err(|_| "external MCP start encoding")?;
        let completed: Value = serde_json::from_slice(completed).map_err(|_| "external MCP completion encoding")?;
        let payload = bounded(&serde_json::json!({
            "schema": "hepta.external.public-single-mcp-lifecycle.v1",
            "started": start, "completed": completed, "progress_events": self.progress,
        }), self.maximum)?;
        Ok((call, payload))
    }
}

pub(crate) fn bounded<T: Serialize>(value: &T, maximum: usize) -> Result<Vec<u8>, &'static str> {
    struct Bytes { value: Vec<u8>, maximum: usize }
    impl Write for Bytes {
        fn write(&mut self, value: &[u8]) -> std::io::Result<usize> {
            if value.len() > self.maximum.saturating_sub(self.value.len()) {
                return Err(std::io::Error::other("external public observation capacity"));
            }
            self.value.extend_from_slice(value);
            Ok(value.len())
        }
        fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
    }
    let mut out = Bytes { value: Vec::new(), maximum };
    serde_json::to_writer(&mut out, value).map_err(|_| "external public observation encoding/capacity")?;
    Ok(out.value)
}
