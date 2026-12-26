//! Optional observations of this worker's actual ephemeral App Server turns.
//! Completed transport observations are not teacher correctness, training
//! consent, complete token/tool traces, pinned provider weights or current grants.
//! Only the live run path can create these process-local values; replayed journal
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
use super::NativeFinalAnswerRejectionV1;
use super::NativeObservedFinalAnswerV1;
use super::NativePassiveVisibleAnswerV1;
use super::NativeRunOutput;
use super::NativeTeacherProfileV1;
use super::NativeVisibleTeacherAnswerV1;
use super::NativeWorkerConfig;
use super::PendingNativeMessageStream;
use super::Result;
use super::passive_capture::PendingPassiveAnswer;
use super::teacher_capture::PendingTeacherAnswer;

#[path = "native_turn_replay.rs"]
mod recorded_replay;
pub use recorded_replay::NativeDevOwnerRecordReceiptV1;
pub use recorded_replay::NativeDevOwnerStoredTurnV1;
pub use recorded_replay::NativeStoredTurnV1;
pub use recorded_replay::NativeTurnRecordDestinationV1;
pub use recorded_replay::NativeTurnRecordReceiptV1;
pub use recorded_replay::NativeTurnReplayInputV1;

#[path = "native_plain_replay.rs"]
mod replay;
pub use replay::NativePlainTurnReplayV1;
pub use replay::NativePlainTurnSaveFailureV1;
pub use replay::NativePlainTurnSavePhaseV1;
pub use replay::NativeStoredPlainTurnV1;

#[path = "native_lexical_input.rs"]
mod lexical;
pub use lexical::NativeLexicalCaptureCapacityV1;
pub use lexical::NativeLexicalInputCostV1;
pub use lexical::NativeLexicalRecipeV1;
pub use lexical::NativePreTargetLexicalInputV1;

#[path = "native_cell_input.rs"]
mod cell_input;
pub use cell_input::NativeCellActionSampleV1;
pub use cell_input::NativeCellInputCapacityV1;
pub use cell_input::NativeFiniteCellProfileV1;
pub use cell_input::NativePreTargetCellInputV1;
pub use cell_input::native_byte_class64_feature_space_digest_v1;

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
    teacher_profile_digest: Option<Digest32>,
    teacher_answer: Option<NativeVisibleTeacherAnswerV1>,
    passive_answer: Option<NativePassiveVisibleAnswerV1>,
    plain_without_cognitive_context: bool,
    final_answer: std::result::Result<NativeObservedFinalAnswerV1, NativeFinalAnswerRejectionV1>,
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
    /// Unique final item from this owner's explicitly enabled live lifecycle.
    /// A terminal summary, durable replay or exported file cannot create it.
    pub fn final_answer(
        &self,
    ) -> std::result::Result<&NativeObservedFinalAnswerV1, NativeFinalAnswerRejectionV1> {
        self.final_answer.as_ref().map_err(|reason| *reason)
    }
    pub fn teacher_profile_digest(&self) -> Option<Digest32> {
        self.teacher_profile_digest
    }
    /// None never supplies a label, including missing/refused final messages.
    pub fn teacher_answer(&self) -> Option<&NativeVisibleTeacherAnswerV1> {
        self.teacher_answer.as_ref()
    }
    /// Separate visible projection through the original terminal observation cut.
    /// None is never a target. The base digest below does not replace this
    /// projection's independent request/terminal/content binding.
    pub fn passive_answer(&self) -> Option<&NativePassiveVisibleAnswerV1> {
        self.passive_answer.as_ref()
    }
    /// This client's plain/no-Cognitive branch only. Inherited ThreadStart and
    /// hidden provider context remain unknown; this is not training permission.
    pub fn has_plain_visible_input_profile(&self) -> bool {
        self.plain_without_cognitive_context
    }
    /// Original native v1 identity (including the finite profile when present).
    /// A passive source must additionally bind passive_answer().digest() and its
    /// complete projection; old material journals only retain this base identity.
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    fn bytes(&self) -> usize {
        self.request_payload.len()
            + self.terminal_payload.len()
            + self.output_payload.len()
            + self
                .teacher_answer
                .as_ref()
                .map_or(/*default*/ 0, |answer| answer.message_payload().len())
            + self
                .passive_answer
                .as_ref()
                .map_or(/*default*/ 0, |answer| answer.message_payload().len())
            + self.final_answer.as_ref().ok().map_or(
                /*default*/ 0,
                NativeObservedFinalAnswerV1::retained_bytes,
            )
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
    teacher_profile: Option<NativeTeacherProfileV1>,
    passive_visible_capture: bool,
    final_answer_capture: bool,
    durable_material: bool,
    lexical_inputs: Option<Mutex<lexical::LexicalInputs>>,
    cell_inputs: Option<cell_input::CellInputs>,
    state: Mutex<CapturedTurns>,
}

#[derive(Default)]
struct CapturedTurns {
    rows: BTreeMap<String, NativeObservedTurnV1>,
    bytes: usize,
    capacity_refusals: u64,
    final_answer_refusals: u64,
}

/// Retains the existing request and terminal event until durable settle.
/// The optional bounded teacher projection is prepared in the live event loop;
/// it is published only after the original successful durable settlement.
pub(super) struct PendingNativeTurn {
    pub(super) payload: Vec<u8>,
    pub(super) binding: CodexTurnBinding,
    pub(super) event: RemoteAppServerObservedEvent,
    pub(super) teacher_answer: Option<PendingTeacherAnswer>,
    pub(super) passive_answer: Option<PendingPassiveAnswer>,
    pub(super) messages: Option<PendingNativeMessageStream>,
    // Frozen by the actual run_once branch before constructing TurnStartParams.
    pub(super) plain_without_cognitive_context: bool,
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
            teacher_profile: None,
            passive_visible_capture: false,
            final_answer_capture: false,
            durable_material: false,
            lexical_inputs: None,
            cell_inputs: None,
            state: Mutex::new(CapturedTurns::default()),
        })
    }

    /// Opt in before sharing this owner with a driver. This freezes the finite
    /// schema for future physical requests; it does not relabel earlier turns.
    pub fn with_teacher_profile(mut self, profile: NativeTeacherProfileV1) -> Self {
        self.teacher_profile = Some(profile);
        self
    }

    /// Observe the explicit visible final answer without changing TurnStart.
    /// Mutually exclusive with the finite teacher schema; attachment validates
    /// that choice before any physical request. Capture is local and DENY_ALL.
    pub fn with_passive_visible_capture(mut self) -> Self {
        self.passive_visible_capture = true;
        self
    }

    /// Opt in before sharing this owner with a driver. The original event stream
    /// is observed without changing the request, deadlines or model outcome.
    /// This capability remains local and DENY_ALL; it grants no later use.
    pub fn with_final_answer_capture(mut self) -> Self {
        self.final_answer_capture = true;
        self
    }

    pub(super) fn final_answer_enabled(&self) -> bool {
        self.final_answer_capture
    }

    pub(super) fn passive_visible_enabled(&self) -> bool {
        self.passive_visible_capture
    }

    pub(super) fn teacher_profile(&self) -> Option<&NativeTeacherProfileV1> {
        self.teacher_profile.as_ref()
    }

    /// Explicitly retain bounded historical input/terminal material in the
    /// driver's original control journal. This grants no training or sharing use.
    pub fn with_durable_material_capture(mut self) -> Self {
        self.durable_material = true;
        self
    }

    pub(super) fn material_enabled(&self) -> bool {
        self.durable_material
    }

    pub(super) fn require_config(&self, config: &NativeWorkerConfig) -> Result<()> {
        if let Some(inputs) = &self.cell_inputs
            && (self.lexical_inputs.is_none()
                || !inputs.matches_teacher(self.teacher_profile.as_ref()))
        {
            return Err("finite Cell capture teacher/lexical configuration changed".into());
        }
        if self.passive_visible_capture && self.teacher_profile.is_some() {
            return Err("passive capture cannot impose a finite teacher output schema".into());
        }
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
    pub fn final_answer_refusals(&self) -> Result<u64> {
        Ok(self
            .state
            .lock()
            .map_err(|_| "native turn capture owner poisoned")?
            .final_answer_refusals)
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
        if pending.passive_answer.is_some() && !self.passive_visible_capture {
            return Err("passive answer capture was not enabled on the live owner".into());
        }
        if pending.messages.is_some() && !self.final_answer_capture {
            return Err("final answer capture was not enabled on the live owner".into());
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
        let remaining = self.capacity.maximum_payload_bytes - state.bytes;
        let projection_bytes = pending
            .teacher_answer
            .as_ref()
            .map_or(/*default*/ 0, PendingTeacherAnswer::bytes)
            + pending
                .passive_answer
                .as_ref()
                .map_or(/*default*/ 0, PendingPassiveAnswer::bytes);
        if state.rows.len() >= self.capacity.maximum_records
            || pending.payload.len().saturating_add(projection_bytes)
                > remaining.min(MAX_RECORD_BYTES)
        {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(());
        }
        if self.teacher_profile.is_some()
            || self.passive_visible_capture
            || pending.plain_without_cognitive_context
        {
            let request: codex_app_server_protocol::TurnStartParams =
                serde_json::from_slice(&pending.payload)?;
            if self.passive_visible_capture && request.output_schema.is_some() {
                return Err("passive capture requires the unmodified output schema".into());
            }
            if let Some(profile) = &self.teacher_profile
                && request.output_schema.as_ref() != Some(profile.output_schema())
            {
                return Err("native teacher schema differs from the physical request".into());
            }
            if pending.plain_without_cognitive_context
                && (request.additional_context.is_some()
                    || !request.environments.as_ref().is_some_and(Vec::is_empty)
                    || request.thread_id != intent.thread_id.as_str()
                    || request.client_user_message_id.as_deref() != Some(request_id)
                    || !matches!(request.input.as_slice(),
                        [codex_app_server_protocol::UserInput::Text { text, text_elements }]
                        if !text.is_empty() && text.len() <= super::MAX_PROMPT_BYTES && text_elements.is_empty())
                    || Digest32::of_bytes(&serde_json::to_vec(&request.input)?)
                        != binding.user_input_digest)
            {
                return Err("native plain input profile differs from the physical request".into());
            }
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
        let teacher_answer = match pending.teacher_answer {
            Some(answer) => Some(
                answer.settle(
                    self.teacher_profile
                        .as_ref()
                        .ok_or("native teacher profile is missing")?,
                    receipt.request_digest,
                    receipt
                        .correlation_digest
                        .ok_or("native teacher terminal correlation is missing")?,
                )?,
            ),
            None => None,
        };
        let passive_answer = pending
            .passive_answer
            .map(|answer| {
                answer.settle(
                    receipt.request_digest,
                    receipt
                        .correlation_digest
                        .ok_or("passive capture terminal correlation is missing")?,
                    Digest32::of_bytes(terminal),
                )
            })
            .transpose()?;
        let original_digest = Digest32::of_parts(&[
            b"hepta.native.observed-turn.v1",
            self.agent_id.as_str().as_bytes(),
            &self.generation.to_be_bytes(),
            receipt.request_digest.as_array(),
            intent.payload_digest.as_array(),
            Digest32::of_bytes(terminal).as_array(),
            Digest32::of_bytes(observed_output).as_array(),
        ]);
        let digest = match &self.teacher_profile {
            None => original_digest,
            Some(profile) => Digest32::of_parts(&[
                b"hepta.native.observed-teacher-turn.v1\0",
                original_digest.as_array(),
                profile.digest().as_array(),
                teacher_answer
                    .as_ref()
                    .map_or(Digest32::ZERO, NativeVisibleTeacherAnswerV1::digest)
                    .as_array(),
            ]),
        };
        if let Some(previous) = state.rows.get(request_id) {
            if previous.digest != digest
                || previous.plain_without_cognitive_context
                    != pending.plain_without_cognitive_context
                || previous.request_payload() != pending.payload
                || previous.terminal_payload() != terminal
                || previous.output_payload() != observed_output
                || previous
                    .passive_answer
                    .as_ref()
                    .map(|answer| (answer.digest(), answer.message_payload()))
                    != passive_answer
                        .as_ref()
                        .map(|answer| (answer.digest(), answer.message_payload()))
            {
                return Err("native capture changed request replay".into());
            }
            return Ok(());
        }
        let final_answer = match pending.messages {
            Some(messages) => messages.seal(
                &pending.binding,
                completed,
                digest,
                remaining.min(MAX_RECORD_BYTES)
                    - pending.payload.len()
                    - encoded.bytes.len()
                    - projection_bytes,
            ),
            None => Err(NativeFinalAnswerRejectionV1::StreamUnavailable),
        };
        if self.final_answer_capture && final_answer.is_err() {
            state.final_answer_refusals = state.final_answer_refusals.saturating_add(1);
        }
        let value = NativeObservedTurnV1 {
            owner: self.agent_id.clone(),
            generation: self.generation,
            binding: pending.binding.intent,
            request_payload: Arc::from(pending.payload.into_boxed_slice()),
            terminal_payload: Arc::from(terminal),
            output_payload: Arc::from(observed_output),
            teacher_profile_digest: self
                .teacher_profile
                .as_ref()
                .map(NativeTeacherProfileV1::digest),
            teacher_answer,
            passive_answer,
            plain_without_cognitive_context: pending.plain_without_cognitive_context,
            final_answer,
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
