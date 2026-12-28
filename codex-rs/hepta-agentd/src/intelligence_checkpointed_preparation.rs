//! Canonical preparation from the explicit proof-bearing checkpointed owner.

use super::*;
use crate::intelligence_run_start::RunStartProvenance;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;

pub(super) enum CheckpointedObjectiveValidationV1 {
    CurrentAdmission(crate::objective_publication_validation::ObjectivePublicationValidationV1),
    #[cfg(unix)]
    AuthenticatedReplay {
        run_id: StableId,
        objective_digest: Digest32,
        publication: crate::objective_publication_validation::ObjectivePublicationValidationV1,
    },
}

impl CheckpointedObjectiveValidationV1 {
    #[cfg(unix)]
    pub(super) fn is_authenticated_replay(&self) -> bool {
        matches!(self, Self::AuthenticatedReplay { .. })
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    #[cfg(test)]
    pub(crate) async fn prepare_for_checkpointed_run_start(
        &self,
        record: &RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_checkpointed_with_evaluation(
            record,
            request,
            inputs,
            AgentdPreparationModeV1 {
                evaluation: AgentdEvaluationModeV1::Signed,
                prompt_delivery: None,
                writer_custody: None,
                original_deadline: None,
                objective_publication: None,
                #[cfg(unix)]
                checkpointed_custody: None,
            },
        )
        .await
    }

    #[cfg(unix)]
    pub(crate) async fn prepare_checkpointed_product_qualified_for_run_start(
        &self,
        record: &RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        product: AgentdProductEvaluationV1,
        context: &crate::AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_checkpointed_with_evaluation(
            record,
            request,
            inputs,
            AgentdPreparationModeV1 {
                evaluation: AgentdEvaluationModeV1::Product(Box::new(product)),
                prompt_delivery: None,
                writer_custody: None,
                original_deadline: Some(context.deadline()),
                objective_publication: None,
                checkpointed_custody: Some(context.clone()),
            },
        )
        .await
    }

    async fn prepare_checkpointed_with_evaluation(
        &self,
        record: &RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        mut mode: AgentdPreparationModeV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = RunStartProvenance::from_checkpointed_record(record)
            .inspect_err(|_| self.telemetry.record_run_identity_rejection())?;
        if request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
            || request.snapshot.authority_epoch() != record.snapshot.authority_epoch
            || request.snapshot.body_generation().get() != record.snapshot.generation
            || mode.objective_publication.is_some()
        {
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        let publication =
            crate::objective_publication_validation::ObjectivePublicationValidationV1::from_checkpointed_run_start(record)
                .map_err(|_| AgentdIntelligenceProductError::Run(
                    crate::AgentRunError::InvalidRunStart("checkpointed publication"),
                ))?;
        #[cfg(unix)]
        let publication = if mode.checkpointed_custody.as_ref().is_some_and(
            crate::AgentdCheckpointedIntelligenceInvocationContextV1::authenticated_replay,
        ) {
            CheckpointedObjectiveValidationV1::AuthenticatedReplay {
                run_id: record.snapshot.run_id.clone(),
                objective_digest: record.snapshot.objective_digest,
                publication,
            }
        } else {
            CheckpointedObjectiveValidationV1::CurrentAdmission(publication)
        };
        #[cfg(not(unix))]
        let publication = CheckpointedObjectiveValidationV1::CurrentAdmission(publication);
        mode.objective_publication = Some(publication);
        self.prepare_with_run_fence(
            request,
            inputs,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            Some(original),
            mode,
        )
        .await
    }

    #[cfg(unix)]
    pub(crate) fn checkpointed_invocation_window(
        record: &RunStartRecordV1,
    ) -> Result<(RunStartProvenance, u64, Instant), AgentdIntelligenceProductError> {
        let started = Instant::now();
        let original = RunStartProvenance::from_checkpointed_record(record)?;
        let entered = crate::intelligence_run_start::wall_clock_micros()?;
        let remaining = original
            .remaining_budget_at(entered, super::invocation_worker::MAX_INVOCATION_MICROS)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        Ok((original, entered, deadline))
    }
}

impl PreparedAgentdIntelligenceRunV1 {
    pub(crate) fn require_checkpointed_run_start(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdIntelligenceProductError> {
        let original = RunStartProvenance::from_checkpointed_record(record)?;
        if self.run_start.as_ref() != Some(&original)
            || self.run_snapshot != original.runtime_snapshot()
            || self.context_attachment != original.context_attachment(&self.envelope)
            || self.dispatch_proposal_digest
                != canonical_dispatch_proposal_digest_v2(
                    self.envelope.envelope_digest,
                    self.snapshot.revocation_frontier_digest(),
                    self.canonical_request_digest,
                )
        {
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        self.require_run_start_budget()?;
        self.validate_integrity()
            .map_err(AgentdIntelligenceProductError::Canonical)
    }

    #[cfg(unix)]
    pub(crate) fn admit_revalidated_checkpointed_run_start(
        &self,
        coordinator: &mut crate::AgentRunCoordinator,
        record: &RunStartRecordV1,
        minimum_now_ms: u64,
    ) -> Result<crate::RunReceipt, AgentdIntelligenceProductError> {
        self.require_checkpointed_run_start(record)?;
        let original = RunStartProvenance::from_checkpointed_record(record)?;
        let now_micros = crate::intelligence_run_start::wall_clock_micros()?;
        original.require_live_at(now_micros)?;
        let now_ms = now_micros / 1_000;
        if now_ms < minimum_now_ms {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        let attachment = self.context_attachment();
        self.require_run_start_budget()?;
        let admitted = coordinator
            .start_revalidated_checkpointed_run_start(now_ms, record)
            .map_err(AgentdIntelligenceProductError::Run)?;
        coordinator
            .attach_context(
                now_ms,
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
            .map_err(AgentdIntelligenceProductError::Run)
    }
}

#[cfg(unix)]
impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_checkpointed_product_invocation(
        &self,
        provider: std::sync::Arc<dyn crate::AgentdCheckpointedIntelligenceInvocationProviderV1>,
        identity: crate::AgentdIdentity,
        record: RunStartRecordV1,
        context: crate::AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<crate::AgentdProductQualifiedInvocationV1, crate::AgentdError> {
        context.require_record(&record)?;
        let worker_context = context.clone();
        let result = self
            .run_owner_work_until(context.deadline(), move || {
                worker_context.require_live_for_preparation()?;
                let result = worker_context.require_record(&record).and_then(|()| {
                    provider.build_checkpointed_product_qualified(
                        &identity,
                        &record,
                        &worker_context,
                    )
                });
                worker_context.require_live_for_preparation()?;
                Ok(result)
            })
            .await
            .map_err(|error| {
                crate::AgentdError::Protocol(format!(
                    "checkpointed canonical provider failed: {error}"
                ))
            })?;
        context.require_live()?;
        result
    }
}
