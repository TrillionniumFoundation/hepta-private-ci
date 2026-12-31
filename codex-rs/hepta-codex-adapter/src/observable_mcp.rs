//! Read-only projection of an exact-bound, visible MCP completion.

use std::io;
use std::io::Write;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::McpToolCallStatus;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AppServerRequestBinding;
use crate::CodexOperationIntent;
use crate::Error;
use crate::request_digest;
use crate::validate_product_transport_binding;

const MAX_NAME_BYTES: usize = 256;
const MAX_ARGUMENT_BYTES: usize = 16 * 1024;
const MAX_RESULT_TEXT_BYTES: usize = 16 * 1024;
const MAX_RESULT_BLOCKS: usize = 64;
const MAX_ERROR_BYTES: usize = 4 * 1024;

/// Owner-supplied reference to context captured before this action was chosen.
///
/// The owner must retain the referenced context and its capture provenance.
/// A nonzero digest is not evidence of capture time, permission, or usefulness.
/// Turn/call IDs are correlation keys, not prediction features. This adapter
/// never builds context or features from the selected tool, arguments or result.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct McpPreActionContextRefV1 {
    pub request_digest: Digest32,
    pub thread_id: StableId,
    pub turn_id: StableId,
    pub call_id: StableId,
    pub context_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VisibleMcpActionV1 {
    pub server: String,
    pub tool: String,
    /// Bounded JSON of the observed arguments, not necessarily execution bytes.
    pub arguments_json: String,
}

#[derive(Clone, Debug, PartialEq)]
pub struct VisibleMcpOutcomeV1 {
    /// The source's terminal status; this is not a reward or utility label.
    pub status: McpToolCallStatus,
    pub result_present: bool,
    pub result_text: Vec<String>,
    /// True when this projection dropped result fields or non-text blocks.
    /// False does not establish completeness: upstream may already truncate.
    pub result_fields_omitted: bool,
    pub error: Option<String>,
    pub completed_at_ms: i64,
    pub duration_ms: Option<i64>,
}

/// Process-local observation only. No wire decoder or authority upgrade exists.
#[derive(Clone, Debug, PartialEq)]
pub struct ObservedMcpCompletionV1 {
    source: AppServerRequestBinding,
    pre_action: McpPreActionContextRefV1,
    action: VisibleMcpActionV1,
    outcome: VisibleMcpOutcomeV1,
}

impl ObservedMcpCompletionV1 {
    pub fn source(&self) -> &AppServerRequestBinding {
        &self.source
    }

    pub fn pre_action(&self) -> &McpPreActionContextRefV1 {
        &self.pre_action
    }

    pub fn action(&self) -> &VisibleMcpActionV1 {
        &self.action
    }

    pub fn outcome(&self) -> &VisibleMcpOutcomeV1 {
        &self.outcome
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// Project only `ItemCompleted(McpToolCall)` from the original observed stream.
///
/// This does not consume the stream, grant capture/training consent, infer a
/// candidate set or propensity, produce training targets, or adopt an update.
/// The caller must supply its retained pre-action reference and expected call.
/// Request metadata remains an owner claim checked for consistency, not newly
/// authenticated admission/generation evidence. Bounds apply to this projection,
/// not to the upstream event's parsing, memory use or payload completeness.
/// Unrelated items are ignored without inspecting their payload. App metadata,
/// structured results, and non-text result blocks are not copied. Oversize
/// selected fields are rejected, never silently truncated by this adapter.
pub fn project_observed_mcp_completion_v1(
    intent: &CodexOperationIntent,
    pre_action: &McpPreActionContextRefV1,
    observed: &RemoteAppServerObservedEvent,
) -> Result<Option<ObservedMcpCompletionV1>, Error> {
    validate_product_transport_binding(
        intent,
        observed.connection_id(),
        observed.server_version(),
        observed.codex_home(),
    )?;
    if pre_action.request_digest != request_digest(intent) {
        return Err(Error::CorrelationMismatch("pre-action request"));
    }
    if pre_action.thread_id != intent.thread_id {
        return Err(Error::CorrelationMismatch("pre-action thread"));
    }
    if pre_action.context_digest.is_zero() {
        return Err(Error::EmptyDigest("pre-action context"));
    }
    let AppServerEvent::ServerNotification(notification) = observed.event() else {
        return Ok(None);
    };
    let ServerNotification::ItemCompleted(completed) = notification.as_ref() else {
        return Ok(None);
    };
    let ThreadItem::McpToolCall {
        id,
        server,
        tool,
        status,
        arguments,
        result,
        error,
        duration_ms,
        ..
    } = &completed.item
    else {
        return Ok(None);
    };
    if completed.thread_id != pre_action.thread_id.as_str() {
        return Err(Error::CorrelationMismatch("thread"));
    }
    if completed.turn_id != pre_action.turn_id.as_str() {
        return Err(Error::CorrelationMismatch("turn"));
    }
    if id != pre_action.call_id.as_str() {
        return Err(Error::CorrelationMismatch("mcp call"));
    }
    match status {
        McpToolCallStatus::InProgress => return Err(Error::NonTerminalObservation),
        McpToolCallStatus::Completed | McpToolCallStatus::Failed => {}
    }
    for name in [server, tool] {
        if name.is_empty() || name.len() > MAX_NAME_BYTES || name.chars().any(char::is_control) {
            return Err(Error::InvalidObservationIdentity("mcp name"));
        }
    }
    if completed.completed_at_ms < 0 || duration_ms.is_some_and(|value| value < 0) {
        return Err(Error::InvalidObservationIdentity("mcp time"));
    }
    let mut encoded = BoundedArguments::default();
    serde_json::to_writer(&mut encoded, arguments).map_err(|_| {
        if encoded.limit_exceeded {
            Error::InvalidObservationIdentity("mcp arguments length")
        } else {
            Error::ObservationEncodingFailed
        }
    })?;
    let arguments_json =
        String::from_utf8(encoded.bytes).map_err(|_| Error::ObservationEncodingFailed)?;
    let mut result_text = Vec::new();
    let mut text_bytes = 0;
    let mut result_fields_omitted = false;
    if let Some(result) = result {
        if result.content.len() > MAX_RESULT_BLOCKS {
            return Err(Error::InvalidObservationIdentity("mcp result block count"));
        }
        result_fields_omitted = result.structured_content.is_some() || result.meta.is_some();
        for block in &result.content {
            if block.get("type").and_then(serde_json::Value::as_str) != Some("text") {
                result_fields_omitted = true;
                continue;
            }
            let text = block
                .get("text")
                .and_then(serde_json::Value::as_str)
                .ok_or(Error::InvalidObservationIdentity("mcp text block"))?;
            if text.len() > MAX_RESULT_TEXT_BYTES - text_bytes {
                return Err(Error::InvalidObservationIdentity("mcp result text length"));
            }
            text_bytes += text.len();
            result_fields_omitted |= block.as_object().is_some_and(|object| object.len() != 2);
            result_text.push(text.to_owned());
        }
    }
    if error
        .as_ref()
        .is_some_and(|value| value.message.len() > MAX_ERROR_BYTES)
    {
        return Err(Error::InvalidObservationIdentity("mcp error length"));
    }
    Ok(Some(ObservedMcpCompletionV1 {
        source: intent
            .app_server_binding
            .clone()
            .ok_or(Error::ProductBindingRequired)?,
        pre_action: pre_action.clone(),
        action: VisibleMcpActionV1 {
            server: server.clone(),
            tool: tool.clone(),
            arguments_json,
        },
        outcome: VisibleMcpOutcomeV1 {
            status: status.clone(),
            result_present: result.is_some(),
            result_text,
            result_fields_omitted,
            error: error.as_ref().map(|value| value.message.clone()),
            completed_at_ms: completed.completed_at_ms,
            duration_ms: *duration_ms,
        },
    }))
}

#[derive(Default)]
struct BoundedArguments {
    bytes: Vec<u8>,
    limit_exceeded: bool,
}

impl Write for BoundedArguments {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if bytes.len() > MAX_ARGUMENT_BYTES - self.bytes.len() {
            self.limit_exceeded = true;
            return Err(io::Error::other("MCP argument length limit"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
#[path = "observable_mcp_tests.rs"]
mod tests;
