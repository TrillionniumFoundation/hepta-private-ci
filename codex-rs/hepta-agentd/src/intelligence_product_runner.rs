//! Bounded execution of the existing canonical owner composition.

use super::*;

pub(super) struct AgentdPreparationModeV1 {
    pub(super) evaluation: AgentdEvaluationModeV1,
    pub(super) prompt_delivery: Option<crate::AgentdIntelligencePromptDeliveryV1>,
    pub(super) writer_custody: Option<std::sync::Arc<std::fs::File>>,
    pub(super) original_deadline: Option<Instant>,
    #[cfg(any(unix, test))]
    pub(super) objective_publication:
        Option<super::checkpointed_preparation::CheckpointedObjectiveValidationV1>,
    #[cfg(unix)]
    pub(super) checkpointed_custody:
        Option<crate::AgentdCheckpointedIntelligenceInvocationContextV1>,
}

impl AgentdIntelligenceProductRunnerV1 {
    pub fn new(
        authority_file: PathBuf,
        authority_verifier: IntelligenceAuthorityVerifierV1,
        authority_rollback: std::sync::Arc<IntelligenceAuthorityRollbackGuardV1>,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if !authority_file.is_absolute()
            || authority_verifier.signer_id.is_empty()
            || authority_verifier.signer_id.len() > 128
            || authority_verifier.signer_id.as_bytes().contains(&0)
            || authority_verifier.signer_key_epoch == 0
            || !VerifyingKey::from_bytes(&authority_verifier.verifying_key)
                .is_ok_and(|key| !key.is_weak())
            || authority_file == authority_rollback.path()
            || authority_rollback.current().is_err()
        {
            return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier);
        }
        let telemetry = std::sync::Arc::new(crate::AgentdIntelligenceTelemetryV1::new(
            MAX_CANONICAL_OWNER_WORKERS,
        ));
        Ok(Self {
            worker_slots: std::sync::Arc::new(tokio::sync::Semaphore::new(
                MAX_CANONICAL_OWNER_WORKERS,
            )),
            authority_file,
            authority_verifier,
            authority_rollback,
            evaluation_trust: None,
            hard_timeout_process_exit_grace: None,
            worker_telemetry: std::sync::Arc::clone(&telemetry.worker),
            telemetry,
        })
    }

    pub(crate) fn require_rollback_witness_outside(
        &self,
        home: &std::path::Path,
        run: &std::path::Path,
    ) -> Result<(), crate::AgentdError> {
        self.authority_rollback
            .require_outside_agent_roots(home, run)
    }

    /// Advisory observations of actual work. This never supplies authority or cached currentness.
    #[must_use]
    pub fn telemetry(&self) -> std::sync::Arc<crate::AgentdIntelligenceTelemetryV1> {
        std::sync::Arc::clone(&self.telemetry)
    }

    /// Configure trust that the host has already authenticated against its root.
    /// No request or wire field can install an evaluator key or grant itself trust.
    pub fn with_evaluation_trust(
        mut self,
        trust: codex_hepta_learning_ledger::ActivatedLearningTrustV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if self.evaluation_trust.is_some() {
            return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier);
        }
        self.evaluation_trust = Some(std::sync::Arc::new(trust));
        Ok(self)
    }

    pub async fn prepare(
        &self,
        coordinator: &crate::AgentRunCoordinator,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let composition = coordinator.composition().clone();
        self.prepare_for_composition(&composition, request, inputs)
            .await
    }

    /// Run the seven-owner preparation against one frozen Agentd composition
    /// without retaining the run-coordinator mutex across owner execution.
    pub async fn prepare_for_composition(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_composition_with_evaluation(
            composition,
            request,
            inputs,
            AgentdEvaluationModeV1::Signed,
        )
        .await
    }

    pub(super) async fn prepare_for_composition_with_evaluation(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        evaluation_mode: AgentdEvaluationModeV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let generation = composition.agentd_generation;
        let mut fence_bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
        fence_bytes.extend_from_slice(composition.agent_id.as_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        let fence = Digest32::of_bytes(&fence_bytes).to_string();
        self.prepare_with_run_fence(
            request,
            inputs,
            generation,
            fence,
            /*run_start*/ None,
            AgentdPreparationModeV1 {
                evaluation: evaluation_mode,
                prompt_delivery: None,
                writer_custody: None,
                original_deadline: None,
                #[cfg(any(unix, test))]
                objective_publication: None,
                #[cfg(unix)]
                checkpointed_custody: None,
            },
        )
        .await
    }

    /// Retain the signed regression route through the same original RunStart
    /// validation and cutoff as the configured product-qualified entry.
    #[cfg(test)]
    pub(crate) async fn prepare_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_run_start_with_evaluation(
            record,
            request,
            inputs,
            AgentdPreparationModeV1 {
                evaluation: AgentdEvaluationModeV1::Signed,
                prompt_delivery: None,
                writer_custody: None,
                original_deadline: None,
                #[cfg(any(unix, test))]
                objective_publication: None,
                #[cfg(unix)]
                checkpointed_custody: None,
            },
        )
        .await
    }

    /// ObjectiveStart requires a published qualification and the same original
    /// authenticated RunStart, including its distinct Running epoch and cutoff.
    pub(crate) async fn prepare_product_qualified_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        product: AgentdProductEvaluationV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_run_start_with_evaluation(
            record,
            request,
            inputs,
            AgentdPreparationModeV1 {
                evaluation: AgentdEvaluationModeV1::Product(Box::new(product)),
                prompt_delivery: None,
                writer_custody: None,
                original_deadline: None,
                #[cfg(any(unix, test))]
                objective_publication: None,
                #[cfg(unix)]
                checkpointed_custody: None,
            },
        )
        .await
    }

    pub(crate) async fn prepare_physical_product_qualified_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        product: AgentdProductEvaluationV1,
        physical: PhysicalPreparationV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let PhysicalPreparationV1 {
            prompt,
            writer_custody,
            deadline,
        } = physical;
        prompt
            .require_request(&request)
            .map_err(AgentdIntelligenceProductError::Canonical)?;
        self.prepare_for_run_start_with_evaluation(
            record,
            request,
            inputs,
            AgentdPreparationModeV1 {
                evaluation: AgentdEvaluationModeV1::Product(Box::new(product)),
                prompt_delivery: Some(prompt),
                writer_custody: Some(writer_custody),
                original_deadline: Some(deadline),
                #[cfg(any(unix, test))]
                objective_publication: None,
                #[cfg(unix)]
                checkpointed_custody: None,
            },
        )
        .await
    }

    async fn prepare_for_run_start_with_evaluation(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        mode: AgentdPreparationModeV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)
            .inspect_err(|_| self.telemetry.record_run_identity_rejection())?;
        if request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
            || request.snapshot.authority_epoch() != record.snapshot.authority_epoch
            || request.snapshot.body_generation().get() != record.snapshot.generation
        {
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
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

    /// Execute the canonical seven-owner composition and immediately admit the
    /// exact resulting envelope into the Agentd-owned run coordinator. This
    /// prevents product callers from treating a prepared envelope as a valid
    /// physical-turn binding before Agentd has frozen its run/context identity.
    pub async fn prepare_and_admit(
        &self,
        coordinator: &mut crate::AgentRunCoordinator,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceAdmittedOutcomeV1, AgentdIntelligenceProductError> {
        match self.prepare(coordinator, request, inputs).await? {
            AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                prepared
                    .validate_integrity()
                    .map_err(AgentdIntelligenceProductError::Canonical)?;
                let snapshot = prepared.run_snapshot();
                let admitted_at = wall_clock_ms()?;
                let admitted = coordinator
                    .start_run(
                        admitted_at,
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
                    .map_err(AgentdIntelligenceProductError::Run)?;
                self.telemetry.observe_run_receipt(&admitted, admitted_at);
                let attachment = prepared.context_attachment();
                let attached_at = wall_clock_ms()?;
                let run_receipt = coordinator
                    .attach_context(
                        attached_at,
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
                    .map_err(AgentdIntelligenceProductError::Run)?;
                self.telemetry
                    .observe_run_receipt(&run_receipt, attached_at);
                Ok(AgentdIntelligenceAdmittedOutcomeV1::Ready {
                    prepared,
                    run_receipt,
                })
            }
            AgentdIntelligenceProductOutcomeV1::Abstained => {
                Ok(AgentdIntelligenceAdmittedOutcomeV1::Abstained)
            }
            AgentdIntelligenceProductOutcomeV1::SlowPath => {
                Ok(AgentdIntelligenceAdmittedOutcomeV1::SlowPath)
            }
        }
    }
}

impl PreparedAgentdIntelligenceRunV1 {
    /// Consume the exact original projection after the caller has revalidated its
    /// live authority. This checks time, provenance and the retained canonical
    /// result; it grants no authority.
    /// Call with the run-coordinator lock held and no further State/Fleet/AuthBus lock.
    pub(crate) fn admit_revalidated_run_start(
        &self,
        coordinator: &mut crate::AgentRunCoordinator,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        minimum_now_ms: u64,
    ) -> Result<crate::RunReceipt, AgentdIntelligenceProductError> {
        self.require_run_start(record)?;
        let final_micros = crate::intelligence_run_start::require_original_run_start_time(record)?;
        if final_micros / 1_000 < minimum_now_ms {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        let now_ms = final_micros / 1_000;
        let attachment = self.context_attachment();
        // Neither the lock wait nor any preceding authentication can reset this cutoff.
        self.require_run_start_budget()?;
        let admitted = coordinator
            .start_revalidated_run_start(now_ms, record)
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

impl AgentdIntelligenceProductRunnerV1 {
    /// Qualified composition using the provider's original cutoff and File.
    /// The existing owner workers retain both; cancellation cannot replace them.
    pub(crate) async fn prepare_contextual_product_qualified_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        product: AgentdProductEvaluationV1,
        prompt: Option<crate::AgentdIntelligencePromptDeliveryV1>,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, crate::AgentdError> {
        context.require_record(record)?;
        let writer = std::sync::Arc::clone(context.require_writer()?);
        if let Some(delivery) = &prompt {
            delivery.require_request(&request).map_err(|error| {
                crate::AgentdError::Invalid(format!("physical prompt: {error}"))
            })?;
        }
        let outcome = self
            .prepare_for_run_start_with_evaluation(
                record,
                request,
                inputs,
                AgentdPreparationModeV1 {
                    evaluation: AgentdEvaluationModeV1::Product(Box::new(product)),
                    prompt_delivery: prompt,
                    writer_custody: Some(writer),
                    original_deadline: Some(context.deadline()),
                    #[cfg(any(unix, test))]
                    objective_publication: None,
                    #[cfg(unix)]
                    checkpointed_custody: None,
                },
            )
            .await
            .map_err(|error| {
                crate::AgentdError::Protocol(format!(
                    "canonical intelligence preparation failed: {error}"
                ))
            })?;
        context.require_record(record)?;
        Ok(outcome)
    }
}
