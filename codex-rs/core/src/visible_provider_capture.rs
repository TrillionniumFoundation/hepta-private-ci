//! Optional host-local observations from an existing user's provider attempt.
//!
//! Installing this handle in a thread's ExtensionData makes Turn requests use
//! HTTP and suppresses WebSocket prewarm. Captured sends use the existing policy
//! single-attempt boundary; outer retries remain separate physical attempts. It does not grant any source,
//! Replay, training, Cell, or FinalUse permission. The ordinary request is not
//! rewritten and no second teacher request is sent. Input comes only from the
//! real host UserInput record/emit caller, matched by its request item id and
//! exact content/position. Role=user and caller-authored metadata are not proof
//! of submitted input. One explicit assistant FinalAnswer is retained.
//! The full encoded request is hashed, never retained. Ephemeral-input attempts
//! are excluded. This is volatile material, not a durable terminal receipt.

use std::collections::VecDeque;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_api::ResponseEvent;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use codex_protocol::models::ContentItem;
use codex_protocol::models::MessagePhase;
use codex_protocol::models::ResponseItem;
use futures::future::BoxFuture;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::model_provider_policy::ModelProviderPolicyContext;

#[path = "visible_provider_input.rs"]
mod input;
use input::SubmittedUserInput;

#[path = "visible_provider_tool_input.rs"]
mod tool_input;
pub use tool_input::ProviderToolInputV1;
pub(crate) use tool_input::VisibleProviderSourceIdentity;

const MAX_RECORDS: usize = 32;
const MAX_ENCODED_BODY_BYTES: usize = 1024 * 1024;
const MAX_TEXT_BYTES: usize = 64 * 1024;
const MAX_ITEMS: usize = 256;
const MAX_ID_BYTES: usize = 256;

/// A bounded, explicitly installed observation owner. The default thread has
/// none. Hosts may insert a clone through CodexThread::thread_extension_data().
/// Removing it prevents new admissions; already admitted captures may complete.
/// Pending and completed share the configured slot cap. There is additionally
/// one latest submitted-input source (64 KiB); each slot may retain one prior
/// source and 64 KiB of final text. Source Arcs share immutable bytes. Arcs taken
/// by callers are outside this owner's cap. This is not a process RSS bound.
#[derive(Clone)]
pub struct VisibleProviderCaptureV1 {
    state: Arc<Mutex<CaptureState>>,
}

struct CaptureState {
    enabled: bool,
    capacity: usize,
    pending: usize,
    records: VecDeque<Arc<VisibleProviderRecordV1>>,
    refused: u64,
    source: Option<Arc<SubmittedUserInput>>,
}

/// Private-constructor evidence of physical host observation, with no authority.
/// Serialization is for historical material only; there is no Deserialize or
/// public constructor that can turn cold JSON into this live host value.
#[derive(Serialize)]
pub struct VisibleProviderRecordV1 {
    schema: &'static str,
    binding: VisibleProviderBindingV1,
    encoded_body_sha256: String,
    #[serde(serialize_with = "serialize_source")]
    input_source: Arc<SubmittedUserInput>,
    input_item_index: usize,
    final_item_id: String,
    final_text: Vec<String>,
    response_id: String,
    end_turn: Option<bool>,
}

/// These are the actual host-prepared, admitted physical-attempt identifiers.
/// They are readable metadata, not signed source-use grants.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct VisibleProviderBindingV1 {
    pub attempt_id: String,
    pub request_binding_id: String,
    pub thread_id: String,
    pub turn_id: String,
    pub provider_selector_sha256: String,
    pub logical_request_sha256: String,
    pub wire_semantic_sha256: String,
}

impl fmt::Debug for VisibleProviderCaptureV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("VisibleProviderCaptureV1")
            .finish_non_exhaustive()
    }
}

impl VisibleProviderRecordV1 {
    pub fn binding(&self) -> &VisibleProviderBindingV1 {
        &self.binding
    }
    pub fn encoded_body_sha256(&self) -> &str {
        &self.encoded_body_sha256
    }
    /// Text recorded from the host's UserInput caller, not all role=user context.
    /// Record/emit returning does not prove durable persistence or UI delivery.
    pub fn user_text(&self) -> &[String] {
        &self.input_source.text
    }
    pub fn input_request_item_id(&self) -> &str {
        &self.input_source.request_item_id
    }
    pub fn input_item_index(&self) -> usize {
        self.input_item_index
    }
    pub fn final_item_id(&self) -> &str {
        &self.final_item_id
    }
    pub fn final_text(&self) -> &[String] {
        &self.final_text
    }
    pub fn response_id(&self) -> &str {
        &self.response_id
    }
    pub fn end_turn(&self) -> Option<bool> {
        self.end_turn
    }
}

impl VisibleProviderCaptureV1 {
    pub fn new(capacity: usize) -> Result<Self, &'static str> {
        if !(1..=MAX_RECORDS).contains(&capacity) {
            return Err("visible provider capture capacity must be in 1..=32");
        }
        Ok(Self {
            state: Arc::new(Mutex::new(CaptureState {
                enabled: true,
                capacity,
                pending: 0,
                records: VecDeque::new(),
                refused: 0,
                source: None,
            })),
        })
    }

    pub fn take(&self) -> Option<Arc<VisibleProviderRecordV1>> {
        self.state.lock().ok()?.records.pop_front()
    }

    pub fn completed_count(&self) -> usize {
        self.state
            .lock()
            .map_or(/*default*/ 0, |state| state.records.len())
    }

    pub fn refusal_count(&self) -> u64 {
        self.state
            .lock()
            .map_or(/*default*/ 0, |state| state.refused)
    }

    /// Stop optional observation, discard retained material, and reject output
    /// from already admitted attempts. Their slots remain held until completion
    /// or Drop. This does not cancel the user's provider attempt or revoke any
    /// previously exported material.
    pub fn stop(&self) -> Result<(), &'static str> {
        let mut state = self.state.lock().map_err(|_| "capture owner unavailable")?;
        state.enabled = false;
        state.source = None;
        state.records.clear();
        Ok(())
    }

    /// Re-enable this same observation owner only after old attempts settle.
    /// No submitted-input source is carried over from the stopped interval.
    pub fn restart(&self) -> Result<(), &'static str> {
        let mut state = self.state.lock().map_err(|_| "capture owner unavailable")?;
        if state.enabled || state.pending != 0 {
            return Err("capture owner is active or still has pending attempts");
        }
        state.enabled = true;
        Ok(())
    }

    /// Resource accounting only; this is not source-use or write authority.
    pub fn pending_count(&self) -> Result<usize, &'static str> {
        self.state
            .lock()
            .map(|state| state.pending)
            .map_err(|_| "capture owner unavailable")
    }

    pub(crate) fn for_turn(context: Option<&ModelProviderPolicyContext<'_>>) -> Option<Arc<Self>> {
        let capture = context
            .filter(|context| context.request_kind == ModelProviderRequestKind::Turn)?
            .thread_store
            .get::<Self>()?;
        let enabled = capture.state.lock().ok()?.enabled;
        enabled.then_some(capture)
    }

    // Only Session::record_user_prompt_and_emit_turn_item calls this, after its
    // original record/emit/materialization calls return. Those APIs return no
    // durable ACK; this is submitted material, not a persistence claim.
    pub(crate) fn record_submitted_input(
        &self,
        thread_id: &str,
        turn_id: &str,
        item: &ResponseItem,
    ) {
        let Ok(mut state) = self.state.lock() else {
            return;
        };
        state.source = None;
        if !state.enabled || state.pending + state.records.len() >= state.capacity {
            return;
        }
        state.source = SubmittedUserInput::from_submitted(thread_id, turn_id, item).map(Arc::new);
    }

    // Only the real HTTP Allow branch calls this, using its own prepared input.
    pub(crate) fn admit(
        &self,
        input: ModelProviderInvocationInput<'_>,
        request: &[ResponseItem],
    ) -> Option<Arc<PendingVisibleAttempt>> {
        if input.request_kind != ModelProviderRequestKind::Turn
            || input.transport != ModelProviderTransport::Http
            || !input.generate
            || request.len() > MAX_ITEMS
            || input.ephemeral_input_sha256.is_some()
            || input.ephemeral_input_witness_sha256.is_some()
            || [
                input.attempt_id,
                input.request_binding_id,
                input.thread_id,
                input.turn_id,
            ]
            .iter()
            .any(|value| value.is_empty() || value.len() > MAX_ID_BYTES)
        {
            return None;
        }
        let mut state = self.state.lock().ok()?;
        if !state.enabled {
            return None;
        }
        if state.pending + state.records.len() >= state.capacity {
            state.refused = state.refused.saturating_add(/*rhs*/ 1);
            return None;
        }
        let source = Arc::clone(state.source.as_ref()?);
        if source.thread_id != input.thread_id || source.turn_id != input.turn_id {
            return None;
        }
        let mut input_item_index = None;
        let mut content_matches = 0usize;
        for (index, item) in request.iter().enumerate() {
            let matches_content = source.matches_content(item);
            if matches_content {
                content_matches += 1;
            }
            if item
                .id()
                .is_some_and(|id| id.as_str() == source.request_item_id)
            {
                if input_item_index.is_some() || !matches_content {
                    return None;
                }
                input_item_index = Some(index);
            }
        }
        if content_matches != 1 {
            return None;
        }
        let input_item_index = input_item_index?;
        state.pending += 1;
        Some(Arc::new(PendingVisibleAttempt {
            owner: self.clone(),
            input_item_index,
            binding: VisibleProviderBindingV1 {
                attempt_id: input.attempt_id.to_owned(),
                request_binding_id: input.request_binding_id.to_owned(),
                thread_id: input.thread_id.to_owned(),
                turn_id: input.turn_id.to_owned(),
                provider_selector_sha256: input.provider_config_sha256.as_str().to_owned(),
                logical_request_sha256: input.logical_request_sha256.as_str().to_owned(),
                wire_semantic_sha256: input.wire_semantic_sha256.as_str().to_owned(),
            },
            state: Mutex::new(PendingState {
                source: Some(source),
                ..PendingState::default()
            }),
        }))
    }
}

fn serialize_source<S: serde::Serializer>(
    source: &Arc<SubmittedUserInput>,
    serializer: S,
) -> Result<S::Ok, S::Error> {
    source.as_ref().serialize(serializer)
}

#[derive(Default)]
struct PendingState {
    source: Option<Arc<SubmittedUserInput>>,
    encoded_body_sha256: Option<String>,
    final_item: Option<(String, Vec<String>)>,
    invalid: bool,
    completed: bool,
}

pub(crate) struct PendingVisibleAttempt {
    owner: VisibleProviderCaptureV1,
    input_item_index: usize,
    binding: VisibleProviderBindingV1,
    state: Mutex<PendingState>,
}

impl PendingVisibleAttempt {
    fn observe_body(&self, body: &[u8]) {
        let Ok(mut state) = self.state.lock() else {
            return;
        };
        if state.invalid || state.completed {
            return;
        }
        if state.encoded_body_sha256.is_some() || body.len() > MAX_ENCODED_BODY_BYTES {
            state.invalid = true;
            return;
        }
        let checked = (|| {
            let source = state.source.as_ref()?;
            let value: serde_json::Value = serde_json::from_slice(body).ok()?;
            let items = value.get("input")?.as_array()?;
            if items.len() > MAX_ITEMS {
                return None;
            }
            let item = items.get(self.input_item_index)?;
            if item.get("id")?.as_str()? != source.request_item_id
                || !source.matches_encoded_content(item)
                || items
                    .iter()
                    .filter(|item| {
                        item.get("id").and_then(serde_json::Value::as_str)
                            == Some(source.request_item_id.as_str())
                    })
                    .count()
                    != 1
                || items
                    .iter()
                    .filter(|item| source.matches_encoded_content(item))
                    .count()
                    != 1
            {
                return None;
            }
            Some(format!("{:x}", Sha256::digest(body)))
        })();
        state.invalid |= checked.is_none();
        state.encoded_body_sha256 = checked;
    }

    pub(crate) fn observe_event(&self, event: &ResponseEvent) {
        let Ok(mut state) = self.state.lock() else {
            return;
        };
        if state.invalid || state.completed {
            return;
        }
        if state.final_item.is_some()
            && matches!(
                event,
                ResponseEvent::OutputItemDone(_)
                    | ResponseEvent::OutputItemAdded(_)
                    | ResponseEvent::OutputTextDelta(_)
                    | ResponseEvent::ToolCallInputDelta { .. }
            )
        {
            state.invalid = true;
            return;
        }
        let ResponseEvent::OutputItemDone(ResponseItem::Message {
            id,
            role,
            content,
            phase: Some(MessagePhase::FinalAnswer),
            ..
        }) = event
        else {
            return;
        };
        let Some(id) = id else {
            state.invalid = true;
            return;
        };
        if role != "assistant"
            || id.is_empty()
            || id.len() > MAX_ID_BYTES
            || content.is_empty()
            || content.len() > MAX_ITEMS
        {
            state.invalid = true;
            return;
        }
        let mut bytes = 0usize;
        let mut text = Vec::new();
        for part in content {
            let ContentItem::OutputText { text: value } = part else {
                state.invalid = true;
                return;
            };
            let Some(total) = bytes.checked_add(value.len()) else {
                state.invalid = true;
                return;
            };
            bytes = total;
            if bytes > MAX_TEXT_BYTES {
                state.invalid = true;
                return;
            }
            text.push(value.clone());
        }
        state.final_item = Some((id.as_str().to_owned(), text));
    }

    // Called only after the original provider terminal lease and any pre-existing
    // observer terminal callback both succeed. No timestamp substitutes for this order.
    pub(crate) fn complete(&self, response_id: &str, end_turn: Option<bool>) {
        let Ok(mut pending) = self.state.lock() else {
            return;
        };
        if pending.completed {
            return;
        }
        pending.completed = true;
        // The mapper can still wait for its consumer after this cut. Release all
        // bounded payload here, even on refusal; a retained completed attempt
        // must not keep source/final bytes outside the owner's slot accounting.
        let source = pending.source.take();
        let body_digest = pending.encoded_body_sha256.take();
        let final_item = pending.final_item.take();
        let Ok(mut owner) = self.owner.state.lock() else {
            return;
        };
        owner.pending -= 1;
        if !owner.enabled
            || pending.invalid
            || response_id.is_empty()
            || response_id.len() > MAX_ID_BYTES
            || end_turn == Some(false)
        {
            owner.refused = owner.refused.saturating_add(/*rhs*/ 1);
            return;
        }
        let (Some(input_source), Some(encoded_body_sha256), Some((final_item_id, final_text))) =
            (source, body_digest, final_item)
        else {
            owner.refused = owner.refused.saturating_add(/*rhs*/ 1);
            return;
        };
        owner.records.push_back(Arc::new(VisibleProviderRecordV1 {
            schema: "hepta.submitted-user-provider-material.deny-all.v1",
            binding: self.binding.clone(),
            encoded_body_sha256,
            input_source,
            input_item_index: self.input_item_index,
            final_item_id,
            final_text,
            response_id: response_id.to_owned(),
            end_turn,
        }));
    }
}

impl Drop for PendingVisibleAttempt {
    fn drop(&mut self) {
        if let Ok(pending) = self.state.lock()
            && !pending.completed
            && let Ok(mut owner) = self.owner.state.lock()
        {
            owner.pending -= 1;
        }
    }
}

/// Private composition of the existing observer and the physical attempt.
pub(crate) struct VisibleBodyObserver {
    pub(crate) previous: Option<Arc<dyn EncodedRequestBodyObserver>>,
    pub(crate) capture: Arc<PendingVisibleAttempt>,
}

impl fmt::Debug for VisibleBodyObserver {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("VisibleBodyObserver")
            .finish_non_exhaustive()
    }
}

impl EncodedRequestBodyObserver for VisibleBodyObserver {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            if let Some(previous) = &self.previous {
                previous.observe_encoded_body(body).await?;
            }
            self.capture.observe_body(body);
            Ok(())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            if let Some(previous) = &self.previous {
                previous.observe_terminal(terminal).await?;
            }
            Ok(())
        })
    }
}

#[derive(Default)]
pub(crate) struct ProviderResponseObservation {
    pub(crate) encoded_request_observer: Option<Arc<dyn EncodedRequestBodyObserver>>,
    pub(crate) visible_capture: Option<Arc<PendingVisibleAttempt>>,
    pub(crate) tool_capture: Option<Arc<crate::tool_attempt_capture::ToolAttemptCaptureV1>>,
}

#[cfg(test)]
#[path = "visible_provider_capture_tests.rs"]
mod tests;
