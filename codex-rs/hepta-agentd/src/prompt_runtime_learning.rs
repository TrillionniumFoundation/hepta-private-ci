//! Original Prompt atomic writer holds one immutable learning intent per attempt.
//! A pending intent is not a Ledger ACK and never permits another provider call.
use codex_hepta_codex_adapter::PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1;
use codex_hepta_learning_ledger::AppendReceipt;

use super::*;

#[path = "prompt_runtime_learning_decision.rs"]
mod decision;
#[path = "prompt_runtime_learning_outcome.rs"]
mod outcome;
#[path = "prompt_runtime_learning_record.rs"]
mod record;
#[path = "prompt_runtime_learning_signed.rs"]
mod signed;
pub(crate) use record::StoredCanonicalLearningIntent;

pub(super) const LEARNING_INTENT_RUNTIME_SCHEMA: u32 = 8;

impl AgentdPromptRuntimeOwner {
    pub(crate) fn canonical_learning_intent(
        &self,
        run_id: &str,
        host_attempt_id: &str,
    ) -> Result<Option<StoredCanonicalLearningIntent>, AgentdPromptRuntimeError> {
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        self.ensure_available()?;
        validate_state(&state)?;
        let value = state.canonical_learning.get(host_attempt_id).cloned();
        if value.as_ref().is_some_and(|value| value.run_id() != run_id) {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        Ok(value)
    }

    /// Called only after the runtime verifies its current owners and both
    /// Observer signatures. A failure here prevents the following Ledger CAS.
    pub(crate) fn persist_canonical_learning_intent(
        &self,
        value: StoredCanonicalLearningIntent,
    ) -> Result<StoredCanonicalLearningIntent, AgentdPromptRuntimeError> {
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 || self.store.is_none() {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        value.validate()?;
        if value.acknowledgement()?.is_some() {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        self.commit_state(|state| {
            if let Some(original) = state.canonical_learning.get(value.attempt_id()) {
                if !original.same_intent(&value) {
                    return Err(AgentdPromptRuntimeError::StageConflict);
                }
                // Preserve the first verified clock. A retry cannot renew it.
                return Ok(original.clone());
            }
            if state.canonical_learning.len() >= MAX_TERMINAL_RECORDS {
                return Err(AgentdPromptRuntimeError::CapacityExceeded);
            }
            state
                .canonical_learning
                .insert(value.attempt_id().to_owned(), value.clone());
            state.learning_intent_schema = true;
            Ok(value)
        })
    }

    pub(crate) fn acknowledge_canonical_learning_intent(
        &self,
        original: &StoredCanonicalLearningIntent,
        append: &AppendReceipt,
    ) -> Result<(), AgentdPromptRuntimeError> {
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 || self.store.is_none() {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        self.commit_state(|state| {
            let stored = state
                .canonical_learning
                .get(original.attempt_id())
                .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
            if stored != original {
                // A previously stored ACK may be read, never silently replaced.
                if !stored.same_persisted_intent(original) || stored.acknowledgement()?.is_none() {
                    return Err(AgentdPromptRuntimeError::StageConflict);
                }
            }
            let next = stored.with_acknowledgement(append)?;
            state
                .canonical_learning
                .insert(original.attempt_id().to_owned(), next);
            Ok(())
        })
    }
}

pub(super) fn validate_learning_state(
    state: &PromptRuntimeState,
) -> Result<(), AgentdPromptRuntimeError> {
    if state.canonical_learning.len() > MAX_TERMINAL_RECORDS
        || (!state.learning_intent_schema && !state.canonical_learning.is_empty())
        || (state.learning_intent_schema
            && (!state.canonical_schema
                || !state.completed_output_schema
                || !state.policy_ack_schema))
    {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    for (key, intent) in &state.canonical_learning {
        intent.validate()?;
        let dispatch = state
            .dispatch_records
            .get(key)
            .ok_or(AgentdPromptRuntimeError::CorruptState)?;
        let terminal = state
            .terminal_records
            .get(key)
            .ok_or(AgentdPromptRuntimeError::CorruptState)?;
        let checkpoint = state
            .canonical_runs
            .get(&dispatch_key(dispatch))
            .ok_or(AgentdPromptRuntimeError::CorruptState)?;
        if key != intent.attempt_id()
            || terminal.completed_output.is_none()
            || terminal.outcome != PromptRuntimeTerminalOutcomeV1::Delivered
            || !terminal_matches_dispatch(terminal, dispatch)
            || terminal.observed_unix_ms > intent.observed_unix_ms()
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        checkpoint.require_learning_intent(intent)?;
    }
    Ok(())
}
