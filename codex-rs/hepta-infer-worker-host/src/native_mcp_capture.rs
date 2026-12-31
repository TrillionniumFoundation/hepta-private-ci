//! Optional visible MCP observations in the existing native turn event spine.
//! The context profile is the original TurnStart request, not the complete
//! evolving state before each tool call. Actions and outcomes are never features.

use std::sync::Arc;

use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::ObservedMcpPairingV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::CodexTurnBinding;
use super::Result;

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

pub(super) struct PendingMcpCapture {
    scope: NativeMcpCaptureScopeV1,
    paired: Option<ObservedMcpPairingV1>,
}

impl PendingMcpCapture {
    // Original owner calls this before the same authorized TurnStart send.
    pub(super) fn freeze_request(
        scope: NativeMcpCaptureScopeV1,
        intent: &CodexOperationIntent,
        payload: &[u8],
    ) -> Self {
        Self {
            scope,
            paired: ObservedMcpPairingV1::freeze_request(
                scope.maximum_calls_per_turn,
                scope.maximum_pending_payload_bytes,
                intent,
                payload,
            )
            .ok(),
        }
    }

    // Observation failures discard this sidecar, never change an authorized run.
    pub(super) fn observe(
        &mut self,
        binding: &CodexTurnBinding,
        event: &RemoteAppServerObservedEvent,
    ) {
        if let Some(paired) = &mut self.paired
            && paired
                .observe(&binding.intent, &binding.turn_id, event)
                .is_err()
        {
            self.paired = None;
        }
    }

    // Publication remains at the original owner's post-settlement call site.
    pub(super) fn finish(
        self,
        parent_turn_digest: Digest32,
        remaining: usize,
    ) -> Result<NativeObservedMcpTurnV1> {
        let paired = self
            .paired
            .ok_or("native MCP incomplete or refused capture")?
            .finish(remaining.min(self.scope.maximum_pending_payload_bytes))?;
        let context_digest = paired.context_digest();
        let call_count = paired.call_count();
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-mcp.v1",
            parent_turn_digest.as_array(),
            context_digest.as_array(),
            Digest32::of_bytes(paired.payload()).as_array(),
        ]);
        Ok(NativeObservedMcpTurnV1 {
            parent_turn_digest,
            request_context_digest: context_digest,
            call_count,
            payload: Arc::from(paired.into_payload().into_boxed_slice()),
            digest,
        })
    }
}
