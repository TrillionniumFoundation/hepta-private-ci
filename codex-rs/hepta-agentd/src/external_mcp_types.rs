//! Local external-source capture inputs and non-authorizing observations.
use std::fmt;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::{AgentId, GovernanceMode};
use codex_hepta_types::{AuthorityPosture, Digest32};

/// A source host explicitly declares these public tool fields collectible.
/// `governed_tool_name` is the exact original owner's name, not an inferred
/// row, stripped namespace, effect permit, or permission to retain credentials.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExternalMcpPublicToolV1 {
    pub server: String,
    pub tool: String,
    pub governed_tool_name: String,
}

/// Opt-in source-host scope. The caller already owns the ordinary external
/// client and its permissions; this profile grants no new execution authority.
pub struct ExternalMcpCaptureProfileV1 {
    pub owner: AgentId,
    pub namespace: Digest32,
    pub public_tools: Vec<ExternalMcpPublicToolV1>,
    pub maximum_events: usize,
    pub maximum_payload_bytes: usize,
    /// Result acceptance bound, not a promise to cancel or undo the user turn.
    pub timeout: Duration,
}

/// Work attempted by this capture adapter. Model/tool work and transport
/// charges are not measured here, so these counters are not a PoUW total.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct ExternalMcpCaptureAttemptV1 {
    pub turn_start_attempts: u64,
    pub request_bytes: u64,
    pub events_read: u64,
    pub mcp_events: u64,
    pub public_bytes: u64,
    pub receipt_reads: u64,
    pub elapsed_micros: u64,
}

/// A failed observation can follow an already executing/completed user turn.
/// It is never safe-to-retry evidence or proof that an effect did not happen.
pub struct ExternalMcpCaptureErrorV1 {
    pub(super) reason: &'static str,
    pub(super) attempt: ExternalMcpCaptureAttemptV1,
    pub(super) turn_id: Option<String>,
    // Returned to the original client owner, never serialized into the source.
    pub(super) pending_event: Option<codex_app_server_client::RemoteAppServerObservedEvent>,
}
impl ExternalMcpCaptureErrorV1 {
    pub fn reason(&self) -> &'static str { self.reason }
    pub fn attempt(&self) -> &ExternalMcpCaptureAttemptV1 { &self.attempt }
    pub fn observed_turn_id(&self) -> Option<&str> { self.turn_id.as_deref() }
    pub fn take_pending_event(&mut self) -> Option<codex_app_server_client::RemoteAppServerObservedEvent> {
        self.pending_event.take()
    }
}
impl fmt::Debug for ExternalMcpCaptureErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ExternalMcpCaptureErrorV1").field("reason", &self.reason)
            .field("attempt", &self.attempt).field("turn_id", &self.turn_id)
            .field("pending_client_event", &self.pending_event.is_some()).finish()
    }
}
impl fmt::Display for ExternalMcpCaptureErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str(self.reason) }
}
impl std::error::Error for ExternalMcpCaptureErrorV1 {}

/// Created only after one original external request, its complete delivered
/// MCP lifecycle and the same local effect owner's receipt have been read.
/// No Deserialize or caller DTO constructor; Memory rights are still separate.
#[derive(Clone)]
pub struct ExternalObservedMcpTurnV1 {
    pub(super) owner: AgentId,
    pub(super) namespace: Digest32,
    pub(super) request_id: String,
    pub(super) thread_id: String,
    pub(super) turn_id: String,
    pub(super) server_version: String,
    pub(super) model: String,
    pub(super) provider: String,
    pub(super) server: String,
    pub(super) tool: String,
    pub(super) request: Arc<[u8]>,
    pub(super) projection: Arc<[u8]>,
    pub(super) receipt: Arc<[u8]>,
    pub(super) receipt_sequence: i64,
    pub(super) governance_mode: GovernanceMode,
    pub(super) digest: Digest32,
    pub(super) attempt: ExternalMcpCaptureAttemptV1,
}
impl ExternalObservedMcpTurnV1 {
    pub fn owner(&self) -> &AgentId { &self.owner }
    pub fn namespace(&self) -> Digest32 { self.namespace }
    pub fn request_id(&self) -> &str { &self.request_id }
    pub fn thread_id(&self) -> &str { &self.thread_id }
    pub fn turn_id(&self) -> &str { &self.turn_id }
    pub fn server_version(&self) -> &str { &self.server_version }
    /// Original server-reported thread metadata, not a weight attestation.
    pub fn model(&self) -> &str { &self.model }
    pub fn provider(&self) -> &str { &self.provider }
    pub fn server(&self) -> &str { &self.server }
    pub fn tool(&self) -> &str { &self.tool }
    pub fn request_payload(&self) -> &[u8] { &self.request }
    pub fn public_projection(&self) -> &[u8] { &self.projection }
    pub fn effect_receipt_payload(&self) -> &[u8] { &self.receipt }
    pub fn receipt_sequence(&self) -> i64 { self.receipt_sequence }
    pub fn governance_mode(&self) -> GovernanceMode { self.governance_mode }
    pub fn digest(&self) -> Digest32 { self.digest }
    pub fn attempt(&self) -> &ExternalMcpCaptureAttemptV1 { &self.attempt }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}
impl fmt::Debug for ExternalObservedMcpTurnV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ExternalObservedMcpTurnV1").field("digest", &self.digest)
            .field("governance_mode", &self.governance_mode)
            .field("attempt", &self.attempt).finish_non_exhaustive()
    }
}
