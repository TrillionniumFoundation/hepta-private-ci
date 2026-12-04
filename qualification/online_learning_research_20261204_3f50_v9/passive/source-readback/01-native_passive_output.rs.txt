//! Bounded visible final-answer projection from the original live event stream.
//! No output schema or teacher request is changed. The accepted cut ends at the
//! matching terminal event: this does not promise that no later event can exist,
//! expose hidden reasoning, prove answer correctness or grant training authority.

use std::collections::BTreeSet;
use std::sync::Arc;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;

use super::CodexTurnBinding;
use super::Result;

pub const NATIVE_PASSIVE_VISIBLE_PROFILE_V1: &str = "hepta.native.passive-visible-final.v1";
const MAX_TEXT_BYTES: usize = 8192;
const MAX_PROJECTION_BYTES: usize = 64 * 1024;
const MAX_COMPLETED_AGENT_ITEMS: usize = 64;

fn profile_digest() -> Digest32 {
    Digest32::of_parts(&[
        NATIVE_PASSIVE_VISIBLE_PROFILE_V1.as_bytes(),
        &(MAX_TEXT_BYTES as u64).to_be_bytes(),
        &(MAX_PROJECTION_BYTES as u64).to_be_bytes(),
        &(MAX_COMPLETED_AGENT_ITEMS as u64).to_be_bytes(),
        b"utf8-bytes;single-explicit-final;exact-retransmission-refused;terminal-observation-cut",
    ])
}

/// Only the live stream and successful original durable settlement create this
/// value. There is no public wire constructor. A digest is an identity binding,
/// not a signature, complete trajectory, current Replay policy or training grant.
#[derive(Clone, Debug)]
pub struct NativePassiveVisibleAnswerV1 {
    profile_digest: Digest32,
    request_digest: Digest32,
    terminal_correlation_digest: Digest32,
    terminal_payload_digest: Digest32,
    item_id: StableId,
    message_payload: Arc<[u8]>,
    digest: Digest32,
}

impl NativePassiveVisibleAnswerV1 {
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub fn terminal_correlation_digest(&self) -> Digest32 {
        self.terminal_correlation_digest
    }
    pub fn terminal_payload_digest(&self) -> Digest32 {
        self.terminal_payload_digest
    }
    pub fn item_id(&self) -> &StableId {
        &self.item_id
    }
    /// Exact bounded projection: thread, turn, item, explicit phase, original
    /// UTF-8 text and observed completion time. It is not merged delta output.
    pub fn message_payload(&self) -> &[u8] {
        &self.message_payload
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

pub(super) struct PendingPassiveAnswer {
    item_id: StableId,
    message_payload: Vec<u8>,
}

impl PendingPassiveAnswer {
    pub(super) fn bytes(&self) -> usize {
        self.message_payload.len()
    }

    pub(super) fn settle(
        self,
        request_digest: Digest32,
        terminal_correlation_digest: Digest32,
        terminal_payload_digest: Digest32,
    ) -> Result<NativePassiveVisibleAnswerV1> {
        if request_digest.is_zero()
            || terminal_correlation_digest.is_zero()
            || terminal_payload_digest.is_zero()
        {
            return Err(
                "passive answer requires the actual request and terminal identities".into(),
            );
        }
        let profile_digest = profile_digest();
        let digest = Digest32::of_parts(&[
            b"hepta.native.passive-visible-answer.v1\0",
            profile_digest.as_array(),
            request_digest.as_array(),
            terminal_correlation_digest.as_array(),
            terminal_payload_digest.as_array(),
            Digest32::of_bytes(&self.message_payload).as_array(),
        ]);
        Ok(NativePassiveVisibleAnswerV1 {
            profile_digest,
            request_digest,
            terminal_correlation_digest,
            terminal_payload_digest,
            item_id: self.item_id,
            message_payload: Arc::from(self.message_payload),
            digest,
        })
    }
}

/// Metadata is independently bounded. Refusal only suppresses the optional
/// projection; the original transport observer still handles every event.
pub(super) struct PassiveAnswerCapture {
    answer: Option<PendingPassiveAnswer>,
    completed_items: BTreeSet<StableId>,
    refused: bool,
}

impl PassiveAnswerCapture {
    pub(super) fn new() -> Self {
        Self {
            answer: None,
            completed_items: BTreeSet::new(),
            refused: false,
        }
    }

    fn refuse(&mut self) {
        self.answer = None;
        self.refused = true;
    }

    pub(super) fn observe(
        &mut self,
        observed: &RemoteAppServerObservedEvent,
        binding: &CodexTurnBinding,
    ) {
        if self.refused {
            return;
        }
        let AppServerEvent::ServerNotification(notification) = observed.event() else {
            return;
        };
        if let ServerNotification::AgentMessageDelta(delta) = notification.as_ref()
            && delta.thread_id == binding.intent.thread_id.as_str()
            && delta.turn_id == binding.turn_id.as_str()
            && self
                .answer
                .as_ref()
                .is_some_and(|answer| answer.item_id.as_str() == delta.item_id)
        {
            // Only late events actually observed before the terminal cut are
            // knowable here. Even an identical completed-item retransmission
            // refuses the target; no "last answer wins" rule is used.
            self.refuse();
            return;
        }
        let ServerNotification::ItemCompleted(completed) = notification.as_ref() else {
            return;
        };
        let ThreadItem::AgentMessage {
            id, text, phase, ..
        } = &completed.item
        else {
            return;
        };
        if completed.thread_id != binding.intent.thread_id.as_str()
            || completed.turn_id != binding.turn_id.as_str()
        {
            return;
        }
        let parsed = (|| -> Result<Option<PendingPassiveAnswer>> {
            // Validates the original connection, protocol, version and home.
            adapt_observed_event(&binding.intent, &binding.turn_id, observed)?;
            let item_id = StableId::with_profile(id, codex_hepta_types::IdProfileV1::Stable)?;
            if self.completed_items.len() >= MAX_COMPLETED_AGENT_ITEMS
                || !self.completed_items.insert(item_id.clone())
                || completed.completed_at_ms < 0
            {
                return Err("ambiguous or oversized passive item history".into());
            }
            match serde_json::to_value(phase)? {
                Value::String(value) if value == "commentary" => return Ok(None),
                Value::String(value) if value == "final_answer" => {}
                _ => return Err("passive answer requires explicit visible phases".into()),
            }
            if self.answer.is_some() || text.is_empty() || text.len() > MAX_TEXT_BYTES {
                return Err("passive final answer is ambiguous, empty or oversized".into());
            }
            let message_payload = serde_json::to_vec(&(
                &completed.thread_id,
                &completed.turn_id,
                item_id.as_str(),
                "final_answer",
                text,
                completed.completed_at_ms,
            ))?;
            if message_payload.len() > MAX_PROJECTION_BYTES {
                return Err("passive visible projection exceeds its encoded byte limit".into());
            }
            Ok(Some(PendingPassiveAnswer {
                item_id,
                message_payload,
            }))
        })();
        match parsed {
            Ok(Some(answer)) => self.answer = Some(answer),
            Ok(None) => {}
            Err(_) => self.refuse(),
        }
    }

    pub(super) fn finish(self) -> Option<PendingPassiveAnswer> {
        if self.refused { None } else { self.answer }
    }
}
