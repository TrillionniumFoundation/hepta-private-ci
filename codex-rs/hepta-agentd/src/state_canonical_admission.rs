//! Final canonical admission retains the committed policy receipt on failure.

use super::*;

impl AgentdState {
    pub(super) fn admit_prepared_canonical_intelligence(
        &self,
        record: &RunStartRecordV1,
        intuition_product: Option<crate::AgentdIntuitionProductInvocationV1>,
        intuition_request: codex_hepta_intuition::CalibratedDecisionRequestV1,
        run_binding: (StableId, Digest32),
        outcome: crate::AgentdIntelligenceProductOutcomeV1,
        budget: crate::intelligence_product::AgentdInvocationBudgetV1,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
        let (episode_id, run_snapshot_digest) = run_binding;
        budget.require_live().map_err(canonical_preparation_error)?;
        let policy_now = self.require_current_run_start(record)?;
        budget.require_live().map_err(canonical_preparation_error)?;
        let authenticated_intuition =
            crate::intuition_policy_serving::authenticate_canonical_intuition(
                self,
                intuition_product,
                intuition_request,
                episode_id,
                run_snapshot_digest,
                &outcome,
                policy_now,
            )?;

        // All fallible operations after policy commit stay inside this result.
        // The final conversion retains the receipt on every failure, including
        // either freshness check, run-lock acquisition and context attachment.
        let admission = (|| {
            budget.require_live().map_err(canonical_preparation_error)?;
            match outcome {
                crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                    let first_now = self.require_current_run_start(record)?;
                    let second_now = self.require_current_run_start(record)?;
                    let now_ms = first_now.max(second_now);
                    let snapshot = prepared.run_snapshot();
                    let attachment = prepared.context_attachment();
                    #[cfg(test)]
                    test_support::observe_wait(self, &prepared, authenticated_intuition.as_ref());
                    let mut runs = self.runs.lock().map_err(poisoned_state)?;
                    budget.require_live().map_err(canonical_preparation_error)?;
                    prepared.require_live_budget().map_err(canonical_preparation_error)?;
                    // Lock acquisition may outlive either earlier freshness check.
                    // Read only the clock under this lock, avoiding lock inversion.
                    let now_ms = now_ms.max(crate::authbus_ingress::now_ms()?);
                    let objective_deadline_ms =
                        crate::objective_deadline::require_live_objective_deadline(record, now_ms)?;
                    if snapshot.deadline_ms <= now_ms {
                        return Err(AgentdError::Invalid(
                            "canonical preparation deadline has expired".to_string(),
                        ));
                    }
                    if snapshot.deadline_ms > objective_deadline_ms
                        || attachment.deadline_ms != snapshot.deadline_ms
                    {
                        return Err(AgentdError::Invalid(
                            "canonical runtime deadline exceeds the durable objective bound"
                                .to_string(),
                        ));
                    }
                    let admitted = runs
                        .start_run(
                            now_ms,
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
                    let attached = (|| {
                        let context_now_ms = now_ms.max(crate::authbus_ingress::now_ms()?);
                        budget.require_live().map_err(canonical_preparation_error)?;
                        prepared.require_live_budget().map_err(canonical_preparation_error)?;
                        if attachment.deadline_ms <= context_now_ms {
                            return Err(AgentdError::Invalid(
                                "canonical preparation deadline has expired".to_string(),
                            ));
                        }
                        runs.attach_context(
                            context_now_ms,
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
                        .map_err(run_error)
                    })();
                    let run_receipt = runs
                        .complete_context_admission(now_ms, &admitted, attached)
                        .map_err(|failure| match failure.cleanup {
                            None => failure.source,
                            Some(cleanup) => AgentdError::Protocol(format!(
                                "canonical context admission failed ({}); new run cleanup failed ({cleanup:?})",
                                failure.source
                            )),
                        })?;
                    Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
                        prepared,
                        run_receipt,
                    })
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
}

#[cfg(test)]
#[path = "state_canonical_admission_test_support.rs"]
pub(crate) mod test_support;
