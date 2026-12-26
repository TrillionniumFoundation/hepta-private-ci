//! Cold physical-output projection. Indeterminate remains Indeterminate.
//! Historical reads never grant a new append; current admission is a separate step.
use super::*;
use crate::CanonicalProviderOutputCaptureBindingV1;
use crate::prompt_runtime::StoredCanonicalLearningIntent;

pub(crate) struct RecoveredCanonicalProviderOutputV1 {
    objective: Weak<crate::objective_runtime::ObjectiveRuntimeHost>,
    evidence: Weak<crate::authbus_ingress::TextIngress>,
    prompt: OwnedPromptCompletedOutputV1,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
    run: Option<RunReceipt>,
    intent: StoredCanonicalLearningIntent,
    binding: CanonicalProviderOutputCaptureBindingV1,
}

impl AgentdState {
    pub(crate) async fn observe_canonical_output_history(
        &self,
        run_id: &StableId,
        attempt_id: &str,
    ) -> Result<Option<RecoveredCanonicalProviderOutputV1>, AgentdError> {
        let runtime = self.prompt_pipeline.runtime_owner();
        let Some(intent) = runtime
            .canonical_learning_intent(run_id.as_str(), attempt_id)
            .map_err(output_prompt_error)?
        else {
            // A completed output without the caller's durable signed intent
            // remains unresolved. No label, signature or intent is invented.
            return Ok(None);
        };
        let objective = self
            .objective_runtime
            .get()
            .ok_or_else(|| output_invalid("original Objective journal absent"))?;
        let evidence = crate::authbus_ingress::attached(self)?;
        let (record, publication) = objective.read_existing_output_publication(run_id)?;
        let prompt = runtime
            .observe_canonical_completed_output(&record, &publication, attempt_id)
            .map_err(output_prompt_error)?;
        let provider_receipt = prompt
            .read_original_provider_receipt(&evidence.evidence)
            .await
            .map_err(output_prompt_error)?;
        let (selected_candidate_id, selected_propensity) =
            prompt.selected_decision().map_err(output_prompt_error)?;
        let deadline = prompt
            .deadline_unix_ms()
            .min(record.admission.deadline_unix_micros / 1_000)
            .min(record.authentication.expires_at_ms);
        if intent.deadline_unix_ms() != deadline {
            return Err(output_invalid("historical output deadline changed"));
        }
        let facts = CanonicalProviderOutputFactsV1 {
            agent_id: intent.agent_id().map_err(output_prompt_error)?,
            spawn_generation: intent.spawn_generation(),
            snapshot: prompt.snapshot(),
            run_revision: intent.run_revision(),
            context_attached_revision: prompt.context_attached_revision(),
            publication: publication.clone(),
            context_digest: prompt
                .context_digest()
                .parse()
                .map_err(|_| output_invalid("history context"))?,
            compilation_receipt_digest: prompt
                .compilation_receipt_digest()
                .parse()
                .map_err(|_| output_invalid("history envelope"))?,
            selected_candidate_id,
            selected_propensity,
            original_policy: prompt
                .original_policy_acknowledgement()
                .map_err(output_prompt_error)?,
            dispatch: prompt.dispatch().clone(),
            terminal: prompt.terminal().clone(),
            provider_receipt,
            observed_unix_ms: intent.observed_unix_ms(),
            deadline_unix_ms: deadline,
        };
        let binding = intent.bind_output(facts).map_err(output_prompt_error)?;
        let run = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run(run_id.as_str());
        let history = RecoveredCanonicalProviderOutputV1 {
            objective: Arc::downgrade(objective),
            evidence: Arc::downgrade(&evidence),
            prompt,
            record,
            publication,
            run,
            intent,
            binding,
        };
        history.require_original_without_io(self)?;
        Ok(Some(history))
    }

    fn current_recovered_output_run(
        &self,
        record: &RunStartRecordV1,
        prompt: &OwnedPromptCompletedOutputV1,
        original_revision: u64,
    ) -> Result<RunReceipt, AgentdError> {
        self.require_current_run_start(record)?;
        let run = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run(record.snapshot.run_id.as_str())
            .ok_or_else(|| output_invalid("canonical recovery projection absent"))?;
        let snapshot = prompt.snapshot();
        let phase_matches = match &run.phase {
            crate::RunPhase::Dispatched => run.revision == original_revision,
            crate::RunPhase::Indeterminate => {
                Some(run.revision) == prompt.context_attached_revision().checked_add(1)
            }
            _ => false,
        };
        if !phase_matches
            || run.terminal_observed
            || run.cancel_reason.is_some()
            || run.cancel_ack_deadline_ms.is_some()
            || run.run_id != snapshot.run_id
            || run.authority_epoch != snapshot.authority_epoch
            || run.generation != snapshot.generation
            || run.fence_digest != snapshot.fence_digest
            || run.deadline_ms != snapshot.deadline_ms
            || run.context_digest.as_deref() != Some(prompt.context_digest())
            || run.compilation_receipt_digest.as_deref()
                != Some(prompt.compilation_receipt_digest())
        {
            return Err(output_invalid("recovered run/context/cancellation changed"));
        }
        Ok(run)
    }
}

impl RecoveredCanonicalProviderOutputV1 {
    pub(crate) fn intent(&self) -> &StoredCanonicalLearningIntent {
        &self.intent
    }
    pub(crate) fn binding(&self) -> &CanonicalProviderOutputCaptureBindingV1 {
        &self.binding
    }

    pub(crate) fn require_original_without_io(
        &self,
        state: &AgentdState,
    ) -> Result<(), AgentdError> {
        let objective = self
            .objective
            .upgrade()
            .ok_or_else(|| output_invalid("historical Objective owner retired"))?;
        let evidence = self
            .evidence
            .upgrade()
            .ok_or_else(|| output_invalid("historical evidence owner retired"))?;
        if !state
            .objective_runtime
            .get()
            .is_some_and(|v| Arc::ptr_eq(v, &objective))
            || !Arc::ptr_eq(&crate::authbus_ingress::attached(state)?, &evidence)
        {
            return Err(output_invalid(
                "historical projection belongs to old process owners",
            ));
        }
        let (record, publication) =
            objective.read_existing_output_publication(&self.record.snapshot.run_id)?;
        if record != self.record || publication != self.publication {
            return Err(output_invalid("historical publication changed"));
        }
        let runtime = state.prompt_pipeline.runtime_owner();
        self.prompt
            .require_current(&runtime, &record, &publication)
            .map_err(output_prompt_error)?;
        let stored = runtime
            .canonical_learning_intent(self.intent.run_id(), self.intent.attempt_id())
            .map_err(output_prompt_error)?
            .ok_or_else(|| output_invalid("durable learning intent disappeared"))?;
        if !stored.same_persisted_intent(&self.intent) {
            return Err(output_invalid("durable original learning intent changed"));
        }
        Ok(())
    }

    pub(crate) async fn require_original(&self, state: &AgentdState) -> Result<(), AgentdError> {
        self.require_original_without_io(state)?;
        let evidence = self
            .evidence
            .upgrade()
            .ok_or_else(|| output_invalid("historical evidence owner retired"))?;
        let receipt = self
            .prompt
            .read_original_provider_receipt(&evidence.evidence)
            .await
            .map_err(output_prompt_error)?;
        if receipt != self.binding.output.provider_receipt {
            return Err(output_invalid("historical provider output/nonce changed"));
        }
        self.require_original_without_io(state)
    }

    pub(crate) fn require_current_without_io(
        &self,
        state: &AgentdState,
    ) -> Result<u64, AgentdError> {
        self.require_original_without_io(state)?;
        if self.binding.output.agent_id != state.identity.agent_id
            || self.binding.output.spawn_generation != state.identity.spawn_generation
        {
            return Err(output_invalid(
                "historical intent grants no new generation authority",
            ));
        }
        let now = state.require_current_run_start(&self.record)?;
        if now < self.intent.verified_unix_ms()
            || now >= self.intent.deadline_unix_ms()
            || self.run.as_ref()
                != Some(&state.current_recovered_output_run(
                    &self.record,
                    &self.prompt,
                    self.intent.run_revision(),
                )?)
        {
            return Err(output_invalid(
                "recovery current clock/run admission changed",
            ));
        }
        Ok(now)
    }

    pub(crate) async fn require_current(&self, state: &AgentdState) -> Result<u64, AgentdError> {
        let before = self.require_current_without_io(state)?;
        self.require_original(state).await?;
        let after = self.require_current_without_io(state)?;
        if after < before {
            return Err(output_invalid("recovery clock reversed"));
        }
        Ok(after)
    }
}
