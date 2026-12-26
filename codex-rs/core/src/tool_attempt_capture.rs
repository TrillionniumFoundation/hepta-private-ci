//! Explicit, bounded material from this host's real plaintext tool dispatch.
//!
//! Original Tool V2 material is not a provider-attempt binding. The separately
//! configured provider relation has its own schema and two observation cuts;
//! neither profile grants source use, durable ACK, or task correctness. No second
//! model request is made. Tool V2 begins after the parallel execution gate; the
//! configured relation reserves capacity before queueing. Nested Code Mode,
//! encrypted calls and ToolSearch
//! are excluded. No reasoning, media, raw hook result or secret-free extension
//! contributor contract is copied into this owner.

use std::collections::VecDeque;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use codex_protocol::models::FunctionCallOutputBody;
use codex_protocol::models::ResponseInputItem;
use serde::Serialize;
use tokio_util::sync::CancellationToken;

use crate::session::session::Session;
use crate::session::turn_context::TurnContext;
use crate::tools::context::ToolCallSource;
use crate::tools::context::ToolPayload;
use crate::tools::lifecycle::ToolDispatchAttemptId;
use crate::tools::lifecycle::ToolPolicyTerminalPhase;
use crate::tools::router::ToolCall;
use crate::visible_provider_capture::VisibleProviderCaptureV1;
use crate::visible_provider_capture::VisibleProviderSourceIdentity;

#[path = "provider_tool_capture.rs"]
mod provider;
pub use provider::ProviderBoundToolRecordV1;
pub(crate) use provider::ProviderToolController;
pub use provider::ProviderToolOutputV1;
pub use provider::ProviderToolTerminalV1;
pub(crate) use provider::ProviderToolTicket;

const MAX_RECORDS: usize = 32;
const MAX_TEXT_BYTES: usize = 64 * 1024;
const MAX_ID_BYTES: usize = 256;

/// Install explicitly through the existing thread ExtensionData. No default
/// thread installs this. Pending and completed share the slot cap. Each slot
/// retains at most three 64 KiB texts plus bounded identifiers; an explicitly
/// provider-bound slot can additionally retain one 64 KiB submitted-input
/// projection. Records taken by a caller are outside this owner's cap; this is
/// not a process RSS bound.
#[derive(Clone)]
pub struct ToolAttemptCaptureV1 {
    state: Arc<Mutex<OwnerState>>,
}

struct OwnerState {
    enabled: bool,
    generation: u64,
    capacity: usize,
    pending: usize,
    refused: u64,
    records: VecDeque<Arc<ToolAttemptRecordV1>>,
    provider_source: Option<VisibleProviderSourceIdentity>,
    bound_records: VecDeque<Arc<ProviderBoundToolRecordV1>>,
}

/// Actual observed stage, not an inference about external side effects.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum ToolHandlerObservationV1 {
    NotStarted,
    Started,
    Returned { success_for_logging: bool },
    ReturnedError,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub enum ToolAttemptTextV1 {
    NotObserved,
    Text { format: &'static str, text: String },
    Unsupported,
    TooLarge,
}

/// Private-constructor host observation. Serialized history cannot be decoded
/// into this live value. Arguments are host-dispatched plaintext, not proof of
/// human authorship or UI rendering. A constructed model input is not evidence
/// that a later model consumed it or that conversation persistence succeeded.
/// ToolName retains its actual name/namespace split; the legacy flattened name
/// is not a unique tool identity. Wire schema v2 records the structured value.
#[derive(Serialize)]
pub struct ToolAttemptRecordV1 {
    schema: &'static str,
    thread_id: String,
    turn_id: String,
    call_id: String,
    attempt_id: String,
    tool_name: codex_tools::ToolName,
    arguments: ToolAttemptTextV1,
    effective_arguments: ToolAttemptTextV1,
    handler: ToolHandlerObservationV1,
    model_input: ToolAttemptTextV1,
    model_input_success: Option<bool>,
    cancellation_observed: bool,
    terminal_phase_at_close: &'static str,
}

impl ToolAttemptRecordV1 {
    pub fn thread_id(&self) -> &str {
        &self.thread_id
    }
    pub fn turn_id(&self) -> &str {
        &self.turn_id
    }
    pub fn call_id(&self) -> &str {
        &self.call_id
    }
    pub fn attempt_id(&self) -> &str {
        &self.attempt_id
    }
    pub fn tool_name(&self) -> &codex_tools::ToolName {
        &self.tool_name
    }
    pub fn arguments(&self) -> &ToolAttemptTextV1 {
        &self.arguments
    }
    pub fn effective_arguments(&self) -> &ToolAttemptTextV1 {
        &self.effective_arguments
    }
    pub fn handler(&self) -> ToolHandlerObservationV1 {
        self.handler
    }
    pub fn model_input(&self) -> &ToolAttemptTextV1 {
        &self.model_input
    }
    pub fn model_input_success(&self) -> Option<bool> {
        self.model_input_success
    }
    pub fn cancellation_observed(&self) -> bool {
        self.cancellation_observed
    }
    pub fn terminal_phase_at_close(&self) -> &str {
        self.terminal_phase_at_close
    }
}

impl fmt::Debug for ToolAttemptCaptureV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ToolAttemptCaptureV1")
            .finish_non_exhaustive()
    }
}

impl ToolAttemptCaptureV1 {
    pub fn new(capacity: usize) -> Result<Self, &'static str> {
        if !(1..=MAX_RECORDS).contains(&capacity) {
            return Err("tool attempt capacity must be in 1..=32");
        }
        Ok(Self {
            state: Arc::new(Mutex::new(OwnerState {
                enabled: true,
                generation: 0,
                capacity,
                pending: 0,
                refused: 0,
                records: VecDeque::new(),
                provider_source: None,
                bound_records: VecDeque::new(),
            })),
        })
    }

    pub fn take(&self) -> Option<Arc<ToolAttemptRecordV1>> {
        self.state.lock().ok()?.records.pop_front()
    }

    /// Explicitly allow this tool owner to retain input snapshots from this
    /// exact visible owner. Both still need installation in the same thread.
    /// This is observation configuration, not Replay or training permission.
    /// Visible.stop prevents new source handoffs; it cannot erase a snapshot
    /// already admitted here. This owner's stop suppresses joined publication.
    pub fn new_with_provider_source(
        capacity: usize,
        source: &VisibleProviderCaptureV1,
    ) -> Result<Self, &'static str> {
        let owner = Self::new(capacity)?;
        owner
            .state
            .lock()
            .map_err(|_| "tool capture unavailable")?
            .provider_source = Some(source.tool_source_identity());
        Ok(owner)
    }

    /// The same slot budget covers queued tickets, executing tools, waits for
    /// the original provider terminal and both completed record queues.
    pub fn take_provider_bound(&self) -> Option<Arc<ProviderBoundToolRecordV1>> {
        self.state.lock().ok()?.bound_records.pop_front()
    }

    pub fn pending_count(&self) -> Option<usize> {
        Some(self.state.lock().ok()?.pending)
    }

    pub fn refusal_count(&self) -> Option<u64> {
        Some(self.state.lock().ok()?.refused)
    }

    /// Stop new capture and discard retained material. Already running tools
    /// keep their original lifecycle; their captures release slots on Drop and
    /// do not repopulate this stopped owner. Exported records cannot be erased.
    pub fn stop(&self) -> Result<(), &'static str> {
        let mut state = self.state.lock().map_err(|_| "tool capture unavailable")?;
        state.enabled = false;
        let discarded = (
            std::mem::take(&mut state.records),
            std::mem::take(&mut state.bound_records),
        );
        drop(state);
        drop(discarded);
        Ok(())
    }

    pub fn restart(&self) -> Result<(), &'static str> {
        let mut state = self.state.lock().map_err(|_| "tool capture unavailable")?;
        if state.enabled || state.pending != 0 {
            return Err("tool capture active or pending");
        }
        state.generation = state
            .generation
            .checked_add(/*rhs*/ 1)
            .ok_or("tool capture generation exhausted")?;
        state.enabled = true;
        Ok(())
    }

    // The only producer is the real router, with its original ToolCall and the
    // same dispatch attempt that the policy owner observes. No public setter.
    pub(crate) fn admit(
        session: &Session,
        turn: &TurnContext,
        call: &ToolCall,
        source: &ToolCallSource,
        attempt: &ToolDispatchAttemptId,
        cancellation: &CancellationToken,
    ) -> Option<PendingToolAttempt> {
        let owner = session.services.thread_extension_data.get::<Self>()?;
        let mut state = owner.state.lock().ok()?;
        if !state.enabled {
            return None;
        }
        let name_len =
            call.tool_name
                .name
                .len()
                .checked_add(call.tool_name.namespace.as_ref().map_or(
                    /*default*/ 0,
                    |name| name.len().saturating_add(/*rhs*/ 1),
                ));
        if state.pending + state.records.len() + state.bound_records.len() >= state.capacity
            || !matches!(source, ToolCallSource::Direct)
            || call.encrypted_function_args.is_some()
            || call.call_id.len() > MAX_ID_BYTES
            || turn.sub_id.len() > MAX_ID_BYTES
            || attempt.as_str().len() > MAX_ID_BYTES
            || name_len.is_none_or(|length| length > MAX_ID_BYTES)
            || !matches!(&call.payload, ToolPayload::Function { arguments } if arguments.len() <= MAX_TEXT_BYTES)
                && !matches!(&call.payload, ToolPayload::Custom { input } if input.len() <= MAX_TEXT_BYTES)
        {
            state.refused = state.refused.saturating_add(/*rhs*/ 1);
            return None;
        }
        let record = record_for_call(session, turn, call, attempt, payload_text(&call.payload));
        state.pending += 1;
        drop(state);
        Some(PendingToolAttempt {
            owner,
            record: Some(record),
            attempt: attempt.clone(),
            cancellation: cancellation.clone(),
            provider: None,
        })
    }
}

fn record_for_call(
    session: &Session,
    turn: &TurnContext,
    call: &ToolCall,
    attempt: &ToolDispatchAttemptId,
    arguments: ToolAttemptTextV1,
) -> ToolAttemptRecordV1 {
    ToolAttemptRecordV1 {
        schema: "hepta-host-plaintext-tool-attempt-material-v2",
        thread_id: session.thread_id.to_string(),
        turn_id: turn.sub_id.clone(),
        call_id: call.call_id.clone(),
        attempt_id: attempt.as_str().to_string(),
        tool_name: call.tool_name.clone(),
        arguments,
        effective_arguments: ToolAttemptTextV1::NotObserved,
        handler: ToolHandlerObservationV1::NotStarted,
        model_input: ToolAttemptTextV1::NotObserved,
        model_input_success: None,
        cancellation_observed: false,
        terminal_phase_at_close: "not_observed",
    }
}

fn payload_text(payload: &ToolPayload) -> ToolAttemptTextV1 {
    match payload {
        ToolPayload::Function { arguments } => text("function_arguments", arguments),
        ToolPayload::Custom { input } => text("custom_input", input),
        ToolPayload::ToolSearch { .. } => ToolAttemptTextV1::Unsupported,
    }
}

fn text(format: &'static str, value: &str) -> ToolAttemptTextV1 {
    if value.len() > MAX_TEXT_BYTES {
        ToolAttemptTextV1::TooLarge
    } else {
        ToolAttemptTextV1::Text {
            format,
            text: value.to_string(),
        }
    }
}

pub(crate) struct PendingToolAttempt {
    owner: Arc<ToolAttemptCaptureV1>,
    record: Option<ToolAttemptRecordV1>,
    attempt: ToolDispatchAttemptId,
    cancellation: CancellationToken,
    provider: Option<provider::ProviderToolGuard>,
}

impl PendingToolAttempt {
    pub(crate) fn handler_started(&mut self, payload: &ToolPayload) {
        if let Some(record) = &mut self.record {
            record.effective_arguments = payload_text(payload);
            record.handler = ToolHandlerObservationV1::Started;
        }
    }

    pub(crate) fn handler_returned(&mut self, success: Option<bool>) {
        if let Some(record) = &mut self.record {
            record.handler = match success {
                Some(success_for_logging) => ToolHandlerObservationV1::Returned {
                    success_for_logging,
                },
                None => ToolHandlerObservationV1::ReturnedError,
            };
        }
    }

    // Observe the actual conversion once, after PostToolUse. Do not call a
    // ToolOutput conversion a second time merely to manufacture evidence.
    pub(crate) fn model_input_constructed(&mut self, item: &ResponseInputItem) {
        let Some(record) = &mut self.record else {
            return;
        };
        record.model_input = match item {
            ResponseInputItem::FunctionCallOutput { call_id, output }
            | ResponseInputItem::CustomToolCallOutput {
                call_id, output, ..
            } if call_id == &record.call_id => {
                record.model_input_success = output.success;
                match &output.body {
                    FunctionCallOutputBody::Text(value) => text("model_input_text", value),
                    FunctionCallOutputBody::ContentItems(_) => ToolAttemptTextV1::Unsupported,
                }
            }
            _ => ToolAttemptTextV1::Unsupported,
        };
    }
}

impl Drop for PendingToolAttempt {
    fn drop(&mut self) {
        let Some(mut record) = self.record.take() else {
            return;
        };
        record.cancellation_observed = self.cancellation.is_cancelled();
        record.terminal_phase_at_close = if !self.attempt.policy_is_active() {
            "not_registered"
        } else {
            match self.attempt.policy_terminal_phase() {
                ToolPolicyTerminalPhase::Open => "open",
                ToolPolicyTerminalPhase::CancellationClaimed => "cancellation_claimed",
                ToolPolicyTerminalPhase::PreHandlerWriting => "pre_handler_writing",
                ToolPolicyTerminalPhase::PreHandlerCommitted => "pre_handler_committed",
                ToolPolicyTerminalPhase::PreHandlerUnconfirmed => "pre_handler_unconfirmed",
                ToolPolicyTerminalPhase::HandlerWriting => "handler_writing",
                ToolPolicyTerminalPhase::HandlerCommitted => "handler_committed",
                ToolPolicyTerminalPhase::HandlerUnconfirmed => "handler_unconfirmed",
            }
        };
        if let Some(provider) = self.provider.take() {
            provider.close(record);
            return;
        }
        if let Ok(mut state) = self.owner.state.lock() {
            state.pending -= 1;
            if state.enabled {
                state.records.push_back(Arc::new(record));
            }
        }
    }
}
