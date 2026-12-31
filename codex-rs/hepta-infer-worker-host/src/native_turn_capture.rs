//! Optional observations of this worker's actual ephemeral App Server turns.
//! Completed transport observations are not teacher correctness, training
//! consent, complete token/tool traces, pinned provider weights or current grants.
//! An explicit public MCP projection is bounded separately; it is not a full
//! upstream or secret-classified transcript. Only the live run path can create
//! these process-local values; replayed journal
//! JSON cannot. The owner must separately authorize every later sharing/use.

use std::collections::BTreeMap;
use std::io::Write;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_types::AuthorityPosture;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::ServerNotification;
use codex_hepta_codex_adapter::AdapterStatus;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;

use super::CodexTurnBinding;
use super::mcp_projection::{NativeMcpProjectionCapacityV1, NativeMcpProjectionErrorV1, NativeMcpProjectionV1, PendingMcpProjection};
use super::NativeRunOutput;
use super::NativeWorkerConfig;
use super::Result;

const MAX_RECORD_BYTES: usize = 2 * 1024 * 1024;

#[derive(Clone, Copy, Debug)]
pub struct NativeTurnCaptureCapacityV1 {
    pub maximum_records: usize,
    /// Retained serialized payload bytes, not RSS or caller-held Arc clones.
    /// Metadata is bounded separately by record count and native identity limits.
    pub maximum_payload_bytes: usize,
}

/// Private construction preserves provenance from the ordinary physical call.
#[derive(Clone, Debug)]
pub struct NativeObservedTurnV1 {
    owner: AgentId,
    generation: u64,
    binding: CodexOperationIntent,
    request_payload: Arc<[u8]>,
    terminal_payload: Arc<[u8]>,
    output_payload: Arc<[u8]>,
    mcp_projection: Option<NativeMcpProjectionV1>,
    digest: Digest32,
}

impl NativeObservedTurnV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn binding(&self) -> &CodexOperationIntent {
        &self.binding
    }
    /// Exact serialized TurnStartParams frozen before the real authorized send.
    /// This includes additional context; it is not the framed JSON-RPC envelope.
    pub fn request_payload(&self) -> &[u8] {
        &self.request_payload
    }
    /// Serialized typed TurnCompletedNotification from the actual connection.
    /// This does not assert that the terminal DTO contains every earlier delta.
    pub fn terminal_payload(&self) -> &[u8] {
        &self.terminal_payload
    }
    /// Full durably settled NativeRunOutput, including actual accumulated text.
    pub fn output_payload(&self) -> &[u8] {
        &self.output_payload
    }
    /// Explicit public MCP notification projection, if this capture mode was enabled.
    /// Its bytes are not a source/use permission or a full MCP wire transcript.
    pub fn mcp_projection(&self) -> Option<&NativeMcpProjectionV1> { self.mcp_projection.as_ref() }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    fn bytes(&self) -> usize {
        self.request_payload.len() + self.terminal_payload.len() + self.output_payload.len()
            + self.mcp_projection.as_ref().map_or(/*default*/ 0, |value| value.payload().len())
    }
}

/// Holding this explicit owner permits reading its local observations. No
/// ordinary CLI default, network lookup, wire constructor or Replay grant is added.
/// Full capacity refuses capture without changing the authorized model result.
pub struct NativeTurnObservationOwnerV1 {
    agent_id: AgentId,
    generation: u64,
    model: String,
    capacity: NativeTurnCaptureCapacityV1,
    mcp_projection_capacity: Option<NativeMcpProjectionCapacityV1>,
    state: Mutex<CapturedTurns>,
}

#[derive(Default)]
struct CapturedTurns {
    rows: BTreeMap<String, NativeObservedTurnV1>,
    bytes: usize,
    capacity_refusals: u64,
    projection_refusals: u64,
    last_projection_refusal: Option<(String, NativeMcpProjectionErrorV1)>,
}

/// Retains the existing request/terminal until durable settle. Legacy terminal
/// serialization waits for that commit. Explicit MCP mode collects a separately
/// bounded public projection during the physical run and publishes only after
/// settlement; its per-active-run storage is not the retained-owner byte budget.
pub(super) struct PendingNativeTurn {
    pub(super) payload: Vec<u8>,
    pub(super) binding: CodexTurnBinding,
    pub(super) event: RemoteAppServerObservedEvent,
    pub(super) mcp_projection: Option<PendingMcpProjection>,
}

impl NativeTurnObservationOwnerV1 {
    pub fn new(
        agent_id: AgentId,
        generation: u64,
        model: String,
        capacity: NativeTurnCaptureCapacityV1,
    ) -> Result<Self> {
        if generation == 0
            || model.is_empty()
            || model.len() > 256
            || !(1..=256).contains(&capacity.maximum_records)
            || !(1..=16 * 1024 * 1024).contains(&capacity.maximum_payload_bytes)
        {
            return Err("invalid native turn capture identity/capacity".into());
        }
        Ok(Self {
            agent_id,
            generation,
            model,
            capacity,
            mcp_projection_capacity: None,
            state: Mutex::new(CapturedTurns::default()),
        })
    }

    /// Explicit local collection under this original owner. Content admission,
    /// source persistence and later Replay/training rights are not granted here.
    /// No tool read-only hint or caller boolean substitutes for those checks.
    pub fn with_public_mcp_projection(mut self, capacity: NativeMcpProjectionCapacityV1) -> Result<Self> {
        self.mcp_projection_capacity = Some(capacity.validate()?);
        Ok(self)
    }

    pub(super) fn begin_mcp_projection(&self, binding: &CodexTurnBinding) -> Option<PendingMcpProjection> {
        self.mcp_projection_capacity.map(|capacity| PendingMcpProjection::new(capacity, binding))
    }

    pub fn mcp_projection_refusals(&self) -> Result<u64> {
        Ok(self.state.lock().map_err(|_| "native turn capture owner poisoned")?.projection_refusals)
    }

    /// Process-local diagnostics only; no rejected data is persisted or admitted.
    pub fn last_mcp_projection_refusal(&self) -> Result<Option<(String, NativeMcpProjectionErrorV1)>> {
        Ok(self.state.lock().map_err(|_| "native turn capture owner poisoned")?.last_projection_refusal.clone())
    }

    pub(super) fn require_config(&self, config: &NativeWorkerConfig) -> Result<()> {
        if self.agent_id != config.agent_id
            || self.generation != config.generation
            || self.model != config.model
        {
            return Err("native turn capture owner differs from worker identity".into());
        }
        Ok(())
    }

    pub fn capacity_refusals(&self) -> Result<u64> {
        Ok(self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .capacity_refusals)
    }
    pub fn get(&self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        Ok(self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .rows
            .get(request_id)
            .cloned())
    }
    pub fn take(&self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?;
        let value = state.rows.remove(request_id);
        if let Some(value) = &value {
            state.bytes -= value.bytes();
        }
        Ok(value)
    }

    // Called only by the live native run owner, after its original durable
    // settlement succeeds. Failed/cancelled/reconciled runs never create pending.
    pub(super) fn publish(
        &self,
        config: &NativeWorkerConfig,
        request_id: &str,
        pending: PendingNativeTurn,
        output: &NativeRunOutput,
    ) -> Result<()> {
        self.require_config(config)?;
        if !output.succeeded() {
            return Ok(());
        }
        let intent = &pending.binding.intent;
        let binding = intent
            .app_server_binding
            .as_ref()
            .ok_or("native capture missing binding")?;
        if binding.agent_generation.get() != self.generation
            || binding.client_user_message_id.as_str() != request_id
            || intent.thread_id.as_str() != output.thread_id
            || pending.binding.turn_id.as_str() != output.turn_id
            || output.model != self.model
            || output.model_provider.is_empty()
            || output.model_provider.len() > 256
            || intent.payload_digest != Digest32::of_bytes(&pending.payload)
        {
            return Err("native capture payload/owner/turn binding mismatch".into());
        }
        let AppServerEvent::ServerNotification(notification) = pending.event.event() else {
            return Err("native capture missing notification".into());
        };
        let ServerNotification::TurnCompleted(completed) = notification.as_ref() else {
            return Err("native capture missing terminal".into());
        };
        let mut state = self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?;
        let projection = match pending.mcp_projection {
            Some(value) => match value.finish(&pending.binding) {
                Ok(value) => Some(value),
                Err(reason) => {
                    state.projection_refusals = state.projection_refusals.saturating_add(1);
                    state.last_projection_refusal = Some((request_id.to_string(), reason));
                    return Ok(());
                }
            },
            None => None,
        };
        if projection.is_some() != self.mcp_projection_capacity.is_some() {
            return Err("native MCP capture mode binding mismatch".into());
        }
        let projection_bytes = projection.as_ref().map_or(/*default*/ 0, |value| value.payload().len());
        let remaining = self.capacity.maximum_payload_bytes - state.bytes;
        if state.rows.len() >= self.capacity.maximum_records
            || pending.payload.len().saturating_add(projection_bytes) > remaining.min(MAX_RECORD_BYTES)
        {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(());
        }
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum: remaining.min(MAX_RECORD_BYTES) - pending.payload.len() - projection_bytes,
            exceeded: false,
        };
        let terminal_result = serde_json::to_writer(&mut encoded, completed);
        let terminal_end = encoded.bytes.len();
        let output_result = if terminal_result.is_ok() {
            serde_json::to_writer(&mut encoded, output)
        } else {
            terminal_result
        };
        if encoded.exceeded {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(());
        }
        output_result?;
        // The exact terminal was already verified on the real event path.
        // Recheck only after bounded serialization establishes an allocation
        // ceiling for the adapter's own complete terminal serialization.
        let receipt = adapt_observed_event(intent, &pending.binding.turn_id, &pending.event)?
            .ok_or("native capture requires an observed terminal event")?;
        if receipt.status != AdapterStatus::Succeeded
            || receipt.correlation_digest.map(|value| value.to_string())
                != output.codex_terminal_correlation_digest
        {
            return Err("native capture terminal correlation mismatch".into());
        }
        let terminal = &encoded.bytes[..terminal_end];
        let observed_output = &encoded.bytes[terminal_end..];
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-turn.v1",
            self.agent_id.as_str().as_bytes(),
            &self.generation.to_be_bytes(),
            receipt.request_digest.as_array(),
            intent.payload_digest.as_array(),
            Digest32::of_bytes(terminal).as_array(),
            Digest32::of_bytes(observed_output).as_array(),
        ]);
        let digest = projection.as_ref().map_or(digest, |projection| Digest32::of_parts(&[
            b"hepta.native.observed-turn.public-mcp.v2", digest.as_array(), projection.digest().as_array(),
        ]));
        if let Some(previous) = state.rows.get(request_id) {
            if previous.digest != digest
                || previous.request_payload() != pending.payload
                || previous.terminal_payload() != terminal
                || previous.output_payload() != observed_output
                || previous.mcp_projection().map(NativeMcpProjectionV1::payload)
                    != projection.as_ref().map(NativeMcpProjectionV1::payload)
            {
                return Err("native capture changed request replay".into());
            }
            return Ok(());
        }
        let value = NativeObservedTurnV1 {
            owner: self.agent_id.clone(),
            generation: self.generation,
            binding: pending.binding.intent,
            request_payload: Arc::from(pending.payload.into_boxed_slice()),
            terminal_payload: Arc::from(terminal),
            output_payload: Arc::from(observed_output),
            mcp_projection: projection,
            digest,
        };
        state.bytes += value.bytes();
        state.rows.insert(request_id.to_string(), value);
        Ok(())
    }
}

struct BoundedPayload {
    bytes: Vec<u8>,
    maximum: usize,
    exceeded: bool,
}
impl Write for BoundedPayload {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > self.maximum - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("native capture payload capacity"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
