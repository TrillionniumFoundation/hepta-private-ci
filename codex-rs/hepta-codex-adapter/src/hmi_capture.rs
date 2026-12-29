//! Immutable observation of a completed text turn on the current HMI channel.
//!
//! This type records transport provenance only. It is neither a source-use grant,
//! a user-display receipt, an independent task score, nor a complete model prompt.
//! Persisted JSON remains data: it cannot deserialize into this owner-minted type.

use std::collections::BTreeSet;

use super::*;

#[derive(Debug, Default)]
pub(super) struct CaptureState {
    input_sha256: Option<String>,
    disqualified: bool,
    final_items: BTreeSet<String>,
    observed_items: BTreeSet<String>,
}

impl CaptureState {
    pub(super) fn observe_input(
        &mut self,
        content: &[UserInput],
        expected_digest: &str,
        previous_turn: Option<&str>,
        turn_id: &str,
    ) {
        if turn_id.is_empty()
            || turn_id.len() > 4096
            || previous_turn.is_some_and(|previous| previous != turn_id)
        {
            self.disqualified = true;
        }
        let digest = match content {
            [
                UserInput::Text {
                    text,
                    text_elements,
                },
            ] if text_elements.is_empty() => text_input_and_digest(text).map(|(_, digest)| digest),
            _ => Err(HmiError::Invalid(
                "observed input is not the submitted text",
            )),
        };
        match digest {
            Ok(digest) if digest == expected_digest => {
                if self.input_sha256.as_ref().is_some_and(|old| old != &digest) {
                    self.disqualified = true;
                }
                self.input_sha256 = Some(digest);
            }
            _ => self.disqualified = true,
        }
    }

    fn remember_item(&mut self, item_id: &str) -> bool {
        if item_id.is_empty()
            || item_id.len() > 256
            || (!self.observed_items.contains(item_id) && self.observed_items.len() >= MAX_ITEMS)
        {
            self.disqualified = true;
            return false;
        }
        self.observed_items.insert(item_id.to_string());
        true
    }

    pub(super) fn observe_started(&mut self, item_id: &str) {
        if self.remember_item(item_id) {
            self.final_items.remove(item_id);
        }
    }

    pub(super) fn observe_text(&mut self, item_id: &str, final_text: bool) {
        if !self.remember_item(item_id) {
            return;
        }
        if final_text {
            self.final_items.insert(item_id.to_string());
        } else {
            self.final_items.remove(item_id);
        }
    }
}

/// One complete AgentMessage item, in the adapter's first-text-observed order.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct HmiObservedTextItemV1 {
    item_id: String,
    text: String,
}

impl HmiObservedTextItemV1 {
    pub fn item_id(&self) -> &str {
        &self.item_id
    }

    pub fn text(&self) -> &str {
        &self.text
    }
}

/// Created only by a live request handle reading its private observed state.
///
/// Repeated captures retain their origin/content identity. Later source use must
/// still go through the actual source owner's current Replay authorization.
/// Neither Clone nor serialization extends that permission.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct HmiObservedTextTurnV1 {
    schema: &'static str,
    #[serde(serialize_with = "serialize_digest")]
    origin_id: Digest32,
    #[serde(serialize_with = "serialize_digest")]
    content_digest: Digest32,
    #[serde(serialize_with = "serialize_digest")]
    observation_digest: Digest32,
    binding: HmiBindingV1,
    scope: HmiOutputScopeV1,
    input_payload_sha256: String,
    submitted_text: String,
    items: Vec<HmiObservedTextItemV1>,
    output_text: String,
}

impl HmiObservedTextTurnV1 {
    pub fn origin_id(&self) -> &Digest32 {
        &self.origin_id
    }

    pub fn content_digest(&self) -> &Digest32 {
        &self.content_digest
    }

    pub fn observation_digest(&self) -> &Digest32 {
        &self.observation_digest
    }

    pub fn binding(&self) -> &HmiBindingV1 {
        &self.binding
    }

    pub fn scope(&self) -> &HmiOutputScopeV1 {
        &self.scope
    }

    pub fn input_payload_sha256(&self) -> &str {
        &self.input_payload_sha256
    }

    pub fn submitted_text(&self) -> &str {
        &self.submitted_text
    }

    pub fn items(&self) -> &[HmiObservedTextItemV1] {
        &self.items
    }

    pub fn output_text(&self) -> &str {
        &self.output_text
    }
}

impl HmiRequestsV1 {
    /// Capture this exact terminal scope while its observed owner is current.
    ///
    /// Only a text-only submission whose actual UserMessage was observed and
    /// whose AgentMessage items all received final text is eligible. A public
    /// caller-created HmiEventV1 cannot supply or replace that private evidence.
    /// The operation performs no model call, storage write, or utility scoring.
    pub fn capture_observed_text_turn(
        &self,
        expected_scope: &HmiOutputScopeV1,
        request_id: &str,
        submitted_text: &str,
    ) -> Result<HmiObservedTextTurnV1, HmiError> {
        let client_id = self.client_message_id(request_id)?;
        let (_, input_digest) = text_input_and_digest(submitted_text)?;
        let state = self.shared.state.lock().map_err(|_| HmiError::Fenced)?;
        let current_scope = output_scope(&self.shared, &state);
        if state.fenced
            || !state.output_enabled
            || state.cancel_requested
            || *expected_scope != current_scope
        {
            return Err(HmiError::Fenced);
        }
        if state.pending.as_ref() != Some(&(client_id.clone(), input_digest.clone()))
            || state.capture.disqualified
            || state.capture.input_sha256.as_ref() != Some(&input_digest)
        {
            return Err(HmiError::Identity);
        }
        let Some(HmiEventV1 {
            scope,
            kind: HmiEventKindV1::Terminal { outcome },
        }) = &state.terminal
        else {
            return Err(HmiError::Invalid("completed observed text required"));
        };
        if *scope != current_scope
            || outcome.status != HmiTerminalStatusV1::Completed
            || outcome.error.is_some()
        {
            return Err(HmiError::Invalid("completed observed text required"));
        }
        let turn_id = state
            .active_turn
            .as_deref()
            .filter(|id| !id.is_empty() && id.len() <= 4096)
            .ok_or(HmiError::Identity)?;
        if state.items.is_empty()
            || state.items.len() > MAX_ITEMS
            || state.capture.final_items.len() != state.items.len()
            || state.capture.observed_items.len() != state.items.len()
            || state.items.iter().any(|(id, _)| {
                id.is_empty() || id.len() > 256 || !state.capture.final_items.contains(id)
            })
            || outcome.generated_text.trim().is_empty()
            || outcome.generated_text.len() > MAX_TEXT_BYTES + MAX_ITEMS - 1
        {
            return Err(HmiError::Invalid("complete final text items required"));
        }
        let items = state
            .items
            .iter()
            .map(|(item_id, text)| HmiObservedTextItemV1 {
                item_id: item_id.clone(),
                text: text.clone(),
            })
            .collect::<Vec<_>>();
        let binding = self.shared.binding.clone();
        let origin_id = encoded_digest(&(
            "hepta.hmi.observed-text-origin.v1",
            &binding.principal_id,
            &binding.device_id,
            &binding.logical_session_id,
            &binding.thread_id,
            &binding.app_server_session_id,
            &client_id,
            turn_id,
        ))?;
        let content_digest = encoded_digest(&(
            "hepta.hmi.observed-text-content.v1",
            origin_id.to_string(),
            &input_digest,
            submitted_text,
            &items,
            &outcome.generated_text,
        ))?;
        let observation_digest = encoded_digest(&(
            "hepta.hmi.observed-text-provenance.v1",
            origin_id.to_string(),
            content_digest.to_string(),
            &binding,
            &current_scope,
        ))?;
        Ok(HmiObservedTextTurnV1 {
            schema: "hepta.hmi.observed-text-turn.v1",
            origin_id,
            content_digest,
            observation_digest,
            binding,
            scope: current_scope,
            input_payload_sha256: input_digest,
            submitted_text: submitted_text.to_string(),
            items,
            output_text: outcome.generated_text.clone(),
        })
    }
}

fn encoded_digest(value: &impl Serialize) -> Result<Digest32, HmiError> {
    let bytes = serde_json::to_vec(value).map_err(|error| HmiError::Protocol(error.to_string()))?;
    Ok(Digest32::of_bytes(&bytes))
}

fn serialize_digest<S: serde::Serializer>(
    value: &Digest32,
    serializer: S,
) -> Result<S::Ok, S::Error> {
    serializer.collect_str(value)
}
