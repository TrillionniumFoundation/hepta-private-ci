//! Explicit, bounded, owner-admitted public MCP notification projection.
//!
//! Only the live Native driver supplies opaque observed events. Source/Memory
//! admission and each later Replay grant remain external, mandatory boundaries.
//! This is not raw MCP wire fidelity, credential discovery, task success,
//! teacher truth, a tool-use permit or a training/adoption grant. Arbitrary
//! public argument/content text is not automatically classified for secrets.

use std::collections::BTreeMap;
use std::fmt;
use std::io::Write;
use std::sync::Arc;

use codex_app_server_client::{AppServerEvent, RemoteAppServerObservedEvent};
use codex_app_server_protocol::McpToolCallStatus;
use codex_hepta_codex_adapter::{adapt_observed_event, request_digest};
use codex_hepta_types::{AuthorityPosture, Digest32};

use super::CodexTurnBinding;

#[path = "native_mcp_projection_wire.rs"]
mod wire;
use wire::{RecordedNotification, Stage, VisibleNotification};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NativeMcpProjectionCapacityV1 {
    pub maximum_events: usize,
    pub maximum_calls: usize,
    pub maximum_payload_bytes: usize,
}
impl NativeMcpProjectionCapacityV1 {
    pub(super) fn validate(self) -> Result<Self, NativeMcpProjectionErrorV1> {
        if !(1..=256).contains(&self.maximum_events)
            || !(1..=64).contains(&self.maximum_calls)
            || !(256..=64 * 1024).contains(&self.maximum_payload_bytes)
        {
            return Err(NativeMcpProjectionErrorV1::InvalidCapacity);
        }
        Ok(self)
    }
}

/// A reason for refusing the whole optional projection; no partial trace is
/// silently promoted to a complete observation or training sample.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeMcpProjectionErrorV1 {
    InvalidCapacity,
    Capacity,
    TransportBinding,
    InvalidIdentity,
    InvalidLifecycle,
    DuplicateCallEvent,
    MissingStart,
    ChangedCall,
    MissingCompletion,
    Encoding,
}
impl fmt::Display for NativeMcpProjectionErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for NativeMcpProjectionErrorV1 {}

/// No public constructor/deserializer. Bytes are an explicit projection of the
/// actual public stream. Only typed result _meta, each content object's top-level
/// _meta and app-context/item hint fields are omitted; arbitrary business JSON,
/// public strings and the separate legacy terminal are not recursively redacted.
/// These bytes cannot establish full upstream fidelity or rewritten arguments.
#[derive(Clone)]
pub struct NativeMcpProjectionV1 {
    payload: Arc<[u8]>,
    digest: Digest32,
    events: usize,
    calls: usize,
    failed_calls: usize,
}
impl NativeMcpProjectionV1 {
    pub fn payload(&self) -> &[u8] { &self.payload }
    pub fn digest(&self) -> Digest32 { self.digest }
    pub fn event_count(&self) -> usize { self.events }
    pub fn call_count(&self) -> usize { self.calls }
    pub fn failed_call_count(&self) -> usize { self.failed_calls }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}
impl fmt::Debug for NativeMcpProjectionV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("NativeMcpProjectionV1").field("digest", &self.digest)
            .field("events", &self.events).field("calls", &self.calls)
            .field("failed_calls", &self.failed_calls).finish_non_exhaustive()
    }
}

struct CallState { identity: Digest32, completed: bool }

pub(super) struct PendingMcpProjection {
    capacity: NativeMcpProjectionCapacityV1,
    request_digest: Digest32,
    turn_id: String,
    payload: BoundedBytes,
    calls: BTreeMap<String, CallState>,
    events: usize,
    failed_calls: usize,
    refusal: Option<NativeMcpProjectionErrorV1>,
}
impl PendingMcpProjection {
    pub(super) fn new(capacity: NativeMcpProjectionCapacityV1, binding: &CodexTurnBinding) -> Self {
        let mut payload = BoundedBytes::new(capacity.maximum_payload_bytes);
        let header = br#"{"schema":"hepta.native.authorized-public-mcp-projection.v1","coverage":"app-server-public-notification-projection","excluded_result_fields":["_meta"],"excluded_content_block_fields":["_meta"],"excluded_item_fields":["appContext","mcpAppResourceUri","pluginId","readOnlyHint"],"selected_notification_kinds":["item/started","item/completed","item/mcpToolCall/progress"],"events":["#;
        let refusal = payload.write_all(header).err().map(|_| NativeMcpProjectionErrorV1::Capacity);
        Self { capacity, request_digest: request_digest(&binding.intent),
            turn_id: binding.turn_id.as_str().to_string(), payload, calls: BTreeMap::new(),
            events: 0, failed_calls: 0, refusal }
    }

    pub(super) fn observe(&mut self, binding: &CodexTurnBinding, observed: &RemoteAppServerObservedEvent) {
        if self.refusal.is_some() { return; }
        if let Err(reason) = self.observe_checked(binding, observed) {
            self.refusal = Some(reason);
            self.payload.bytes.clear();
            self.calls.clear();
        }
    }

    fn observe_checked(&mut self, binding: &CodexTurnBinding, observed: &RemoteAppServerObservedEvent)
        -> Result<(), NativeMcpProjectionErrorV1>
    {
        use NativeMcpProjectionErrorV1 as E;
        let AppServerEvent::ServerNotification(notification) = observed.event() else { return Ok(()); };
        let Some(value) = VisibleNotification::select(notification) else { return Ok(()); };
        if value.thread_id != binding.intent.thread_id.as_str()
            || value.turn_id != binding.turn_id.as_str()
        { return Ok(()); }
        self.require_binding(binding)?;
        // The existing adapter validates the private connection/version/home
        // provenance even when this nonterminal notification returns None.
        adapt_observed_event(&binding.intent, &binding.turn_id, observed)
            .map_err(|_| E::TransportBinding)?;
        if self.events >= self.capacity.maximum_events { return Err(E::Capacity); }
        let mut identity = None;
        let call_id = if let Some(item) = &value.item {
            for part in [item.id, item.server, item.tool] {
                if part.is_empty() || part.len() > 256 || part.bytes().any(|byte| byte.is_ascii_control()) {
                    return Err(E::InvalidIdentity);
                }
            }
            let mut encoded = BoundedBytes::new(self.capacity.maximum_payload_bytes);
            serde_json::to_writer(&mut encoded, &(item.server, item.tool, item.arguments))
                .map_err(|_| encoded.error())?;
            identity = Some(Digest32::of_bytes(&encoded.bytes));
            item.id
        } else { value.item_id.ok_or(E::InvalidIdentity)? };
        match value.stage {
            Stage::Started => {
                if !value.item.as_ref().is_some_and(wire::VisibleItem::valid_started) { return Err(E::InvalidLifecycle); }
                if self.calls.contains_key(call_id) { return Err(E::DuplicateCallEvent); }
                if self.calls.len() >= self.capacity.maximum_calls { return Err(E::Capacity); }
            }
            Stage::Completed => {
                if !value.item.as_ref().is_some_and(wire::VisibleItem::valid_completed) { return Err(E::InvalidLifecycle); }
                let previous = self.calls.get(call_id).ok_or(E::MissingStart)?;
                if previous.completed { return Err(E::DuplicateCallEvent); }
                if Some(previous.identity) != identity { return Err(E::ChangedCall); }
            }
            Stage::Progress => {
                if self.calls.get(call_id).is_none_or(|call| call.completed) { return Err(E::InvalidLifecycle); }
            }
        }
        if self.events != 0 { self.payload.write_all(b",").map_err(|_| E::Capacity)?; }
        serde_json::to_writer(&mut self.payload, &RecordedNotification { ordinal: self.events, notification: &value })
            .map_err(|_| self.payload.error())?;
        match value.stage {
            Stage::Started => {
                self.calls.insert(call_id.to_string(), CallState {
                    identity: identity.ok_or(E::InvalidIdentity)?, completed: false,
                });
            }
            Stage::Completed => {
                self.calls.get_mut(call_id).ok_or(E::MissingStart)?.completed = true;
                if value.item.as_ref().is_some_and(|item| *item.status == McpToolCallStatus::Failed) {
                    self.failed_calls += 1;
                }
            }
            Stage::Progress => {}
        }
        self.events += 1;
        Ok(())
    }

    fn require_binding(&self, binding: &CodexTurnBinding) -> Result<(), NativeMcpProjectionErrorV1> {
        if self.request_digest != request_digest(&binding.intent) || self.turn_id != binding.turn_id.as_str() {
            return Err(NativeMcpProjectionErrorV1::TransportBinding);
        }
        Ok(())
    }

    pub(super) fn finish(mut self, binding: &CodexTurnBinding)
        -> Result<NativeMcpProjectionV1, NativeMcpProjectionErrorV1>
    {
        self.require_binding(binding)?;
        if let Some(reason) = self.refusal { return Err(reason); }
        if self.calls.values().any(|call| !call.completed) { return Err(NativeMcpProjectionErrorV1::MissingCompletion); }
        self.payload.write_all(b"]}").map_err(|_| NativeMcpProjectionErrorV1::Capacity)?;
        let digest = Digest32::of_parts(&[b"hepta.native.public-mcp-projection.v1",
            self.request_digest.as_array(), self.turn_id.as_bytes(), &self.payload.bytes]);
        Ok(NativeMcpProjectionV1 {
            payload: Arc::from(self.payload.bytes.into_boxed_slice()), digest,
            events: self.events, calls: self.calls.len(), failed_calls: self.failed_calls,
        })
    }
}

struct BoundedBytes { bytes: Vec<u8>, maximum: usize, exceeded: bool }
impl BoundedBytes {
    fn new(maximum: usize) -> Self { Self { bytes: Vec::new(), maximum, exceeded: false } }
    fn error(&self) -> NativeMcpProjectionErrorV1 {
        if self.exceeded { NativeMcpProjectionErrorV1::Capacity } else { NativeMcpProjectionErrorV1::Encoding }
    }
}
impl Write for BoundedBytes {
    fn write(&mut self, value: &[u8]) -> std::io::Result<usize> {
        if value.len() > self.maximum.saturating_sub(self.bytes.len()) {
            self.exceeded = true;
            return Err(std::io::Error::other("public MCP projection capacity"));
        }
        self.bytes.extend_from_slice(value);
        Ok(value.len())
    }
    fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
}
