//! A final answer is established by the live message lifecycle, never by a
//! terminal summary or by reparsing accumulated delta text. These process-local
//! values carry no training/use authority and have no wire constructor.

use std::collections::BTreeMap;
use std::io::Write;
use std::sync::Arc;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStatus;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Serialize;

use super::CodexTurnBinding;

const MAX_MESSAGE_EVENTS: usize = 256;
const MAX_MESSAGE_BYTES: usize = 256 * 1024;
const MAX_ITEM_ID_BYTES: usize = 512;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeFinalAnswerRejectionV1 {
    StreamUnavailable,
    MissingTurnStart,
    DuplicateTurnStart,
    TransportMismatch,
    InvalidItem,
    MissingItemStart,
    DuplicateItem,
    ConflictingItem,
    UnknownPhase,
    MultipleFinalAnswers,
    IncompleteItem,
    IncompleteStream,
    MissingFinalAnswer,
    CapacityExceeded,
    EncodingFailed,
    TerminalMismatch,
}

impl std::fmt::Display for NativeFinalAnswerRejectionV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "native final answer unavailable: {self:?}")
    }
}

impl std::error::Error for NativeFinalAnswerRejectionV1 {}

/// Private construction binds a unique explicit final answer to the original
/// live turn, terminal and durably settled output. No Deserialize/Serialize or
/// constructor promotes an arbitrary DTO or an exported file into this value.
#[derive(Clone, Debug)]
pub struct NativeObservedFinalAnswerV1 {
    completed: Arc<ItemCompletedNotification>,
    item_completed_payload: Arc<[u8]>,
    item_completed_digest: Digest32,
    message_stream_digest: Digest32,
    observed_turn_digest: Digest32,
    digest: Digest32,
}

impl NativeObservedFinalAnswerV1 {
    pub fn thread_id(&self) -> &str {
        &self.completed.thread_id
    }
    pub fn turn_id(&self) -> &str {
        &self.completed.turn_id
    }
    pub fn item_id(&self) -> &str {
        self.completed.item.id()
    }
    pub fn item(&self) -> &ThreadItem {
        &self.completed.item
    }
    pub fn text(&self) -> &str {
        match &self.completed.item {
            ThreadItem::AgentMessage { text, .. } => text,
            _ => unreachable!("private final answer is an AgentMessage"),
        }
    }
    pub fn item_completed_payload(&self) -> &[u8] {
        &self.item_completed_payload
    }
    pub fn item_completed_digest(&self) -> Digest32 {
        self.item_completed_digest
    }
    /// Ordered commitment to TurnStarted and every observed AgentMessage
    /// lifecycle event through the verified terminal. This is not a tool/token
    /// trace and is not independently reconstructible as authority from JSON.
    pub fn message_stream_digest(&self) -> Digest32 {
        self.message_stream_digest
    }
    pub fn observed_turn_digest(&self) -> Digest32 {
        self.observed_turn_digest
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub(super) fn retained_bytes(&self) -> usize {
        // Charge both the serialized body and its retained typed clone. As with
        // the observation owner, fixed Rust/Arc metadata is not an RSS claim.
        self.item_completed_payload.len().saturating_mul(2)
    }
}

pub(super) struct PendingObservedTerminal {
    pub(super) event: RemoteAppServerObservedEvent,
    pub(super) messages: PendingNativeMessageStream,
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum ObservedMessagePhase {
    Commentary,
    FinalAnswer,
}

struct MessageLifecycle {
    started_phase: Option<ObservedMessagePhase>,
    completed_item_digest: Option<Digest32>,
}

pub(super) struct PendingNativeMessageStream {
    expected_request: Digest32,
    thread_id: String,
    turn_id: String,
    started: bool,
    messages: BTreeMap<String, MessageLifecycle>,
    selected: Option<(ItemCompletedNotification, Vec<u8>)>,
    events: usize,
    encoded_bytes: usize,
    stream_digest: Digest32,
    rejection: Option<NativeFinalAnswerRejectionV1>,
}

impl PendingNativeMessageStream {
    pub(super) fn new(binding: &CodexTurnBinding) -> Self {
        let expected_request = request_digest(&binding.intent);
        Self {
            expected_request,
            thread_id: binding.intent.thread_id.as_str().to_string(),
            turn_id: binding.turn_id.as_str().to_string(),
            started: false,
            messages: BTreeMap::new(),
            selected: None,
            events: 0,
            encoded_bytes: 0,
            stream_digest: Digest32::of_parts(&[
                b"hepta.native.message-stream.start.v1",
                expected_request.as_array(),
                binding.turn_id.as_str().as_bytes(),
            ]),
            rejection: None,
        }
    }

    pub(super) fn observe(
        &mut self,
        observed: &RemoteAppServerObservedEvent,
        binding: &CodexTurnBinding,
    ) {
        if self.rejection.is_some() {
            return;
        }
        if let Err(reason) = self.observe_inner(observed, binding) {
            self.rejection = Some(reason);
            self.selected = None;
            self.messages.clear();
        }
    }

    fn observe_inner(
        &mut self,
        observed: &RemoteAppServerObservedEvent,
        binding: &CodexTurnBinding,
    ) -> Result<(), NativeFinalAnswerRejectionV1> {
        use NativeFinalAnswerRejectionV1 as E;
        let notification = match observed.event() {
            AppServerEvent::ServerNotification(notification) => notification.as_ref(),
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Err(E::IncompleteStream);
            }
            _ => return Ok(()),
        };
        let (thread, turn) = match notification {
            ServerNotification::TurnStarted(value) => (&value.thread_id, &value.turn.id),
            ServerNotification::ItemStarted(value)
                if matches!(&value.item, ThreadItem::AgentMessage { .. }) =>
            {
                (&value.thread_id, &value.turn_id)
            }
            ServerNotification::ItemCompleted(value)
                if matches!(&value.item, ThreadItem::AgentMessage { .. }) =>
            {
                (&value.thread_id, &value.turn_id)
            }
            _ => return Ok(()),
        };
        if thread != &self.thread_id || turn != &self.turn_id {
            return Ok(());
        }
        if self.expected_request != request_digest(&binding.intent)
            || binding.turn_id.as_str() != self.turn_id
        {
            return Err(E::TransportMismatch);
        }
        // This adapter validates connection ID, initialized server version and
        // codex-home identity before returning None for nonterminal events.
        adapt_observed_event(&binding.intent, &binding.turn_id, observed)
            .map_err(|_| E::TransportMismatch)?;
        match notification {
            ServerNotification::TurnStarted(value) => {
                if self.started {
                    return Err(E::DuplicateTurnStart);
                }
                self.append(b"turn-started", value)?;
                self.started = true;
            }
            ServerNotification::ItemStarted(value) => {
                if !self.started {
                    return Err(E::MissingTurnStart);
                }
                let ThreadItem::AgentMessage { id, phase, .. } = &value.item else {
                    return Ok(());
                };
                Self::require_id(id)?;
                if self.messages.contains_key(id) {
                    return Err(E::DuplicateItem);
                }
                self.append(b"item-started", value)?;
                self.messages.insert(
                    id.clone(),
                    MessageLifecycle {
                        started_phase: Self::phase(phase.as_ref())?,
                        completed_item_digest: None,
                    },
                );
            }
            ServerNotification::ItemCompleted(value) => {
                if !self.started {
                    return Err(E::MissingTurnStart);
                }
                let ThreadItem::AgentMessage {
                    id, phase, text, ..
                } = &value.item
                else {
                    return Ok(());
                };
                Self::require_id(id)?;
                let phase = Self::phase(phase.as_ref())?.ok_or(E::UnknownPhase)?;
                let lifecycle = self.messages.get(id).ok_or(E::MissingItemStart)?;
                let item_digest =
                    Digest32::of_bytes(&encode_bounded(&value.item, MAX_MESSAGE_BYTES)?);
                if let Some(previous) = lifecycle.completed_item_digest {
                    return Err(if previous == item_digest {
                        E::DuplicateItem
                    } else {
                        E::ConflictingItem
                    });
                }
                if lifecycle
                    .started_phase
                    .is_some_and(|started| started != phase)
                {
                    return Err(E::ConflictingItem);
                }
                if matches!(phase, ObservedMessagePhase::FinalAnswer) && self.selected.is_some() {
                    return Err(E::MultipleFinalAnswers);
                }
                let payload = self.append(b"item-completed", value)?;
                self.messages
                    .get_mut(id)
                    .ok_or(E::MissingItemStart)?
                    .completed_item_digest = Some(item_digest);
                if matches!(phase, ObservedMessagePhase::FinalAnswer) {
                    if text.trim().is_empty() {
                        return Err(E::InvalidItem);
                    }
                    // The bounded serialization precedes the only typed clone.
                    self.selected = Some((value.clone(), payload));
                }
            }
            _ => {}
        }
        Ok(())
    }

    fn require_id(id: &str) -> Result<(), NativeFinalAnswerRejectionV1> {
        if id.is_empty() || id.len() > MAX_ITEM_ID_BYTES {
            return Err(NativeFinalAnswerRejectionV1::InvalidItem);
        }
        Ok(())
    }

    fn phase<T: Serialize>(
        phase: Option<&T>,
    ) -> Result<Option<ObservedMessagePhase>, NativeFinalAnswerRejectionV1> {
        // Classify the public protocol's typed enum by its stable wire names;
        // this crate does not expose or depend on the private upstream enum.
        // A future variant fails closed rather than becoming an inferred final.
        let Some(phase) = phase else {
            return Ok(None);
        };
        match encode_bounded(phase, 32)?.as_slice() {
            b"\"commentary\"" => Ok(Some(ObservedMessagePhase::Commentary)),
            b"\"final_answer\"" => Ok(Some(ObservedMessagePhase::FinalAnswer)),
            _ => Err(NativeFinalAnswerRejectionV1::UnknownPhase),
        }
    }

    fn append<T: Serialize>(
        &mut self,
        kind: &[u8],
        value: &T,
    ) -> Result<Vec<u8>, NativeFinalAnswerRejectionV1> {
        if self.events >= MAX_MESSAGE_EVENTS {
            return Err(NativeFinalAnswerRejectionV1::CapacityExceeded);
        }
        let payload = encode_bounded(value, MAX_MESSAGE_BYTES.saturating_sub(self.encoded_bytes))?;
        self.events += 1;
        self.encoded_bytes += payload.len();
        self.stream_digest = Digest32::of_parts(&[
            b"hepta.native.message-stream.event.v1",
            self.stream_digest.as_array(),
            &(self.events as u64).to_be_bytes(),
            kind,
            Digest32::of_bytes(&payload).as_array(),
        ]);
        Ok(payload)
    }

    pub(super) fn seal(
        self,
        binding: &CodexTurnBinding,
        terminal: &TurnCompletedNotification,
        observed_turn_digest: Digest32,
        maximum_retained_bytes: usize,
    ) -> Result<NativeObservedFinalAnswerV1, NativeFinalAnswerRejectionV1> {
        use NativeFinalAnswerRejectionV1 as E;
        if let Some(reason) = self.rejection {
            return Err(reason);
        }
        if !self.started {
            return Err(E::MissingTurnStart);
        }
        if self.expected_request != request_digest(&binding.intent)
            || terminal.thread_id != self.thread_id
            || terminal.turn.id != self.turn_id
            || binding.turn_id.as_str() != self.turn_id
            || terminal.turn.status != TurnStatus::Completed
        {
            return Err(E::TerminalMismatch);
        }
        if self
            .messages
            .values()
            .any(|value| value.completed_item_digest.is_none())
        {
            return Err(E::IncompleteItem);
        }
        let (completed, payload) = self.selected.ok_or(E::MissingFinalAnswer)?;
        let mut selected_in_terminal = false;
        let mut terminal_ids = std::collections::BTreeSet::new();
        for item in &terminal.turn.items {
            if let ThreadItem::AgentMessage { id, .. } = item {
                if !terminal_ids.insert(id) {
                    return Err(E::TerminalMismatch);
                }
                let digest = Digest32::of_bytes(&encode_bounded(item, MAX_MESSAGE_BYTES)?);
                if self
                    .messages
                    .get(id)
                    .and_then(|value| value.completed_item_digest)
                    != Some(digest)
                {
                    return Err(E::TerminalMismatch);
                }
                if id == completed.item.id() {
                    selected_in_terminal = true;
                }
            }
        }
        if terminal.turn.items_view != TurnItemsView::NotLoaded && !selected_in_terminal {
            return Err(E::TerminalMismatch);
        }
        if payload.len().saturating_mul(2) > maximum_retained_bytes {
            return Err(E::CapacityExceeded);
        }
        let item_completed_digest = Digest32::of_bytes(&payload);
        let message_stream_digest = Digest32::of_parts(&[
            b"hepta.native.message-stream.complete.v1",
            self.stream_digest.as_array(),
            &(self.events as u64).to_be_bytes(),
            observed_turn_digest.as_array(),
        ]);
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-final-answer.v1",
            observed_turn_digest.as_array(),
            message_stream_digest.as_array(),
            item_completed_digest.as_array(),
        ]);
        Ok(NativeObservedFinalAnswerV1 {
            completed: Arc::new(completed),
            item_completed_payload: Arc::from(payload.into_boxed_slice()),
            item_completed_digest,
            message_stream_digest,
            observed_turn_digest,
            digest,
        })
    }
}

fn encode_bounded<T: Serialize>(
    value: &T,
    maximum: usize,
) -> Result<Vec<u8>, NativeFinalAnswerRejectionV1> {
    struct Bounded {
        bytes: Vec<u8>,
        maximum: usize,
        exceeded: bool,
    }
    impl Write for Bounded {
        fn write(&mut self, data: &[u8]) -> std::io::Result<usize> {
            if data.len() > self.maximum.saturating_sub(self.bytes.len()) {
                self.exceeded = true;
                return Err(std::io::Error::other("native message capture capacity"));
            }
            self.bytes.extend_from_slice(data);
            Ok(data.len())
        }
        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }
    let mut output = Bounded {
        bytes: Vec::new(),
        maximum,
        exceeded: false,
    };
    let result = serde_json::to_writer(&mut output, value);
    if output.exceeded {
        return Err(NativeFinalAnswerRejectionV1::CapacityExceeded);
    }
    result.map_err(|_| NativeFinalAnswerRejectionV1::EncodingFailed)?;
    Ok(output.bytes)
}
