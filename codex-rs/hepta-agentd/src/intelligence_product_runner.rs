//! Bounded execution of the existing canonical owner composition.

use super::*;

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
        self.prepare_for_composition_inputs(
            composition,
            request,
            AgentdIntelligenceOwnerInputsV2::Legacy(Box::new(inputs)),
        )
        .await
    }

    /// Read an already-completed, live local model owner at the canonical
    /// neural stage. This method does not execute a model or grant authority.
    pub async fn prepare_memory_for_composition(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceMemoryInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_composition_inputs(
            composition,
            request,
            AgentdIntelligenceOwnerInputsV2::CurrentMemory(Box::new(inputs)),
        )
        .await
    }

    /// Use one actual Prompt owner result for both Prompt and Context stages.
    /// Currentness is rechecked before Ready under the original worker budget.
    pub async fn prepare_memory_context_for_composition(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceMemoryInputsV2,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_composition_inputs(
            composition,
            request,
            AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(Box::new(inputs)),
        )
        .await
    }

    async fn prepare_for_composition_inputs(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV2,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let generation = composition.agentd_generation;
        let mut fence_bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
        fence_bytes.extend_from_slice(composition.agent_id.as_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        let fence = Digest32::of_bytes(&fence_bytes).to_string();
        self.prepare_with_run_fence(request, inputs, generation, fence, None, None)
            .await
    }

    /// The signed ObjectiveStart path supplies the previously revalidated durable
    /// RunStart. Its Running epoch may differ from the daemon's process spawn.
    fn validate_original_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<crate::intelligence_run_start::RunStartProvenance, AgentdIntelligenceProductError>
    {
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
        Ok(original)
    }

    #[cfg(test)]
    pub(crate) async fn prepare_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = self.validate_original_run_start(record, &request)?;
        self.prepare_with_run_fence(
            request,
            AgentdIntelligenceOwnerInputsV2::Legacy(Box::new(inputs)),
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            Some(original),
            None,
        )
        .await
    }

    /// Continue either existing input profile with the provider's original
    /// permit, start time and authenticated submission deadline.
    pub(crate) async fn prepare_published_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV2,
        budget: AgentdInvocationBudgetV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = self.validate_original_run_start(record, &request)?;
        budget.require_provenance(&original)?;
        self.prepare_with_run_fence(
            request,
            inputs,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            Some(original),
            Some(budget),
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

    #[cfg(feature = "qualification-legacy-learning-write")]
    pub fn append_decision(
        &self,
        journal: &mut DurableLedger,
        expected_predecessor: Digest32,
        prepared: &PreparedAgentdIntelligenceRunV1,
        episode_id: StableId,
        policy_id: StableId,
    ) -> Result<AppendReceipt, AgentdIntelligenceLedgerError> {
        let AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } = &prepared.envelope.decision.decision
        else {
            return Err(AgentdIntelligenceLedgerError::NotSelected);
        };
        prepared
            .validate_integrity()
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        let event = LedgerEvent::Decision(EpisodeDecision {
            record_id: prepared.envelope.run_id.clone(),
            episode_id,
            objective_digest: prepared.envelope.objective_digest,
            policy_id,
            candidate_ids: prepared.candidate_ids.clone(),
            selected_candidate_id: candidate_id.clone(),
            selected_propensity: *propensity,
            completeness: CandidateSetCompleteness::Complete,
            support_digest: prepared.dispatch_proposal_digest,
        });
        self.append_event(
            journal,
            expected_predecessor,
            prepared.snapshot.clone(),
            event,
        )
    }

    #[cfg(feature = "qualification-legacy-learning-write")]
    #[allow(clippy::too_many_arguments)]
    pub fn append_outcome(
        &self,
        journal: &mut DurableLedger,
        expected_predecessor: Digest32,
        prepared: &PreparedAgentdIntelligenceRunV1,
        outcome_record_id: StableId,
        outcome_id: StableId,
        episode_id: StableId,
        observer_id: StableId,
        value: FixedQ32,
        finality: OutcomeFinality,
        support_digest: Digest32,
    ) -> Result<AppendReceipt, AgentdIntelligenceLedgerError> {
        if support_digest.is_zero() {
            return Err(AgentdIntelligenceLedgerError::InvalidOutcome);
        }
        prepared
            .validate_integrity()
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        let event = LedgerEvent::Outcome(OutcomeObservation {
            record_id: outcome_record_id,
            outcome_id,
            episode_id,
            observer_id,
            value,
            finality,
            support_digest,
        });
        self.append_event(
            journal,
            expected_predecessor,
            prepared.snapshot.clone(),
            event,
        )
    }

    #[cfg(feature = "qualification-legacy-learning-write")]
    fn append_event(
        &self,
        journal: &mut DurableLedger,
        expected_predecessor: Digest32,
        snapshot: CanonicalIntelligenceSnapshotV1,
        event: LedgerEvent,
    ) -> Result<AppendReceipt, AgentdIntelligenceLedgerError> {
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
            std::sync::Arc::clone(&self.authority_rollback),
        )
        .with_telemetry(std::sync::Arc::clone(&self.telemetry));
        validate_current_snapshot(&snapshot, &mut oracle)
            .inspect_err(|error| self.telemetry.record_canonical_error(error))
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        match journal.append_qualification(expected_predecessor, event.clone()) {
            Ok(receipt) => Ok(receipt),
            Err(DurableLedgerError::Indeterminate | DurableLedgerError::Io(_)) => {
                Err(AgentdIntelligenceLedgerError::Indeterminate(Box::new(
                    PendingIntelligenceLedgerAppendV1 {
                        expected_predecessor,
                        snapshot,
                        event,
                    },
                )))
            }
            Err(error) => Err(AgentdIntelligenceLedgerError::Ledger(error)),
        }
    }

    #[cfg(feature = "qualification-legacy-learning-write")]
    pub fn reconcile_ledger_append(
        &self,
        journal: &mut DurableLedger,
        pending: PendingIntelligenceLedgerAppendV1,
    ) -> Result<AppendReceipt, AgentdIntelligenceLedgerError> {
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
            std::sync::Arc::clone(&self.authority_rollback),
        )
        .with_telemetry(std::sync::Arc::clone(&self.telemetry));
        validate_current_snapshot(&pending.snapshot, &mut oracle)
            .inspect_err(|error| self.telemetry.record_canonical_error(error))
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        journal
            .append_qualification(pending.expected_predecessor, pending.event)
            .map_err(AgentdIntelligenceLedgerError::Ledger)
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
