//! Borrowed projection of existing public MCP notifications. This module never
//! accepts caller-authored trace records. Only MCP item/progress notifications
//! are selected; typed result _meta, each content object's top-level _meta, and
//! app-context fields are omitted. Business JSON and public strings are not
//! recursively redacted, and the separate legacy terminal payload is unchanged.
use codex_app_server_protocol::{McpToolCallStatus, ServerNotification, ThreadItem};
use serde::ser::{SerializeMap, SerializeSeq};
use serde::{Serialize, Serializer};
use serde_json::Value;

#[derive(Clone, Copy)]
pub(super) enum Stage { Started, Completed, Progress }

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct VisibleItem<'a> {
    pub(super) id: &'a str,
    pub(super) server: &'a str,
    pub(super) tool: &'a str,
    pub(super) status: &'a McpToolCallStatus,
    pub(super) arguments: &'a Value,
    result: Option<VisibleResult<'a>>,
    error: Option<VisibleError<'a>>,
    duration_ms: Option<i64>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct VisibleResult<'a> {
    content: VisibleContent<'a>,
    structured_content: Option<&'a Value>,
}

#[derive(Serialize)]
struct VisibleError<'a> { message: &'a str }

// MCP content blocks carry protocol metadata at their object root. Borrowed
// serialization removes that known field without cloning unbounded JSON or
// deleting similarly named keys from arbitrary nested business content.
struct VisibleContent<'a>(&'a [Value]);
impl Serialize for VisibleContent<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut sequence = serializer.serialize_seq(Some(self.0.len()))?;
        for block in self.0 { sequence.serialize_element(&VisibleContentBlock(block))?; }
        sequence.end()
    }
}
struct VisibleContentBlock<'a>(&'a Value);
impl Serialize for VisibleContentBlock<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let Value::Object(fields) = self.0 else { return self.0.serialize(serializer); };
        let count = fields.len() - usize::from(fields.contains_key("_meta"));
        let mut object = serializer.serialize_map(Some(count))?;
        for (key, value) in fields {
            if key != "_meta" { object.serialize_entry(key, value)?; }
        }
        object.end()
    }
}

impl<'a> VisibleItem<'a> {
    fn from_item(item: &'a ThreadItem) -> Option<Self> {
        let ThreadItem::McpToolCall {
            id, server, tool, status, arguments, result, error, duration_ms, ..
        } = item else { return None; };
        Some(Self {
            id, server, tool, status, arguments,
            result: result.as_ref().map(|result| VisibleResult {
                content: VisibleContent(&result.content), structured_content: result.structured_content.as_ref(),
            }),
            error: error.as_ref().map(|error| VisibleError { message: &error.message }), duration_ms: *duration_ms,
        })
    }
    pub(super) fn valid_started(&self) -> bool {
        *self.status == McpToolCallStatus::InProgress
            && self.result.is_none() && self.error.is_none() && self.duration_ms.is_none()
    }
    pub(super) fn valid_completed(&self) -> bool {
        let one_result = self.result.is_some() != self.error.is_some();
        match self.status {
            McpToolCallStatus::InProgress => false,
            McpToolCallStatus::Completed => self.result.is_some() && self.error.is_none(),
            McpToolCallStatus::Failed => one_result,
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct VisibleNotification<'a> {
    method: &'static str,
    pub(super) thread_id: &'a str,
    pub(super) turn_id: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(super) item: Option<VisibleItem<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(super) item_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    message: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    timestamp_ms: Option<i64>,
    #[serde(skip)]
    pub(super) stage: Stage,
}
impl<'a> VisibleNotification<'a> {
    pub(super) fn select(notification: &'a ServerNotification) -> Option<Self> {
        match notification {
            ServerNotification::ItemStarted(value) => Some(Self {
                method: "item/started", thread_id: &value.thread_id, turn_id: &value.turn_id,
                item: Some(VisibleItem::from_item(&value.item)?), item_id: None,
                message: None, timestamp_ms: Some(value.started_at_ms), stage: Stage::Started,
            }),
            ServerNotification::ItemCompleted(value) => Some(Self {
                method: "item/completed", thread_id: &value.thread_id, turn_id: &value.turn_id,
                item: Some(VisibleItem::from_item(&value.item)?), item_id: None,
                message: None, timestamp_ms: Some(value.completed_at_ms), stage: Stage::Completed,
            }),
            ServerNotification::McpToolCallProgress(value) => Some(Self {
                method: "item/mcpToolCall/progress", thread_id: &value.thread_id, turn_id: &value.turn_id,
                item: None, item_id: Some(&value.item_id), message: Some(&value.message),
                timestamp_ms: None, stage: Stage::Progress,
            }),
            _ => None,
        }
    }
}

#[derive(Serialize)]
pub(super) struct RecordedNotification<'a> {
    pub(super) ordinal: usize,
    pub(super) notification: &'a VisibleNotification<'a>,
}
