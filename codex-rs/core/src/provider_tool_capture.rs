//! Same-channel provenance for one actual HTTP provider output and tool call.
//! The two terminal observations are independent. Nothing here grants use,
//! asserts answer correctness, or repairs an unknown external operation.

use std::io::Write;

use codex_api::ResponseEvent;
use codex_protocol::models::ResponseItem;
use codex_tools::ToolName;
use sha2::Digest;
use sha2::Sha256;

use super::*;
use crate::visible_provider_capture::PendingVisibleAttempt;
use crate::visible_provider_capture::ProviderToolInputV1;

#[path = "provider_tool_slot.rs"]
mod slot;
pub(crate) use slot::ProviderToolGuard;
use slot::ProviderToolSlot;
pub(crate) use slot::ProviderToolTicket;

/// Dispatch-visible projection only. Internal message metadata, reasoning and
/// encrypted arguments are excluded. Original arguments live once in `tool`.
#[derive(Serialize)]
pub struct ProviderToolOutputV1 {
    item_id: String,
    call_id: String,
    raw_tool_name: ToolName,
    kind: &'static str,
    custom_status: Option<String>,
    event_ordinal: u64,
}

impl ProviderToolOutputV1 {
    pub fn item_id(&self) -> &str {
        &self.item_id
    }
    pub fn call_id(&self) -> &str {
        &self.call_id
    }
    pub fn raw_tool_name(&self) -> &ToolName {
        &self.raw_tool_name
    }
    pub fn kind(&self) -> &'static str {
        self.kind
    }
    pub fn custom_status(&self) -> Option<&str> {
        self.custom_status.as_deref()
    }
    pub fn event_ordinal(&self) -> u64 {
        self.event_ordinal
    }
}

/// A false ACK flag means no successful ACK was observed at this cut, not that
/// the provider did not execute. Completion may precede consumer cancellation.
#[derive(Clone, Serialize)]
pub struct ProviderToolTerminalV1 {
    observed_terminal: &'static str,
    response_id: Option<String>,
    end_turn: Option<bool>,
    lease_terminal_acknowledged: bool,
    observer_terminal_succeeded: bool,
    consumer_cancelled_at_cut: bool,
    no_related_late_or_duplicate_observed: bool,
}

impl ProviderToolTerminalV1 {
    pub fn observed_terminal(&self) -> &'static str {
        self.observed_terminal
    }
    pub fn response_id(&self) -> Option<&str> {
        self.response_id.as_deref()
    }
    pub fn end_turn(&self) -> Option<bool> {
        self.end_turn
    }
    pub fn lease_terminal_acknowledged(&self) -> bool {
        self.lease_terminal_acknowledged
    }
    pub fn observer_terminal_succeeded(&self) -> bool {
        self.observer_terminal_succeeded
    }
    pub fn consumer_cancelled_at_cut(&self) -> bool {
        self.consumer_cancelled_at_cut
    }
    pub fn no_related_late_or_duplicate_observed(&self) -> bool {
        self.no_related_late_or_duplicate_observed
    }
    /// This confirms only the provider-side observation profile. It does not
    /// assert tool success, a later model consuming the result, or current use.
    pub fn completion_confirmed(&self) -> bool {
        self.observed_terminal == "completed"
            && self.response_id.is_some()
            && self.lease_terminal_acknowledged
            && self.observer_terminal_succeeded
            && !self.consumer_cancelled_at_cut
            && self.no_related_late_or_duplicate_observed
    }
}

/// Private live constructor, historical serialization only. The nested Tool V2
/// record retains its original schema and meaning; this is a distinct relation.
#[derive(Serialize)]
pub struct ProviderBoundToolRecordV1 {
    schema: &'static str,
    relation_sha256: String,
    input: ProviderToolInputV1,
    output: ProviderToolOutputV1,
    provider_terminal: ProviderToolTerminalV1,
    tool: ToolAttemptRecordV1,
}

impl ProviderBoundToolRecordV1 {
    pub fn relation_sha256(&self) -> &str {
        &self.relation_sha256
    }
    pub fn input(&self) -> &ProviderToolInputV1 {
        &self.input
    }
    pub fn output(&self) -> &ProviderToolOutputV1 {
        &self.output
    }
    pub fn provider_terminal(&self) -> &ProviderToolTerminalV1 {
        &self.provider_terminal
    }
    pub fn tool(&self) -> &ToolAttemptRecordV1 {
        &self.tool
    }

    fn new(
        input: ProviderToolInputV1,
        output: ProviderToolOutputV1,
        provider_terminal: ProviderToolTerminalV1,
        tool: ToolAttemptRecordV1,
    ) -> Option<Self> {
        // Stream the bounded typed projection into the digest, without a second
        // full JSON allocation. This digest is an identity, not a capability.
        let mut digest = DigestWriter(Sha256::new());
        digest.0.update(b"hepta:host-provider-tool-binding:v1\0");
        serde_json::to_writer(&mut digest, &(&input, &output, &provider_terminal, &tool)).ok()?;
        Some(Self {
            schema: "hepta-host-provider-tool-binding-v1",
            relation_sha256: format!("{:x}", digest.0.finalize()),
            input,
            output,
            provider_terminal,
            tool,
        })
    }
}

struct DigestWriter(Sha256);
impl Write for DigestWriter {
    fn write(&mut self, buffer: &[u8]) -> std::io::Result<usize> {
        self.0.update(buffer);
        Ok(buffer.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

/// Owned only by the real mapper. Slots never point back to this controller.
/// The registration list is bounded even when queued tickets are rejected and
/// free their original owner slot before this response finishes.
pub(crate) struct ProviderToolController {
    owner: Arc<ToolAttemptCaptureV1>,
    owner_generation: u64,
    source: Arc<PendingVisibleAttempt>,
    source_identity: VisibleProviderSourceIdentity,
    slots: Vec<Arc<ProviderToolSlot>>,
    completed_ids: Vec<(Option<String>, Option<String>)>,
    ordinal: u64,
    terminal: ProviderToolTerminalV1,
    consumer_dropped: CancellationToken,
    sealed: bool,
}

impl ProviderToolController {
    pub(crate) fn new(
        owner: Arc<ToolAttemptCaptureV1>,
        source: Arc<PendingVisibleAttempt>,
        consumer_dropped: CancellationToken,
    ) -> Option<Self> {
        let (owner_generation, source_identity) = {
            let state = owner.state.lock().ok()?;
            if !state.enabled {
                return None;
            }
            (state.generation, state.provider_source.clone()?)
        };
        Some(Self {
            owner,
            owner_generation,
            source,
            source_identity,
            slots: Vec::new(),
            completed_ids: Vec::new(),
            ordinal: 0,
            terminal: ProviderToolTerminalV1 {
                observed_terminal: "unknown",
                response_id: None,
                end_turn: None,
                lease_terminal_acknowledged: false,
                observer_terminal_succeeded: false,
                consumer_cancelled_at_cut: false,
                no_related_late_or_duplicate_observed: true,
            },
            consumer_dropped,
            sealed: false,
        })
    }

    // Run on the original event, before Session can synthesize a missing ID.
    // The original event and this non-clone ticket then move in one envelope.
    pub(crate) fn observe_event(&mut self, event: &ResponseEvent) -> Option<ProviderToolTicket> {
        if self.sealed {
            return None;
        }
        let Some(ordinal) = self.ordinal.checked_add(/*rhs*/ 1) else {
            self.terminal.no_related_late_or_duplicate_observed = false;
            return None;
        };
        self.ordinal = ordinal;
        match event {
            ResponseEvent::OutputItemAdded(item) | ResponseEvent::OutputItemDone(item) => {
                let item_id = item.id().map(codex_protocol::ResponseItemId::as_str);
                let call_id = match item {
                    ResponseItem::FunctionCall { call_id, .. }
                    | ResponseItem::CustomToolCall { call_id, .. } => Some(call_id.as_str()),
                    _ => None,
                };
                if self.completed_ids.iter().any(|(seen_item, seen_call)| {
                    item_id.is_some_and(|id| Some(id) == seen_item.as_deref())
                        || call_id.is_some_and(|id| Some(id) == seen_call.as_deref())
                }) {
                    self.terminal.no_related_late_or_duplicate_observed = false;
                }
            }
            ResponseEvent::ToolCallInputDelta {
                item_id, call_id, ..
            } => {
                if self.completed_ids.iter().any(|(seen_item, seen_call)| {
                    Some(item_id.as_str()) == seen_item.as_deref()
                        || call_id
                            .as_deref()
                            .is_some_and(|id| Some(id) == seen_call.as_deref())
                }) {
                    self.terminal.no_related_late_or_duplicate_observed = false;
                }
            }
            ResponseEvent::Completed {
                response_id,
                end_turn,
                ..
            } => {
                self.terminal.observed_terminal = "completed";
                self.terminal.response_id = bounded_id(response_id).map(str::to_owned);
                self.terminal.end_turn = *end_turn;
            }
            _ => {}
        }
        let ResponseEvent::OutputItemDone(item) = event else {
            return None;
        };
        if !self.terminal.no_related_late_or_duplicate_observed {
            return None;
        }
        let item_id = item.id().and_then(|id| bounded_id(id.as_str()));
        let call_id = match item {
            ResponseItem::FunctionCall { call_id, .. }
            | ResponseItem::CustomToolCall { call_id, .. } => bounded_id(call_id),
            _ => None,
        };
        if item_id.is_none() && call_id.is_none() {
            return None;
        }
        if self.completed_ids.len() == MAX_RECORDS {
            self.terminal.no_related_late_or_duplicate_observed = false;
            return None;
        }
        // Remember bounded opaque identities even when this item itself cannot
        // carry a ticket (for example a missing raw ID or oversized arguments).
        // Otherwise a later supported item could reuse its observed call ID.
        // No non-tool content or internal metadata is copied by this check.
        self.completed_ids
            .push((item_id.map(str::to_owned), call_id.map(str::to_owned)));
        let raw = RawTool::read(item)?;
        let slot = ProviderToolSlot::reserve(Arc::clone(&self.owner), self.owner_generation)?;
        // Reservation already counts queue retention; refusal drops it without
        // affecting provider dispatch or manufacturing any tool observation.
        let input = self.source.input_for_tool(&self.source_identity)?;
        slot.install(input, raw.output(ordinal), raw.arguments.to_owned());
        self.slots.push(Arc::clone(&slot));
        Some(ProviderToolTicket::new(slot))
    }

    pub(crate) fn observed_terminal(&mut self, kind: &'static str) {
        self.terminal.observed_terminal = kind;
    }
    pub(crate) fn lease_acknowledged(&mut self, acknowledged: bool) {
        self.terminal.lease_terminal_acknowledged = acknowledged;
    }
    pub(crate) fn observer_succeeded(&mut self) {
        self.terminal.observer_terminal_succeeded = true;
    }
    pub(crate) fn seal(&mut self) {
        if self.sealed {
            return;
        }
        self.sealed = true;
        self.terminal.consumer_cancelled_at_cut = self.consumer_dropped.is_cancelled();
        for slot in self.slots.drain(..) {
            slot.provider_closed(self.terminal.clone());
        }
    }
}

impl Drop for ProviderToolController {
    fn drop(&mut self) {
        self.seal();
    }
}

fn bounded_id(value: &str) -> Option<&str> {
    (!value.is_empty() && value.len() <= MAX_ID_BYTES).then_some(value)
}

struct RawTool<'a> {
    item_id: &'a str,
    call_id: &'a str,
    name: &'a str,
    namespace: Option<&'a str>,
    kind: &'static str,
    status: Option<&'a str>,
    arguments: &'a str,
}

impl<'a> RawTool<'a> {
    fn read(item: &'a ResponseItem) -> Option<Self> {
        let item_id = bounded_id(item.id()?.as_str())?;
        let (call_id, name, namespace, kind, status, arguments) = match item {
            ResponseItem::FunctionCall {
                call_id,
                name,
                namespace,
                arguments,
                encrypted_function_args: None,
                ..
            } => (
                call_id.as_str(),
                name.as_str(),
                namespace.as_deref(),
                "function_arguments",
                None,
                arguments.as_str(),
            ),
            ResponseItem::CustomToolCall {
                call_id,
                name,
                namespace,
                input,
                status,
                ..
            } => (
                call_id.as_str(),
                name.as_str(),
                namespace.as_deref(),
                "custom_input",
                status.as_deref(),
                input.as_str(),
            ),
            _ => return None,
        };
        bounded_id(call_id)?;
        bounded_id(name)?;
        if namespace.is_some_and(|value| value.len() > MAX_ID_BYTES)
            || name
                .len()
                .checked_add(namespace.map_or(/*default*/ 0, |value| value.len() + 1))?
                > MAX_ID_BYTES
            || status.is_some_and(|value| value.len() > MAX_ID_BYTES)
            || arguments.len() > MAX_TEXT_BYTES
        {
            return None;
        }
        Some(Self {
            item_id,
            call_id,
            name,
            namespace,
            kind,
            status,
            arguments,
        })
    }

    fn output(&self, event_ordinal: u64) -> ProviderToolOutputV1 {
        ProviderToolOutputV1 {
            item_id: self.item_id.to_owned(),
            call_id: self.call_id.to_owned(),
            raw_tool_name: ToolName::new(self.namespace.map(str::to_owned), self.name.to_owned()),
            kind: self.kind,
            custom_status: self.status.map(str::to_owned),
            event_ordinal,
        }
    }
}
