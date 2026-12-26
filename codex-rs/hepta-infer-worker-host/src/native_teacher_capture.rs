//! Optional finite-action labels from this worker's actual visible final answer.
//! This is transport provenance, not teacher correctness, a signed training row,
//! hidden reasoning, complete tool trajectories or a current use permission.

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
use serde::Deserialize;
use serde_json::Value;

use super::CodexTurnBinding;
use super::Result;

/// Ordered 2..=16 actions frozen before admission and the physical turn/start.
/// IDs use at most 32 ASCII identifier bytes, keeping the schema below 1 KiB.
#[derive(Clone, Debug)]
pub struct NativeTeacherProfileV1 {
    actions: Vec<StableId>,
    schema: Value,
    digest: Digest32,
}

impl NativeTeacherProfileV1 {
    pub fn new(actions: Vec<StableId>) -> Result<Self> {
        if !(2..=16).contains(&actions.len())
            || actions.iter().collect::<BTreeSet<_>>().len() != actions.len()
            || actions.iter().any(|id| {
                id.as_str().len() > 32
                    || !id.as_str().bytes().all(|byte| {
                        byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.')
                    })
            })
        {
            return Err("invalid native teacher action profile".into());
        }
        let schema = serde_json::json!({
            "type": "object",
            "properties": {"action_id": {"type": "string", "enum": actions.iter().map(StableId::as_str).collect::<Vec<_>>() }},
            "required": ["action_id"],
            "additionalProperties": false,
        });
        let digest = Digest32::of_parts(&[
            b"hepta.native.teacher-profile.v1\0",
            &serde_json::to_vec(&schema)?,
        ]);
        Ok(Self {
            actions,
            schema,
            digest,
        })
    }

    pub fn action_ids(&self) -> &[StableId] {
        &self.actions
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub(super) fn output_schema(&self) -> &Value {
        &self.schema
    }
}

/// Privately created only after the original successful durable native settle.
/// The action is the external visible answer, never the earlier policy Decision.
#[derive(Clone, Debug)]
pub struct NativeVisibleTeacherAnswerV1 {
    profile_digest: Digest32,
    request_digest: Digest32,
    terminal_correlation_digest: Digest32,
    item_id: StableId,
    action_id: StableId,
    message_payload: Arc<[u8]>,
    digest: Digest32,
}

impl NativeVisibleTeacherAnswerV1 {
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub fn terminal_correlation_digest(&self) -> Digest32 {
        self.terminal_correlation_digest
    }
    pub fn item_id(&self) -> &StableId {
        &self.item_id
    }
    pub fn action_id(&self) -> &StableId {
        &self.action_id
    }
    /// Bounded exact visible projection: thread, turn, item, phase, text, time.
    /// Other item metadata and intermediate deltas are deliberately not claimed.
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

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct VisibleChoice {
    action_id: String,
}

pub(super) struct PendingTeacherAnswer {
    profile_digest: Digest32,
    item_id: StableId,
    action_id: StableId,
    message_payload: Vec<u8>,
}

impl PendingTeacherAnswer {
    pub(super) fn bytes(&self) -> usize {
        self.message_payload.len()
    }

    pub(super) fn settle(
        self,
        profile: &NativeTeacherProfileV1,
        request_digest: Digest32,
        terminal_correlation_digest: Digest32,
    ) -> Result<NativeVisibleTeacherAnswerV1> {
        if self.profile_digest != profile.digest() {
            return Err("native teacher profile changed before capture".into());
        }
        let digest = Digest32::of_parts(&[
            b"hepta.native.visible-teacher-answer.v1\0",
            self.profile_digest.as_array(),
            request_digest.as_array(),
            terminal_correlation_digest.as_array(),
            Digest32::of_bytes(&self.message_payload).as_array(),
        ]);
        Ok(NativeVisibleTeacherAnswerV1 {
            profile_digest: self.profile_digest,
            request_digest,
            terminal_correlation_digest,
            item_id: self.item_id,
            action_id: self.action_id,
            message_payload: Arc::from(self.message_payload),
            digest,
        })
    }
}

/// Local to one physical observation loop. Invalid or duplicate final messages
/// suppress the optional label without changing the ordinary model result.
pub(super) struct TeacherAnswerCapture<'a> {
    profile: &'a NativeTeacherProfileV1,
    answer: Option<PendingTeacherAnswer>,
    refused: bool,
}

impl<'a> TeacherAnswerCapture<'a> {
    pub(super) fn new(profile: &'a NativeTeacherProfileV1) -> Self {
        Self {
            profile,
            answer: None,
            refused: false,
        }
    }

    pub(super) fn observe(
        &mut self,
        observed: &RemoteAppServerObservedEvent,
        binding: &CodexTurnBinding,
    ) {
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
            self.answer = None;
            self.refused = true;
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
        // A completed final item cannot later acquire another completion or
        // phase. Keep this rejection latched even if a later valid item arrives.
        if self
            .answer
            .as_ref()
            .is_some_and(|answer| answer.item_id.as_str() == id)
        {
            self.answer = None;
            self.refused = true;
            return;
        }
        // Use the protocol type's own wire spelling, without inventing another
        // phase enum or accepting a missing/unknown phase as a final answer.
        if !matches!(serde_json::to_value(phase), Ok(Value::String(value)) if value == "final_answer")
        {
            return;
        }
        let parsed = (|| -> Result<PendingTeacherAnswer> {
            // The adapter validates connection/version/home even for a nonterminal.
            adapt_observed_event(&binding.intent, &binding.turn_id, observed)?;
            if self.refused
                || self.answer.is_some()
                || text.len() > 1024
                || completed.completed_at_ms < 0
            {
                return Err("native teacher final answer is ambiguous or oversized".into());
            }
            let choice: VisibleChoice = serde_json::from_str(text)?;
            let action_id = self
                .profile
                .actions
                .iter()
                .find(|id| id.as_str() == choice.action_id)
                .ok_or("native teacher answer is outside the frozen action schema")?
                .clone();
            let item_id = StableId::with_profile(id, codex_hepta_types::IdProfileV1::Stable)?;
            let message_payload = serde_json::to_vec(&(
                &completed.thread_id,
                &completed.turn_id,
                item_id.as_str(),
                "final_answer",
                text,
                completed.completed_at_ms,
            ))?;
            if message_payload.len() > 8192 {
                return Err("native teacher visible projection is oversized".into());
            }
            Ok(PendingTeacherAnswer {
                profile_digest: self.profile.digest(),
                item_id,
                action_id,
                message_payload,
            })
        })();
        match parsed {
            Ok(answer) => self.answer = Some(answer),
            Err(_) => {
                self.answer = None;
                self.refused = true;
            }
        }
    }

    pub(super) fn finish(self) -> Option<PendingTeacherAnswer> {
        if self.refused { None } else { self.answer }
    }
}
