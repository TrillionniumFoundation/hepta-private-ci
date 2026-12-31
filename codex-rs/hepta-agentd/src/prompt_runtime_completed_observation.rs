//! Sealed physical output read from the original Prompt owner.
//! A completed provider response is not an Objective terminal or a learning label.

use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_evidence::StoredProviderReceipt;

use super::*;

pub(crate) struct OwnedPromptCompletedOutputV1 {
    owner: Weak<AgentdPromptRuntimeOwner>,
    checkpoint: CanonicalRunCheckpoint,
    dispatches: Vec<PromptRuntimeDispatchRecordV1>,
    dispatch: PromptRuntimeDispatchRecordV1,
    terminal: PromptRuntimeTerminalRecordV1,
}

impl AgentdPromptRuntimeOwner {
    pub(crate) fn observe_canonical_completed_output(
        self: &Arc<Self>,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
        host_attempt_id: &str,
    ) -> Result<OwnedPromptCompletedOutputV1, AgentdPromptRuntimeError> {
        if self.store.is_none() {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        self.ensure_available()?;
        validate_state(&state)?;
        let dispatch = state
            .dispatch_records
            .get(host_attempt_id)
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?
            .clone();
        let terminal = state
            .terminal_records
            .get(host_attempt_id)
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?
            .clone();
        let checkpoint = state
            .canonical_runs
            .get(&dispatch_key(&dispatch))
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?
            .clone();
        if terminal.outcome != PromptRuntimeTerminalOutcomeV1::Delivered
            || terminal.completed_output.is_none()
            || !terminal_matches_dispatch(&terminal, &dispatch)
            || terminal.observed_unix_ms < dispatch.dispatched_unix_ms
            || terminal.observed_unix_ms >= checkpoint.stage_deadline_ms
            || checkpoint.run.run_id != record.snapshot.run_id.as_str()
        {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        let dispatches = state
            .dispatch_order
            .iter()
            .filter_map(|id| state.dispatch_records.get(id))
            .filter(|value| dispatch_key(value) == checkpoint.key())
            .cloned()
            .collect::<Vec<_>>();
        CanonicalPromptRecovery {
            checkpoint: checkpoint.clone(),
            dispatches: dispatches.clone(),
        }
        .bind_publication(record, publication)?;
        Ok(OwnedPromptCompletedOutputV1 {
            owner: Arc::downgrade(self),
            checkpoint,
            dispatches,
            dispatch,
            terminal,
        })
    }
}

impl OwnedPromptCompletedOutputV1 {
    pub(crate) fn snapshot(&self) -> RunSnapshot {
        self.checkpoint.run.snapshot()
    }

    pub(crate) fn deadline_unix_ms(&self) -> u64 {
        self.checkpoint
            .stage_deadline_ms
            .min(self.checkpoint.run.deadline_ms)
    }

    pub(crate) fn selected_decision(
        &self,
    ) -> Result<(StableId, codex_hepta_types::ProbabilityQ32), AgentdPromptRuntimeError> {
        self.checkpoint
            .canonical_binding
            .as_ref()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?
            .selected_decision()
    }

    pub(crate) fn original_policy_acknowledgement(
        &self,
    ) -> Result<CanonicalPolicyAppendBindingV1, AgentdPromptRuntimeError> {
        self.checkpoint
            .policy_acknowledgement
            .as_ref()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?
            .facts()
    }

    pub(crate) fn dispatch(&self) -> &PromptRuntimeDispatchRecordV1 {
        &self.dispatch
    }

    pub(crate) fn terminal(&self) -> &PromptRuntimeTerminalRecordV1 {
        &self.terminal
    }

    pub(crate) fn context_digest(&self) -> &str {
        &self.checkpoint.context_digest
    }

    pub(crate) fn compilation_receipt_digest(&self) -> &str {
        &self.checkpoint.compilation_receipt_digest
    }

    pub(crate) fn context_attached_revision(&self) -> u64 {
        self.checkpoint.context_attached_revision
    }

    pub(crate) fn require_current(
        &self,
        owner: &Arc<AgentdPromptRuntimeOwner>,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
    ) -> Result<(), AgentdPromptRuntimeError> {
        let original = self
            .owner
            .upgrade()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
        if !Arc::ptr_eq(&original, owner) {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        let current = owner.observe_canonical_completed_output(
            record,
            publication,
            &self.dispatch.attempt_id,
        )?;
        if current.checkpoint != self.checkpoint
            || self
                .dispatches
                .iter()
                .any(|original| !current.dispatches.contains(original))
            || current.dispatch != self.dispatch
            || current.terminal != self.terminal
        {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        Ok(())
    }

    pub(crate) async fn read_original_provider_receipt(
        &self,
        store: &HeptaEvidenceStore,
    ) -> Result<StoredProviderReceipt, AgentdPromptRuntimeError> {
        let provider = self
            .checkpoint
            .provider_id
            .as_ref()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
        let turn = store
            .read_provider_turn_snapshot(
                &self.checkpoint.thread_id,
                &self.checkpoint.turn_id,
                1_000,
            )
            .await
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        let mut matched = BTreeSet::new();
        let mut selected = None;
        // Retain the original full-turn join for every original Prompt dispatch.
        // Extra evidence rows do not establish whole-world attempt completeness.
        for dispatch in &self.dispatches {
            let nonce = Sha256Digest::for_bytes(dispatch.attempt_id.as_bytes());
            let rows = turn
                .attempts
                .iter()
                .filter(|row| row.intent.intent.attempt_nonce_sha256 == nonce)
                .collect::<Vec<_>>();
            if rows.len() != 1 {
                return Err(AgentdPromptRuntimeError::SourceValidationFailed);
            }
            let stored = rows[0];
            let intent = &stored.intent.intent;
            let binding = &intent.binding;
            if stored.intent.seq <= 0
                || !matched.insert(intent.attempt_id.clone())
                || ProviderInvocationIntent::for_host_attempt_id(
                    &dispatch.attempt_id,
                    binding.clone(),
                ) != *intent
                || binding.host_request_binding_id_sha256
                    != Sha256Digest::for_bytes(dispatch.request_binding_id.as_bytes())
                || binding.thread_id != dispatch.thread_id
                || binding.turn_id != dispatch.turn_id
                || binding.provider_id != *provider
                || binding.model != self.checkpoint.model
                || binding.request_kind != ProviderRequestKind::Turn
                || !binding.generate
                || binding.wire_semantic_sha256.as_str()
                    != dispatch.provider_request_digest.to_string()
                || binding.ephemeral_input_sha256.is_none()
                || binding.ephemeral_input_witness_sha256.is_none()
            {
                return Err(AgentdPromptRuntimeError::SourceValidationFailed);
            }
            if dispatch.attempt_id == self.dispatch.attempt_id {
                let receipt = stored
                    .receipt
                    .as_ref()
                    .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
                let ProviderTerminal::Completed {
                    response_id_sha256,
                    response_items_sha256,
                    token_usage_sha256,
                    end_turn,
                } = &receipt.receipt.terminal
                else {
                    return Err(AgentdPromptRuntimeError::SourceValidationFailed);
                };
                let output = self
                    .terminal
                    .completed_output
                    .as_ref()
                    .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
                if receipt.seq <= 0
                    || receipt.receipt.intent != *intent
                    || output.response_id_digest.to_string() != response_id_sha256.as_str()
                    || output.response_items_digest.to_string() != response_items_sha256.as_str()
                    || output.token_usage_digest.to_string() != token_usage_sha256.as_str()
                    || self.terminal.end_turn != *end_turn
                {
                    return Err(AgentdPromptRuntimeError::SourceValidationFailed);
                }
                selected = Some(receipt.clone());
            }
        }
        selected.ok_or(AgentdPromptRuntimeError::SourceValidationFailed)
    }
}
