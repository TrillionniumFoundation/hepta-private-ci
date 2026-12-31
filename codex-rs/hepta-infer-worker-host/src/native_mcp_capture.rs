//! Optional visible MCP observations in the existing native turn event spine.
//! The context profile is the original TurnStart request, not the complete
//! evolving state before each tool call. Actions and outcomes are never features.

use std::io::Write;
use std::sync::Arc;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::McpToolCallStatus;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::McpPreActionContextRefV1;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_codex_adapter::project_observed_mcp_completion_v1;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::json;

use super::CodexTurnBinding;
use super::Result;
use super::capture::BoundedPayload;

/// Explicit local capture scope. The ordinary turn owner leaves this disabled.
/// It grants no sharing, training, execution, or adoption authority.
#[derive(Clone, Copy, Debug)]
pub struct NativeMcpCaptureScopeV1 {
    pub maximum_calls_per_turn: usize,
    /// Serialized selected-field bytes; not upstream parsing, RSS or Arc clones.
    /// Pending call metadata is separately bounded by call count and StableId.
    pub maximum_pending_payload_bytes: usize,
}

impl NativeMcpCaptureScopeV1 {
    pub(super) fn validate(self) -> Result<()> {
        if !(1..=64).contains(&self.maximum_calls_per_turn)
            || !(1..=2 * 1024 * 1024).contains(&self.maximum_pending_payload_bytes)
        {
            return Err("invalid native MCP capture capacity".into());
        }
        Ok(())
    }
}

/// Opaque sidecar published only with the original durably settled turn.
/// Its separate digest leaves the existing observed-turn V1 digest unchanged.
/// Absence, or an empty call list, is not a NoTool target or completeness proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeObservedMcpTurnV1 {
    parent_turn_digest: Digest32,
    request_context_digest: Digest32,
    call_count: usize,
    payload: Arc<[u8]>,
    digest: Digest32,
}

impl NativeObservedMcpTurnV1 {
    pub fn parent_turn_digest(&self) -> Digest32 {
        self.parent_turn_digest
    }
    pub fn request_context_digest(&self) -> Digest32 {
        self.request_context_digest
    }
    pub fn call_count(&self) -> usize {
        self.call_count
    }
    /// Versioned selected fields in observed start order, never a wire constructor.
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

struct PendingCall {
    call_id: StableId,
    action_digest: Digest32,
    started_at_ms: i64,
    completion: Option<Vec<u8>>,
}

pub(super) struct PendingMcpCapture {
    scope: NativeMcpCaptureScopeV1,
    request_digest: Digest32,
    context_digest: Digest32,
    calls: Vec<PendingCall>,
    bytes: usize,
    refused: bool,
}

impl PendingMcpCapture {
    // Called before the original authorized TurnStart send. No later event
    // supplies or replaces the request context, even for subsequent tool calls.
    pub(super) fn freeze_request(
        scope: NativeMcpCaptureScopeV1,
        intent: &CodexOperationIntent,
        payload: &[u8],
    ) -> Self {
        let context_digest = Digest32::of_bytes(payload);
        Self {
            scope,
            request_digest: request_digest(intent),
            context_digest,
            calls: Vec::new(),
            bytes: 0,
            refused: context_digest != intent.payload_digest,
        }
    }

    // Capture failures discard this sidecar, never change an authorized run.
    pub(super) fn observe(
        &mut self,
        binding: &CodexTurnBinding,
        event: &RemoteAppServerObservedEvent,
    ) {
        if !self.refused && self.observe_checked(binding, event).is_err() {
            self.refused = true;
            self.calls.clear();
            self.bytes = 0;
        }
    }

    fn observe_checked(
        &mut self,
        binding: &CodexTurnBinding,
        event: &RemoteAppServerObservedEvent,
    ) -> Result<()> {
        let notification = match event.event() {
            AppServerEvent::ServerNotification(notification) => notification,
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Err("native MCP observation stream lost".into());
            }
            AppServerEvent::ServerRequest(_) => return Ok(()),
        };
        let (thread, turn, item, started_at_ms) = match notification.as_ref() {
            ServerNotification::ItemStarted(value) => (
                &value.thread_id,
                &value.turn_id,
                &value.item,
                Some(value.started_at_ms),
            ),
            ServerNotification::ItemCompleted(value) => {
                (&value.thread_id, &value.turn_id, &value.item, None)
            }
            _ => return Ok(()),
        };
        if thread != binding.intent.thread_id.as_str() || turn != binding.turn_id.as_str() {
            return Ok(());
        }
        let ThreadItem::McpToolCall {
            id,
            server,
            tool,
            arguments,
            status,
            ..
        } = item
        else {
            return Ok(());
        };
        if self.request_digest != request_digest(&binding.intent)
            || self.context_digest != binding.intent.payload_digest
        {
            return Err("native MCP frozen request changed".into());
        }
        // Reuse the original adapter's transport gate; non-terminal items yield None.
        adapt_observed_event(&binding.intent, &binding.turn_id, event)?;
        let call_id = StableId::new(id.clone())?;
        for name in [server, tool] {
            if name.is_empty() || name.len() > 256 || name.chars().any(char::is_control) {
                return Err("native MCP action identity".into());
            }
        }
        let mut action = BoundedPayload {
            bytes: Vec::new(),
            maximum: 18 * 1024,
            exceeded: false,
        };
        serde_json::to_writer(&mut action, &(server, tool, arguments))?;
        let action_digest = Digest32::of_bytes(&action.bytes);
        let index = self.calls.iter().position(|value| value.call_id == call_id);
        if let Some(started_at_ms) = started_at_ms {
            if *status != McpToolCallStatus::InProgress || started_at_ms < 0 {
                return Err("native MCP start status/time".into());
            }
            if let Some(index) = index {
                let previous = &self.calls[index];
                if previous.action_digest != action_digest
                    || previous.started_at_ms != started_at_ms
                {
                    return Err("native MCP changed start replay".into());
                }
            } else {
                if self.calls.len() >= self.scope.maximum_calls_per_turn {
                    return Err("native MCP pending call capacity".into());
                }
                self.calls.push(PendingCall {
                    call_id,
                    action_digest,
                    started_at_ms,
                    completion: None,
                });
            }
            return Ok(());
        }
        let index = index.ok_or("native MCP completion without observed start")?;
        let previous = &self.calls[index];
        if previous.action_digest != action_digest {
            return Err("native MCP start/completion action mismatch".into());
        }
        let context = McpPreActionContextRefV1 {
            request_digest: self.request_digest,
            thread_id: binding.intent.thread_id.clone(),
            turn_id: binding.turn_id.clone(),
            call_id,
            context_digest: self.context_digest,
        };
        let projected = project_observed_mcp_completion_v1(&binding.intent, &context, event)?
            .ok_or("native MCP completion projection absent")?;
        let source = projected.source();
        let action = projected.action();
        let outcome = projected.outcome();
        if outcome.completed_at_ms < previous.started_at_ms {
            return Err("native MCP completion precedes start".into());
        }
        let selected = json!({
            "source": {
                "sourceAdmissionDigest": source.source_admission_digest.to_string(),
                "agentGeneration": source.agent_generation.get(),
                "sessionId": source.session_id.as_str(),
                "clientUserMessageId": source.client_user_message_id.as_str(),
                "userInputDigest": source.user_input_digest.to_string(),
                "protocolId": source.protocol_id.as_str(),
                "appServerVersion": source.app_server_version,
                "codexHomeDigest": source.codex_home_digest.to_string(),
                "connectionId": source.connection_id,
            },
            "preAction": {
                "requestDigest": context.request_digest.to_string(),
                "contextDigest": context.context_digest.to_string(),
                "threadId": context.thread_id.as_str(),
                "turnId": context.turn_id.as_str(),
                "callId": context.call_id.as_str(),
            },
            "startedAtMs": previous.started_at_ms,
            "action": { "server": action.server, "tool": action.tool, "argumentsJson": action.arguments_json },
            "outcome": {
                "status": outcome.status, "resultPresent": outcome.result_present,
                "resultText": outcome.result_text, "resultFieldsOmitted": outcome.result_fields_omitted,
                "error": outcome.error, "completedAtMs": outcome.completed_at_ms, "durationMs": outcome.duration_ms,
            },
        });
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum: self.scope.maximum_pending_payload_bytes,
            exceeded: false,
        };
        serde_json::to_writer(&mut encoded, &selected)?;
        if let Some(previous) = &previous.completion {
            if previous != &encoded.bytes {
                return Err("native MCP changed visible completion replay".into());
            }
        } else {
            if encoded.bytes.len() > self.scope.maximum_pending_payload_bytes - self.bytes {
                return Err("native MCP pending payload capacity".into());
            }
            self.bytes += encoded.bytes.len();
            self.calls[index].completion = Some(encoded.bytes);
        }
        Ok(())
    }

    pub(super) fn finish(
        self,
        parent_turn_digest: Digest32,
        remaining: usize,
    ) -> Result<NativeObservedMcpTurnV1> {
        if self.refused || self.calls.iter().any(|value| value.completion.is_none()) {
            return Err("native MCP incomplete or refused capture".into());
        }
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum: remaining.min(self.scope.maximum_pending_payload_bytes),
            exceeded: false,
        };
        encoded.write_all(
            b"{\"schemaVersion\":1,\"contextProfile\":\"turn_start_request.v1\",\"calls\":[",
        )?;
        for (index, call) in self.calls.iter().enumerate() {
            if index != 0 {
                encoded.write_all(b",")?;
            }
            encoded.write_all(
                call.completion
                    .as_ref()
                    .ok_or("native MCP missing completion")?,
            )?;
        }
        encoded.write_all(b"]}")?;
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-mcp.v1",
            parent_turn_digest.as_array(),
            self.context_digest.as_array(),
            Digest32::of_bytes(&encoded.bytes).as_array(),
        ]);
        Ok(NativeObservedMcpTurnV1 {
            parent_turn_digest,
            request_context_digest: self.context_digest,
            call_count: self.calls.len(),
            payload: Arc::from(encoded.bytes.into_boxed_slice()),
            digest,
        })
    }
}
