//! Optional observations of this worker's actual ephemeral App Server turns.
//! Completed transport observations are not teacher correctness, training
//! consent, complete token/tool traces, pinned provider weights or current grants.
//! Only the live run path can create these process-local values; replayed journal
//! JSON cannot. The owner must separately authorize every later sharing/use.

use std::io::Write;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_types::AuthorityPosture;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::ServerNotification;
use codex_hepta_agentd::AgentdObjectiveInputOwnerV1;
use codex_hepta_codex_adapter::AdapterStatus;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CodexTurnBinding;
use super::NativeWorkerConfig;
use super::Result;

#[path = "native_turn_source.rs"]
mod source;
pub use source::NativeObservedIntelligenceSourceV1;
pub(super) use source::PendingIntelligenceSource;

#[path = "native_turn_history.rs"]
mod history;
pub use history::NativeObservedCanonicalHistoryV1;

const MAX_RECORD_BYTES: usize = 2 * 1024 * 1024;

#[cfg(feature = "hia-native")]
#[path = "native_turn_capture_state.rs"]
mod capture_state;
#[cfg(not(feature = "hia-native"))]
#[path = "native_turn_capture_state_rust.rs"]
mod capture_state;
use capture_state::CapturedTurns;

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
    digest: Digest32,
    intelligence_source: Option<NativeObservedIntelligenceSourceV1>,
    canonical_history: Option<NativeObservedCanonicalHistoryV1>,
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
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    /// Available only for a fresh intelligence ACK joined to this durable settle.
    /// Absence cannot be repaired by hydrating caller-supplied receipt JSON.
    pub fn intelligence_source(&self) -> Option<&NativeObservedIntelligenceSourceV1> {
        self.intelligence_source.as_ref()
    }
    /// The original objective is available only after the live owner matched
    /// its actual ContextAttached receipt to this turn's non-idempotent ACK.
    pub fn canonical_history(&self) -> Option<&NativeObservedCanonicalHistoryV1> {
        self.canonical_history.as_ref()
    }
    fn bytes(&self) -> usize {
        retained_prefix_payloads(
            &self.request_payload,
            self.intelligence_source.as_ref(),
            self.canonical_history.as_ref(),
        )
        .iter()
        .map(|bytes| bytes.len())
        .sum::<usize>()
            + self.terminal_payload.len()
            + self.output_payload.len()
    }
}

/// Holding this explicit owner permits reading its local observations. No
/// ordinary CLI default, network lookup, wire constructor or Replay grant is added.
/// Full capacity refuses capture without changing the authorized model result.
pub struct NativeTurnObservationOwnerV1 {
    agent_id: AgentId,
    generation: u64,
    model: String,
    state: Mutex<CapturedTurns>,
    objective_input_owner: Option<Arc<AgentdObjectiveInputOwnerV1>>,
}

/// Retains the already-existing payload and observed event until durable settle.
/// The optional bounded intelligence link was frozen at the actual dispatch ACK.
pub(super) struct PendingNativeTurn {
    pub(super) payload: Vec<u8>,
    pub(super) binding: CodexTurnBinding,
    pub(super) event: RemoteAppServerObservedEvent,
    pub(super) intelligence_source: Option<PendingIntelligenceSource>,
}

// The HIA ABI has three opaque byte extents. Its first extent contains this
// retained prefix, while the public request bytes and legacy digest stay exact.
// Metadata/segment-boundary equality is checked separately before replay.
fn retained_prefix_payloads<'a>(
    request: &'a [u8],
    source: Option<&'a NativeObservedIntelligenceSourceV1>,
    history: Option<&'a NativeObservedCanonicalHistoryV1>,
) -> [&'a [u8]; 5] {
    let objective = history.map(NativeObservedCanonicalHistoryV1::objective);
    [
        request,
        source.map_or(&[][..], NativeObservedIntelligenceSourceV1::payload),
        objective.map_or(&[][..], |value| &value.record().objective_semantic_bytes),
        objective.map_or(&[][..], |value| &value.record().objective_function_v1_bytes),
        objective
            .and_then(|value| value.canonical_handoff())
            .map_or(&[][..], |handoff| handoff.payload_bytes()),
    ]
}

struct CapturedTurnCandidate<'a> {
    request_id: &'a str,
    owner: &'a AgentId,
    generation: u64,
    pending: PendingNativeTurn,
    terminal: &'a [u8],
    output: &'a [u8],
    digest: Digest32,
    intelligence_source: Option<NativeObservedIntelligenceSourceV1>,
    canonical_history: Option<NativeObservedCanonicalHistoryV1>,
}

impl CapturedTurnCandidate<'_> {
    fn into_value(self) -> NativeObservedTurnV1 {
        NativeObservedTurnV1 {
            owner: self.owner.clone(),
            generation: self.generation,
            binding: self.pending.binding.intent,
            request_payload: Arc::from(self.pending.payload.into_boxed_slice()),
            terminal_payload: Arc::from(self.terminal),
            output_payload: Arc::from(self.output),
            digest: self.digest,
            intelligence_source: self.intelligence_source,
            canonical_history: self.canonical_history,
        }
    }
}

impl NativeTurnObservationOwnerV1 {
    pub fn new(
        agent_id: AgentId,
        generation: u64,
        model: String,
        capacity: NativeTurnCaptureCapacityV1,
    ) -> Result<Self> {
        if generation == 0 || model.is_empty() || model.len() > 256 {
            return Err("invalid native turn capture identity/capacity".into());
        }
        let state = CapturedTurns::new(capacity)?;
        Ok(Self {
            agent_id,
            generation,
            model,
            state: Mutex::new(state),
            objective_input_owner: None,
        })
    }

    /// Same-process host opt-in. The host must supply the same owner it attached
    /// to AgentdConfig. This creates no RPC, cross-process hydration or use grant.
    pub fn with_objective_input_owner(
        mut self,
        owner: Arc<AgentdObjectiveInputOwnerV1>,
    ) -> Result<Self> {
        if self.objective_input_owner.is_some()
            || !self
                .state
                .get_mut()
                .map_err(|_| "native turn capture owner poisoned")?
                .is_empty()?
        {
            return Err("historical objective owner must be attached once before capture".into());
        }
        self.objective_input_owner = Some(owner);
        Ok(self)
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
        self.state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .capacity_refusals()
    }
    pub fn get(&self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        self.state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .get(request_id)
    }
    pub fn take(&self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        self.state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .take(request_id)
    }

    // Called only by the live native run owner, after its original durable
    // settlement succeeds. Failed/cancelled/reconciled runs never create pending.
    pub(super) fn publish(
        &self,
        config: &NativeWorkerConfig,
        request_id: &str,
        mut pending: PendingNativeTurn,
        control: &DurableInferenceControl,
    ) -> Result<()> {
        self.require_config(config)?;
        let record = control
            .native_record(request_id)
            .ok_or("native capture missing record")?;
        let Some(output) = record.observation.as_ref() else {
            return Ok(());
        };
        if record.state != NativeReservationState::Released || !output.succeeded() {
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
        // Read and release the Objective owner's mutex before this capture mutex.
        // A drained/unavailable original parent is never reconstructed from JSON.
        let historical_objective = match (&self.objective_input_owner, &pending.intelligence_source)
        {
            (Some(owner), Some(source)) => owner
                .get(&StableId::new(source.intelligence_run_id.as_str())?)
                .map_err(|error| format!("historical objective owner: {error}"))?
                .filter(|value| value.canonical_handoff().is_some()),
            _ => None,
        };
        let historical_bytes = historical_objective
            .as_ref()
            .map_or(0, history::retained_objective_bytes);
        let mut state = self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?;
        let payload_bytes = pending
            .payload
            .len()
            .checked_add(
                pending
                    .intelligence_source
                    .as_ref()
                    .map_or(0, |source| source.payload.len()),
            )
            .and_then(|bytes| bytes.checked_add(historical_bytes))
            .ok_or("native capture retained payload length overflow")?;
        let Some(maximum) = state.capture_budget(payload_bytes)? else {
            return Ok(());
        };
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum,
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
            state.refuse()?;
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
        let intelligence_source = pending
            .intelligence_source
            .take()
            .map(|source| source.finish(record, config, intent, digest))
            .transpose()?;
        let canonical_history = match (historical_objective, &intelligence_source) {
            (Some(objective), Some(source)) => {
                Some(NativeObservedCanonicalHistoryV1::join(objective, source)?)
            }
            (None, _) => None,
            (Some(_), None) => return Err("historical parent has no settled native source".into()),
        };
        state.commit(CapturedTurnCandidate {
            request_id,
            owner: &self.agent_id,
            generation: self.generation,
            pending,
            terminal,
            output: observed_output,
            digest,
            intelligence_source,
            canonical_history,
        })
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
