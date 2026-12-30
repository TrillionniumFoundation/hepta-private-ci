//! Ordinary canonical admission keeps the original budget through every owner.

use super::*;

impl AgentdState {
    /// Prepare through the existing seven-owner composition, then retain the
    /// authenticated policy receipt through run/context admission. No-host
    /// compatibility is possible only under an explicit development profile.
    pub(crate) async fn start_canonical_intelligence(
        &self,
        record: &RunStartRecordV1,
        objective: &crate::AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
        // This check precedes every early return, including an entirely absent
        // canonical composition. The inner serving gate alone cannot guard it.
        self.require_intuition_host_configuration()?;
        let (Some(runner), Some(provider)) = (
            self.intelligence_product.get(),
            self.intelligence_invocation.get(),
        ) else {
            if self.intuition_policy.get().is_some()
                || self.intelligence_product.get().is_some()
                || self.intelligence_invocation.get().is_some()
            {
                return Err(AgentdError::Protocol(
                    "agentd.intuition.service.canonical_composition_required".to_string(),
                ));
            }
            return Ok(None);
        };

        // The caller authenticates ObjectiveStart; repeat the current trust and Fleet
        // checks at the host-owned provider boundary before any owner work.
        self.require_current_run_start(record)?;
        let (invocation, budget) = runner
            .build_invocation_from_published(
                &self.identity,
                record,
                objective,
                Arc::clone(provider),
            )
            .await?;
        self.require_current_run_start(record)?;
        invocation.validate(&self.identity, record)?;
        let crate::AgentdIntelligenceInvocationV1 {
            request,
            inputs,
            intuition_product,
        } = invocation;
        let episode_id = request.run_id.clone();
        let run_snapshot_digest = request.snapshot.digest();
        let intuition_request = inputs.intuition_request.clone();

        // Carry the current, authenticated durable generation and fence into both
        // the prepared run snapshot and its context attachment.
        let (outcome, budget) = runner
            .prepare_published_for_run_start(record, request, inputs, budget)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "canonical intelligence preparation failed: {error}"
                ))
            })?;

        let policy_now = self
            .require_current_run_start(record)?
            .max(budget.admission_clock_ms()?);
        let authenticated_intuition =
            crate::intuition_policy_serving::authenticate_canonical_intuition(
                self,
                intuition_product,
                intuition_request,
                episode_id,
                run_snapshot_digest,
                &outcome,
                policy_now,
                &budget,
            )?;

        // All fallible operations after policy commit stay inside this result.
        // The final conversion retains the receipt on every failure, including
        // either freshness check, run-lock acquisition and context attachment.
        let admission = (|| {
            budget.admission_clock_ms()?;
            match outcome {
                crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                    let first_now = self.require_current_run_start(record)?;
                    let second_now = self.require_current_run_start(record)?;
                    let now_ms = first_now.max(second_now);
                    self.admit_prepared_intelligence(prepared, &budget, now_ms)
                }
                crate::AgentdIntelligenceProductOutcomeV1::Abstained => {
                    Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Abstained)
                }
                crate::AgentdIntelligenceProductOutcomeV1::SlowPath => {
                    Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::SlowPath)
                }
            }
        })();
        crate::intuition_policy_service::finish_canonical_admission(
            admission,
            authenticated_intuition,
        )
        .map(Some)
    }

    /// Re-sample the original invocation budget after acquiring the run owner.
    /// An acknowledged policy receipt is retained by the caller if this fails.
    pub(super) fn admit_prepared_intelligence(
        &self,
        prepared: crate::PreparedAgentdIntelligenceRunV1,
        budget: &crate::intelligence_product::AgentdInvocationBudgetV1,
        not_before_ms: u64,
    ) -> Result<crate::AgentdIntelligenceAdmittedOutcomeV1, AgentdError> {
        let snapshot = prepared.run_snapshot();
        let attachment = prepared.context_attachment();
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let admitted = runs
            .start_run(
                budget.admission_clock_ms()?.max(not_before_ms),
                crate::RunSnapshot {
                    run_id: snapshot.run_id,
                    request_digest: snapshot.request_digest,
                    objective_digest: snapshot.objective_digest,
                    body_digest: snapshot.body_digest,
                    artifact_set_digest: snapshot.artifact_set_digest,
                    authority_epoch: snapshot.authority_epoch,
                    generation: snapshot.generation,
                    fence_digest: snapshot.fence_digest,
                    deadline_ms: snapshot.deadline_ms,
                },
            )
            .map_err(run_error)?;
        let run_receipt = runs
            .attach_context(
                budget.admission_clock_ms()?.max(not_before_ms),
                admitted.revision,
                crate::ContextAttachment {
                    run_id: attachment.run_id,
                    request_digest: attachment.request_digest,
                    objective_digest: attachment.objective_digest,
                    body_digest: attachment.body_digest,
                    artifact_set_digest: attachment.artifact_set_digest,
                    authority_epoch: attachment.authority_epoch,
                    generation: attachment.generation,
                    fence_digest: attachment.fence_digest,
                    deadline_ms: attachment.deadline_ms,
                    context_digest: attachment.context_digest,
                    compilation_receipt_digest: attachment.compilation_receipt_digest,
                },
            )
            .map_err(run_error)?;
        Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
            prepared,
            run_receipt,
        })
    }
}
