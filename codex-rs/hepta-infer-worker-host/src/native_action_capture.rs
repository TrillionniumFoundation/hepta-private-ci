//! Physical task-to-choice association from an actual private native capture.
//!
//! The versioned task puts ordered IDs, meanings, instructions and complete input
//! in the real prompt. This is not evidence of when a Rust task object was made,
//! an Agentd predecision signature, source permission, correctness or usefulness.
//! Callers authorize preprocessing first and obtain Memory/ModelUpdate separately.

use std::error::Error;
use std::fmt;

use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use super::NativeObservedTurnV1;
use super::NativeRunOutput;
use super::NativeWorkerConfig;

pub const NATIVE_ACTION_TASK_PROFILE_V1: &str = "hepta.native.two-action-task.v1";
const RECIPE: &str = "Select exactly one ordered candidate using its supplied meaning, the task instruction, and the complete input. Return only one JSON object with the single key action_id and its exact candidate ID string. Do not return a list, explanation, code fence, or additional keys. Candidate order is part of this task.";

pub struct NativeActionOptionV1 {
    pub candidate_id: StableId,
    pub meaning: String,
}

/// Descriptive task data, not authenticated observations or an authority grant.
pub struct NativeActionTaskSpecV1 {
    pub ordered_candidates: [NativeActionOptionV1; 2],
    pub instruction: String,
    pub complete_input: String,
}

/// One immutable interpretation whose complete text must occur in the real call.
/// No Deserialize constructor permits relabeling an existing private capture.
pub struct FrozenNativeActionTaskV1 {
    owner: AgentId,
    generation: u64,
    model: String,
    request_id: StableId,
    candidates: [StableId; 2],
    prompt: String,
    digest: Digest32,
    interpretation_digest: Digest32,
}

pub struct NativeObservedActionChoiceV1 {
    original: NativeObservedTurnV1,
    task_digest: Digest32,
    interpretation_digest: Digest32,
    source_digest: Digest32,
    final_answer_digest: Digest32,
    final_item_id: String,
    action_id: StableId,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeActionCaptureErrorV1 {
    InvalidTask,
    CaptureMismatch,
    UnavailableFinalAnswer,
    InvalidChoice,
}

impl fmt::Display for NativeActionCaptureErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "native action capture: {self:?}")
    }
}

impl Error for NativeActionCaptureErrorV1 {}

type Result<T> = std::result::Result<T, NativeActionCaptureErrorV1>;
use NativeActionCaptureErrorV1 as E;

/// Stable recipe and ordered meanings, for pinning the encoder before examples.
/// This descriptive commitment is neither an observation nor source authority.
pub fn native_action_interpretation_digest_v1(
    ordered_candidates: &[NativeActionOptionV1; 2],
    instruction: &str,
) -> Result<Digest32> {
    if ordered_candidates[0].candidate_id == ordered_candidates[1].candidate_id
        || instruction.is_empty()
        || instruction.len() > 4096
        || ordered_candidates
            .iter()
            .any(|option| option.meaning.is_empty() || option.meaning.len() > 2048)
    {
        return Err(E::InvalidTask);
    }
    let options = ordered_candidates
        .each_ref()
        .map(|option| (option.candidate_id.as_str(), option.meaning.as_str()));
    Ok(Digest32::of_bytes(
        &serde_json::to_vec(&(
            "hepta.native.two-action-task.interpretation.v1",
            NATIVE_ACTION_TASK_PROFILE_V1,
            RECIPE,
            options,
            instruction,
        ))
        .map_err(|_| E::InvalidTask)?,
    ))
}

impl FrozenNativeActionTaskV1 {
    pub fn new(
        config: &NativeWorkerConfig,
        request_id: StableId,
        spec: NativeActionTaskSpecV1,
    ) -> Result<Self> {
        if config.generation == 0
            || config.model.is_empty()
            || config.model.len() > 256
            || spec.complete_input.is_empty()
            || spec.complete_input.len() > 24 * 1024
        {
            return Err(E::InvalidTask);
        }
        let options = spec
            .ordered_candidates
            .each_ref()
            .map(|option| (option.candidate_id.as_str(), option.meaning.as_str()));
        let interpretation_digest =
            native_action_interpretation_digest_v1(&spec.ordered_candidates, &spec.instruction)?;
        let document = serde_json::to_string(&(
            NATIVE_ACTION_TASK_PROFILE_V1,
            request_id.as_str(),
            RECIPE,
            options,
            &spec.instruction,
            &spec.complete_input,
        ))
        .map_err(|_| E::InvalidTask)?;
        let prompt = format!(
            "{RECIPE}\nTask (profile, request_id, recipe, ordered_candidates, instruction, complete_input):\n{document}"
        );
        if prompt.len() > 32768 {
            return Err(E::InvalidTask);
        }
        let digest = Digest32::of_parts(&[
            b"hepta.native.two-action-task.prompt.v1\0",
            prompt.as_bytes(),
        ]);
        Ok(Self {
            owner: config.agent_id.clone(),
            generation: config.generation,
            model: config.model.clone(),
            request_id,
            candidates: spec.ordered_candidates.map(|option| option.candidate_id),
            prompt,
            digest,
            interpretation_digest,
        })
    }

    pub fn request_id(&self) -> &StableId {
        &self.request_id
    }

    pub fn prompt(&self) -> &str {
        &self.prompt
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// Stable across input/request IDs; not a complete encoder/source profile.
    pub fn interpretation_digest(&self) -> Digest32 {
        self.interpretation_digest
    }

    /// Read only the actual live item lifecycle's unique explicitly final message.
    /// Aggregated NativeRunOutput may contain commentary/deltas; it is retained
    /// in the capture digest but never searched or truncated to extract a label.
    pub fn observe(&self, original: &NativeObservedTurnV1) -> Result<NativeObservedActionChoiceV1> {
        let intent = original.binding();
        let physical = intent
            .app_server_binding
            .as_ref()
            .ok_or(E::CaptureMismatch)?;
        let params: TurnStartParams =
            serde_json::from_slice(original.request_payload()).map_err(|_| E::CaptureMismatch)?;
        let output: NativeRunOutput =
            serde_json::from_slice(original.output_payload()).map_err(|_| E::CaptureMismatch)?;
        if original.owner() != &self.owner
            || original.generation() != self.generation
            || physical.agent_generation.get() != self.generation
            || physical.client_user_message_id != self.request_id
            || intent.operation_id.as_str()
                != format!(
                    "native:{}",
                    Digest32::of_bytes(self.request_id.as_str().as_bytes())
                )
            || params.client_user_message_id.as_deref() != Some(self.request_id.as_str())
            || params.thread_id != intent.thread_id.as_str()
            || params.additional_context.is_some()
            || !matches!(params.input.as_slice(), [UserInput::Text { text, text_elements }] if text == &self.prompt && text_elements.is_empty())
            || !output.succeeded()
            || output.model != self.model
            || output.thread_id != intent.thread_id.as_str()
        {
            return Err(E::CaptureMismatch);
        }
        let final_answer = original
            .final_answer()
            .map_err(|_| E::UnavailableFinalAnswer)?;
        if final_answer.thread_id() != output.thread_id
            || final_answer.turn_id() != output.turn_id
            || final_answer.observed_turn_digest() != original.digest()
        {
            return Err(E::UnavailableFinalAnswer);
        }
        let id = final_answer.item_id();
        let text = final_answer.text();
        if id.is_empty() || id.len() > 256 || text.is_empty() || text.len() > 4096 {
            return Err(E::UnavailableFinalAnswer);
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Choice {
            action_id: String,
        }
        let choice: Choice = serde_json::from_str(text).map_err(|_| E::InvalidChoice)?;
        let action_id = StableId::new(choice.action_id).map_err(|_| E::InvalidChoice)?;
        if !self.candidates.contains(&action_id) {
            return Err(E::InvalidChoice);
        }
        let source_bytes = serde_json::to_vec(&(
            "hepta.native.observed-action-choice.v1",
            self.digest.into_array(),
            original.digest().into_array(),
            final_answer.digest().into_array(),
            id,
            text,
            action_id.as_str(),
        ))
        .map_err(|_| E::InvalidChoice)?;
        let source_digest = Digest32::of_bytes(&source_bytes);
        Ok(NativeObservedActionChoiceV1 {
            original: original.clone(),
            task_digest: self.digest,
            interpretation_digest: self.interpretation_digest,
            source_digest,
            final_answer_digest: final_answer.digest(),
            final_item_id: id.to_owned(),
            action_id,
        })
    }
}

impl NativeObservedActionChoiceV1 {
    pub fn native_turn(&self) -> &NativeObservedTurnV1 {
        &self.original
    }
    pub fn task_digest(&self) -> Digest32 {
        self.task_digest
    }
    pub fn interpretation_digest(&self) -> Digest32 {
        self.interpretation_digest
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn final_answer_digest(&self) -> Digest32 {
        self.final_answer_digest
    }
    pub fn final_item_id(&self) -> &str {
        &self.final_item_id
    }
    pub fn action_id(&self) -> &StableId {
        &self.action_id
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
