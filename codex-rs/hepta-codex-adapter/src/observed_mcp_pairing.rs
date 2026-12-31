//! Shared, bounded pairing of visible MCP events. This is observation material,
//! not a terminal-turn witness, an owner admission, or a permission grant.

use std::error::Error as StdError;
use std::fmt;
use std::io;
use std::io::Write;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::McpToolCallStatus;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Serialize;
use serde_json::json;

use crate::CodexOperationIntent;
use crate::Error;
use crate::McpPreActionContextRefV1;
use crate::project_observed_mcp_completion_v1;
use crate::request_digest;
use crate::validate_product_transport_binding;

pub(crate) const MAX_CAPTURE_BYTES: usize = 2 * 1024 * 1024;
pub(crate) const MAX_CALLS: usize = 64;
// Conservative logical metadata charge, including IDs, digests, timestamps,
// counters, completion lengths and tags. This is not an allocator/RSS estimate.
pub(crate) const PAIRING_METADATA_BASE: usize = 128;
pub(crate) const MAX_CALL_METADATA: usize = 192;

/// Bounded failure categories. A failure never requests a retry or an action.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ObservedMcpCaptureErrorV1 {
    InvalidScope,
    InvalidBinding(&'static str),
    InvalidSequence(&'static str),
    Adapter(Error),
    BudgetExceeded,
    Encoding,
    Clock,
    Expired,
    Cancelled,
    Revoked,
    StreamLost,
    Incomplete,
    DispatchAlreadyStarted,
    DispatchResultUnknown,
}

impl fmt::Display for ObservedMcpCaptureErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl StdError for ObservedMcpCaptureErrorV1 {}
impl From<Error> for ObservedMcpCaptureErrorV1 {
    fn from(error: Error) -> Self {
        Self::Adapter(error)
    }
}

pub(crate) type CaptureResult<T> = Result<T, ObservedMcpCaptureErrorV1>;

pub(crate) struct BoundedCaptureBytes {
    pub(crate) bytes: Vec<u8>,
    maximum: usize,
    exceeded: bool,
}

impl BoundedCaptureBytes {
    pub(crate) fn new(maximum: usize) -> Self {
        Self {
            bytes: Vec::new(),
            maximum,
            exceeded: false,
        }
    }

    pub(crate) fn encode<T: Serialize>(value: &T, maximum: usize) -> CaptureResult<Vec<u8>> {
        let mut writer = Self::new(maximum);
        serde_json::to_writer(&mut writer, value).map_err(|_| {
            if writer.exceeded {
                ObservedMcpCaptureErrorV1::BudgetExceeded
            } else {
                ObservedMcpCaptureErrorV1::Encoding
            }
        })?;
        Ok(writer.bytes)
    }
}

impl Write for BoundedCaptureBytes {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if bytes.len() > self.maximum.saturating_sub(self.bytes.len()) {
            self.exceeded = true;
            return Err(io::Error::other("MCP capture encoding budget"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

struct PendingCall {
    call_id: StableId,
    action_digest: Digest32,
    started_at_ms: i64,
    completion: Option<Vec<u8>>,
}

/// Low-level process-local pairing shared by the native owner and ordinary
/// observer. The request reference remains a caller claim at this layer.
/// `finish` proves only that every retained start has an observed completion;
/// callers must separately enforce their terminality and publication contracts.
pub struct ObservedMcpPairingV1 {
    maximum_calls: usize,
    maximum_payload_bytes: usize,
    request_digest: Digest32,
    context_digest: Digest32,
    calls: Vec<PendingCall>,
    payload_bytes: usize,
    metadata_bytes: usize,
    refused: Option<ObservedMcpCaptureErrorV1>,
}

impl ObservedMcpPairingV1 {
    pub fn freeze_request(
        maximum_calls: usize,
        maximum_payload_bytes: usize,
        intent: &CodexOperationIntent,
        payload: &[u8],
    ) -> CaptureResult<Self> {
        if !(1..=MAX_CALLS).contains(&maximum_calls)
            || !(1..=MAX_CAPTURE_BYTES).contains(&maximum_payload_bytes)
        {
            return Err(ObservedMcpCaptureErrorV1::InvalidScope);
        }
        let context_digest = Digest32::of_bytes(payload);
        if context_digest != intent.payload_digest {
            return Err(ObservedMcpCaptureErrorV1::InvalidBinding("request payload"));
        }
        Ok(Self {
            maximum_calls,
            maximum_payload_bytes,
            request_digest: request_digest(intent),
            context_digest,
            calls: Vec::new(),
            payload_bytes: 0,
            metadata_bytes: PAIRING_METADATA_BASE,
            refused: None,
        })
    }

    /// Includes canonical metadata charges as well as selected completion bytes.
    /// Upstream event parsing, allocator capacity and caller copies are excluded.
    pub fn retained_charge(&self) -> usize {
        self.metadata_bytes + self.payload_bytes
    }

    pub fn observe(
        &mut self,
        intent: &CodexOperationIntent,
        turn_id: &StableId,
        event: &RemoteAppServerObservedEvent,
    ) -> CaptureResult<()> {
        if let Some(error) = &self.refused {
            return Err(error.clone());
        }
        let result = self.observe_checked(intent, turn_id, event);
        if let Err(error) = &result {
            self.calls.clear();
            self.payload_bytes = 0;
            self.metadata_bytes = PAIRING_METADATA_BASE;
            self.refused = Some(error.clone());
        }
        result
    }

    fn observe_checked(
        &mut self,
        intent: &CodexOperationIntent,
        turn_id: &StableId,
        event: &RemoteAppServerObservedEvent,
    ) -> CaptureResult<()> {
        validate_product_transport_binding(
            intent,
            event.connection_id(),
            event.server_version(),
            event.codex_home(),
        )?;
        if self.request_digest != request_digest(intent)
            || self.context_digest != intent.payload_digest
        {
            return Err(ObservedMcpCaptureErrorV1::InvalidBinding("frozen request"));
        }
        let notification = match event.event() {
            AppServerEvent::ServerNotification(value) => value,
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Err(ObservedMcpCaptureErrorV1::StreamLost);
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
        if turn == turn_id.as_str() && thread != intent.thread_id.as_str() {
            return Err(ObservedMcpCaptureErrorV1::InvalidBinding("turn/thread"));
        }
        if thread != intent.thread_id.as_str() || turn != turn_id.as_str() {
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
        // StableId currently enforces 128 bytes (hepta-types/identity.rs).
        // Enforce this core's own 192 = 64 + 128 metadata bound as well, so
        // a future widening of StableId cannot silently invalidate its reserve.
        if id.len() > MAX_CALL_METADATA - 64 {
            return Err(ObservedMcpCaptureErrorV1::BudgetExceeded);
        }
        let call_id = StableId::new(id.clone())
            .map_err(|_| ObservedMcpCaptureErrorV1::InvalidBinding("call ID"))?;
        for name in [server, tool] {
            if name.is_empty() || name.len() > 256 || name.chars().any(char::is_control) {
                return Err(ObservedMcpCaptureErrorV1::InvalidBinding("action identity"));
            }
        }
        let action = BoundedCaptureBytes::encode(&(server, tool, arguments), 18 * 1024)?;
        let action_digest = Digest32::of_bytes(&action);
        let index = self.calls.iter().position(|value| value.call_id == call_id);
        if let Some(started_at_ms) = started_at_ms {
            if *status != McpToolCallStatus::InProgress || started_at_ms < 0 {
                return Err(ObservedMcpCaptureErrorV1::InvalidSequence(
                    "start status/time",
                ));
            }
            if let Some(index) = index {
                let previous = &self.calls[index];
                if previous.action_digest != action_digest
                    || previous.started_at_ms != started_at_ms
                {
                    return Err(ObservedMcpCaptureErrorV1::InvalidSequence(
                        "changed start replay",
                    ));
                }
            } else {
                if self.calls.len() >= self.maximum_calls {
                    return Err(ObservedMcpCaptureErrorV1::BudgetExceeded);
                }
                self.metadata_bytes += 64 + call_id.as_str().len();
                self.calls.push(PendingCall {
                    call_id,
                    action_digest,
                    started_at_ms,
                    completion: None,
                });
            }
            return Ok(());
        }
        let index = index.ok_or(ObservedMcpCaptureErrorV1::InvalidSequence(
            "completion without start",
        ))?;
        let previous = &self.calls[index];
        if previous.action_digest != action_digest {
            return Err(ObservedMcpCaptureErrorV1::InvalidSequence(
                "action mismatch",
            ));
        }
        let context = McpPreActionContextRefV1 {
            request_digest: self.request_digest,
            thread_id: intent.thread_id.clone(),
            turn_id: turn_id.clone(),
            call_id,
            context_digest: self.context_digest,
        };
        let projected = project_observed_mcp_completion_v1(intent, &context, event)?.ok_or(
            ObservedMcpCaptureErrorV1::InvalidSequence("missing projection"),
        )?;
        let source = projected.source();
        let action = projected.action();
        let outcome = projected.outcome();
        if outcome.completed_at_ms < previous.started_at_ms {
            return Err(ObservedMcpCaptureErrorV1::InvalidSequence(
                "completion precedes start",
            ));
        }
        // Preserve the existing native sidecar's exact selected-field encoding.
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
        let encoded = BoundedCaptureBytes::encode(&selected, self.maximum_payload_bytes)?;
        if let Some(previous) = &previous.completion {
            if previous != &encoded {
                return Err(ObservedMcpCaptureErrorV1::InvalidSequence(
                    "changed completion replay",
                ));
            }
        } else {
            if encoded.len() > self.maximum_payload_bytes - self.payload_bytes {
                return Err(ObservedMcpCaptureErrorV1::BudgetExceeded);
            }
            self.payload_bytes += encoded.len();
            self.calls[index].completion = Some(encoded);
        }
        Ok(())
    }

    pub fn is_complete(&self) -> bool {
        self.refused.is_none() && self.calls.iter().all(|call| call.completion.is_some())
    }

    pub fn finish(self, maximum_bytes: usize) -> CaptureResult<ObservedMcpCallSequenceV1> {
        if let Some(error) = self.refused {
            return Err(error);
        }
        if self.calls.iter().any(|call| call.completion.is_none()) {
            return Err(ObservedMcpCaptureErrorV1::Incomplete);
        }
        let mut encoded = BoundedCaptureBytes::new(maximum_bytes.min(self.maximum_payload_bytes));
        encoded
            .write_all(
                b"{\"schemaVersion\":1,\"contextProfile\":\"turn_start_request.v1\",\"calls\":[",
            )
            .map_err(|_| ObservedMcpCaptureErrorV1::BudgetExceeded)?;
        for (index, call) in self.calls.iter().enumerate() {
            if index != 0 {
                encoded
                    .write_all(b",")
                    .map_err(|_| ObservedMcpCaptureErrorV1::BudgetExceeded)?;
            }
            encoded
                .write_all(
                    call.completion
                        .as_deref()
                        .ok_or(ObservedMcpCaptureErrorV1::Incomplete)?,
                )
                .map_err(|_| ObservedMcpCaptureErrorV1::BudgetExceeded)?;
        }
        encoded
            .write_all(b"]}")
            .map_err(|_| ObservedMcpCaptureErrorV1::BudgetExceeded)?;
        Ok(ObservedMcpCallSequenceV1 {
            context_digest: self.context_digest,
            call_count: self.calls.len(),
            payload: encoded.bytes,
        })
    }
}

/// Paired selected fields only. This value does not establish source-turn end,
/// native settlement, permission, complete behavior, or a NoTool training label.
pub struct ObservedMcpCallSequenceV1 {
    context_digest: Digest32,
    call_count: usize,
    payload: Vec<u8>,
}

impl ObservedMcpCallSequenceV1 {
    pub fn context_digest(&self) -> Digest32 {
        self.context_digest
    }
    pub fn call_count(&self) -> usize {
        self.call_count
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn into_payload(self) -> Vec<u8> {
        self.payload
    }
}
