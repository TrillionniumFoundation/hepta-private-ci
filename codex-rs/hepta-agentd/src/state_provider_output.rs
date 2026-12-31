//! Current canonical provider output from the original three owner handles.
//! This performs no Memory retrieval, Core request, journal write or completion transition.

use std::sync::Weak;

use codex_hepta_learning_ledger::RunStartAppendReceipt;

use super::*;
use crate::CanonicalProviderOutputFactsV1;
use crate::prompt_runtime::OwnedPromptCompletedOutputV1;

#[path = "state_provider_output_recovery.rs"]
mod recovery;
pub(crate) use recovery::RecoveredCanonicalProviderOutputV1;

pub(crate) struct CurrentCanonicalProviderOutputV1 {
    objective: Weak<crate::objective_runtime::ObjectiveRuntimeHost>,
    evidence: Weak<crate::authbus_ingress::TextIngress>,
    prompt: OwnedPromptCompletedOutputV1,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
    run: RunReceipt,
    facts: CanonicalProviderOutputFactsV1,
}

impl AgentdState {
    pub(crate) async fn observe_canonical_provider_output(
        &self,
        run_id: &StableId,
        host_attempt_id: &str,
    ) -> Result<CurrentCanonicalProviderOutputV1, AgentdError> {
        let objective = self
            .objective_runtime
            .get()
            .ok_or_else(|| output_invalid("original Objective owner absent"))?;
        let evidence = crate::authbus_ingress::attached(self)?;
        let (record, publication) = objective.read_existing_output_publication(run_id)?;
        let before = self.require_current_run_start(&record)?;
        let runtime = self.prompt_pipeline.runtime_owner();
        let prompt = runtime
            .observe_canonical_completed_output(&record, &publication, host_attempt_id)
            .map_err(output_prompt_error)?;
        // Development and legacy records remain readable; neither can mint a
        // production learning capture without this exact admitted policy ACK.
        let original_policy = prompt
            .original_policy_acknowledgement()
            .map_err(output_prompt_error)?;
        let run = self.current_output_run(&record, &prompt)?;
        let provider_receipt = prompt
            .read_original_provider_receipt(&evidence.evidence)
            .await
            .map_err(output_prompt_error)?;
        let observed_unix_ms = self.require_current_run_start(&record)?;
        if observed_unix_ms < before
            || observed_unix_ms < prompt.terminal().observed_unix_ms
            || observed_unix_ms >= prompt.deadline_unix_ms()
            || observed_unix_ms >= record.admission.deadline_unix_micros / 1_000
        {
            return Err(output_invalid("output observation clock/deadline"));
        }
        prompt
            .require_current(&runtime, &record, &publication)
            .map_err(output_prompt_error)?;
        if self.current_output_run(&record, &prompt)? != run {
            return Err(output_invalid("run changed during provider evidence read"));
        }
        let (selected_candidate_id, selected_propensity) =
            prompt.selected_decision().map_err(output_prompt_error)?;
        let facts = CanonicalProviderOutputFactsV1 {
            agent_id: self.identity.agent_id.clone(),
            spawn_generation: self.identity.spawn_generation,
            snapshot: prompt.snapshot(),
            run_revision: run.revision,
            context_attached_revision: prompt.context_attached_revision(),
            publication: publication.clone(),
            context_digest: prompt
                .context_digest()
                .parse()
                .map_err(|_| output_invalid("context digest"))?,
            compilation_receipt_digest: prompt
                .compilation_receipt_digest()
                .parse()
                .map_err(|_| output_invalid("envelope digest"))?,
            selected_candidate_id,
            selected_propensity,
            original_policy,
            dispatch: prompt.dispatch().clone(),
            terminal: prompt.terminal().clone(),
            provider_receipt,
            observed_unix_ms,
            deadline_unix_ms: prompt
                .deadline_unix_ms()
                .min(record.admission.deadline_unix_micros / 1_000)
                .min(record.authentication.expires_at_ms),
        };
        let observed = CurrentCanonicalProviderOutputV1 {
            objective: Arc::downgrade(objective),
            evidence: Arc::downgrade(&evidence),
            prompt,
            record,
            publication,
            run,
            facts,
        };
        observed.require_current_without_io(self)?;
        Ok(observed)
    }

    fn current_output_run(
        &self,
        record: &RunStartRecordV1,
        prompt: &OwnedPromptCompletedOutputV1,
    ) -> Result<RunReceipt, AgentdError> {
        self.require_current_run_start(record)?;
        let run = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run(record.snapshot.run_id.as_str())
            .ok_or_else(|| output_invalid("original live run absent"))?;
        let snapshot = prompt.snapshot();
        if run.phase != crate::RunPhase::Dispatched
            || run.terminal_observed
            || run.cancel_reason.is_some()
            || run.cancel_ack_deadline_ms.is_some()
            || run.revision <= prompt.context_attached_revision()
            || run.run_id != snapshot.run_id
            || run.authority_epoch != snapshot.authority_epoch
            || run.generation != snapshot.generation
            || run.fence_digest != snapshot.fence_digest
            || run.deadline_ms != snapshot.deadline_ms
            || run.context_digest.as_deref() != Some(prompt.context_digest())
            || run.compilation_receipt_digest.as_deref()
                != Some(prompt.compilation_receipt_digest())
        {
            return Err(output_invalid("original run/context/generation changed"));
        }
        Ok(run)
    }
}

impl CurrentCanonicalProviderOutputV1 {
    pub(crate) fn facts(&self) -> &CanonicalProviderOutputFactsV1 {
        &self.facts
    }

    /// Recheck synchronous owners under the existing caller's mutation boundary.
    /// It grants no cross-store atomicity and never holds a mutex over an await.
    pub(crate) fn require_current_without_io(
        &self,
        state: &AgentdState,
    ) -> Result<u64, AgentdError> {
        let objective = self
            .objective
            .upgrade()
            .ok_or_else(|| output_invalid("Objective owner retired"))?;
        let evidence = self
            .evidence
            .upgrade()
            .ok_or_else(|| output_invalid("evidence owner retired"))?;
        if !state
            .objective_runtime
            .get()
            .is_some_and(|current| Arc::ptr_eq(current, &objective))
            || !Arc::ptr_eq(&crate::authbus_ingress::attached(state)?, &evidence)
            || self.facts.agent_id != state.identity.agent_id
            || self.facts.spawn_generation != state.identity.spawn_generation
        {
            return Err(output_invalid("output belongs to another actual owner"));
        }
        let (record, publication) =
            objective.read_existing_output_publication(&self.record.snapshot.run_id)?;
        if record != self.record || publication != self.publication {
            return Err(output_invalid("original durable publication changed"));
        }
        let now = state.require_current_run_start(&self.record)?;
        if now < self.facts.observed_unix_ms || now >= self.facts.deadline_unix_ms {
            return Err(output_invalid(
                "output observation expired or clock reversed",
            ));
        }
        self.prompt
            .require_current(
                &state.prompt_pipeline.runtime_owner(),
                &self.record,
                &self.publication,
            )
            .map_err(output_prompt_error)?;
        if state.current_output_run(&self.record, &self.prompt)? != self.run {
            return Err(output_invalid("original current run changed"));
        }
        Ok(now)
    }

    pub(crate) async fn require_current(&self, state: &AgentdState) -> Result<u64, AgentdError> {
        let before = self.require_current_without_io(state)?;
        let evidence = self
            .evidence
            .upgrade()
            .ok_or_else(|| output_invalid("evidence owner retired"))?;
        let receipt = self
            .prompt
            .read_original_provider_receipt(&evidence.evidence)
            .await
            .map_err(output_prompt_error)?;
        if receipt != self.facts.provider_receipt {
            return Err(output_invalid(
                "original completed provider receipt changed",
            ));
        }
        let after = self.require_current_without_io(state)?;
        if after < before {
            return Err(output_invalid("clock reversed across output read"));
        }
        Ok(after)
    }
}

fn output_invalid(detail: &str) -> AgentdError {
    AgentdError::Protocol(format!("canonical provider output: {detail}"))
}

fn output_prompt_error(error: crate::AgentdPromptRuntimeError) -> AgentdError {
    output_invalid(&error.to_string())
}
