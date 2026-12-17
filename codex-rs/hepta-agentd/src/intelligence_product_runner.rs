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
        Ok(Self {
            worker_slots: std::sync::Arc::new(tokio::sync::Semaphore::new(
                MAX_CANONICAL_OWNER_WORKERS,
            )),
            authority_file,
            authority_verifier,
            authority_rollback,
            evaluation_trust: None,
            worker_telemetry: std::sync::Arc::new(
                crate::intelligence_observability::AgentdIntelligenceWorkerTelemetryV1::new(
                    MAX_CANONICAL_OWNER_WORKERS,
                ),
            ),
        })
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
        let generation = composition.agentd_generation;
        let mut fence_bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
        fence_bytes.extend_from_slice(composition.agent_id.as_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        let fence = Digest32::of_bytes(&fence_bytes).to_string();
        self.prepare_with_run_fence(request, inputs, generation, fence, /*run_start*/ None)
            .await
    }

    /// The signed ObjectiveStart path supplies the previously revalidated durable
    /// RunStart. Its Running epoch may differ from the daemon's process spawn.
    pub(crate) async fn prepare_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)?;
        if request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
            || request.snapshot.authority_epoch() != record.snapshot.authority_epoch
            || request.snapshot.body_generation().get() != record.snapshot.generation
        {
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
        )
        .await
    }

    async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        mut inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let candidate_ids = request
            .legal_candidates
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect::<Vec<_>>();
        let intuition_ids = inputs
            .intuition_request
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect::<Vec<_>>();
        if candidate_ids != intuition_ids {
            return Err(AgentdIntelligenceProductError::CandidateSetMismatch);
        }

        let snapshot = request.snapshot.clone();
        let timeout_micros = request.budget.total_micros;
        let durable_window = match &run_start {
            Some(original) => {
                let started = Instant::now();
                let now = crate::intelligence_run_start::wall_clock_micros()?;
                let remaining = original.remaining_budget_at(now, timeout_micros)?;
                let deadline = started
                    .checked_add(Duration::from_micros(remaining))
                    .ok_or(AgentdIntelligenceProductError::Clock)?;
                Some((now, deadline))
            }
            None => None,
        };
        let deadline_ms = match &run_start {
            Some(original) => original.runtime_snapshot().deadline_ms,
            None => {
                let started_ms = wall_clock_ms()?;
                let timeout_ms = timeout_micros.saturating_add(999) / 1_000;
                started_ms
                    .checked_add(timeout_ms.max(1))
                    .ok_or(AgentdIntelligenceProductError::Clock)?
            }
        };
        let authority_file = self.authority_file.clone();
        let authority_verifier = self.authority_verifier.clone();
        let authority_rollback = std::sync::Arc::clone(&self.authority_rollback);
        let evaluation_session = match inputs.signed_evaluation.take() {
            None => None,
            Some(signed) => {
                let trust = self
                    .evaluation_trust
                    .as_ref()
                    .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                let mut oracle = FileBackedFreshnessOracleV1::new(
                    authority_file.clone(),
                    authority_verifier.clone(),
                    std::sync::Arc::clone(&authority_rollback),
                );
                let owner_id = StableId::new("learning.eval")
                    .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                let current_owner = oracle
                    .current(&owner_id)
                    .map_err(AgentdIntelligenceProductError::Canonical)?;
                Some(AgentdEvaluationSessionV1 {
                    run_id: request.run_id.clone(),
                    current_owner,
                    trust: std::sync::Arc::clone(trust),
                    signed,
                })
            }
        };
        let worker_original = run_start.clone();
        // Durable work keeps its original absolute window. For the other entry,
        // observation starts at worker admission; the caller timeout below is unchanged.
        let worker_deadline = match durable_window {
            Some((_, deadline)) => deadline,
            None => Instant::now()
                .checked_add(Duration::from_micros(timeout_micros))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        let mut worker = self.spawn_owner_work_until(worker_deadline, move || {
            if let (Some(original), Some((entered, deadline))) = (&worker_original, durable_window)
            {
                let now = crate::intelligence_run_start::wall_clock_micros()?;
                if now < entered {
                    return Err(AgentdIntelligenceProductError::Clock);
                }
                original.require_live_at(now)?;
                if Instant::now() >= deadline {
                    return Err(AgentdIntelligenceProductError::TimedOut);
                }
            }
            let commitment_request = request.clone();
            let mut ports = AgentdOwnerPortsV1::new(inputs, evaluation_session);
            let mut oracle = FileBackedFreshnessOracleV1::new(
                authority_file,
                authority_verifier,
                authority_rollback,
            );
            // Reuse the existing absolute-window continuation without pausing or
            // rerunning any owner stage. Each stage retains its original budget.
            match durable_window {
                Some((_, deadline)) => {
                    suspend_after_ndu(request, &mut ports, &mut oracle, deadline)
                        .and_then(codex_hepta_intelligence::CanonicalNduPrefixV1::resume)
                }
                None => prepare_intelligence_run(request, &mut ports, &mut oracle),
            }
            .and_then(|outcome| {
                let canonical_request_digest =
                    crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
                        &commitment_request,
                    )?;
                Ok((outcome, canonical_request_digest))
            })
            .map_err(AgentdIntelligenceProductError::Canonical)
        })?;
        let joined = match durable_window {
            Some((_, deadline)) => {
                tokio::time::timeout_at(tokio::time::Instant::from_std(deadline), &mut worker).await
            }
            None => timeout(Duration::from_micros(timeout_micros), &mut worker).await,
        };
        let (outcome, canonical_request_digest) = joined
            .map_err(|_| {
                worker.observe_request_timeout();
                worker.abort();
                AgentdIntelligenceProductError::TimedOut
            })?
            .map_err(|_| {
                self.worker_telemetry.record_worker_crash();
                AgentdIntelligenceProductError::WorkerCrashed
            })??;
        if let (Some(original), Some((entered, deadline))) = (&run_start, durable_window) {
            let now = crate::intelligence_run_start::wall_clock_micros()?;
            if now < entered {
                return Err(AgentdIntelligenceProductError::Clock);
            }
            original.require_live_at(now)?;
            if Instant::now() >= deadline {
                return Err(AgentdIntelligenceProductError::TimedOut);
            }
        }

        match outcome {
            CanonicalRunOutcomeV1::Ready(envelope) => {
                let mut oracle = FileBackedFreshnessOracleV1::new(
                    self.authority_file.clone(),
                    self.authority_verifier.clone(),
                    std::sync::Arc::clone(&self.authority_rollback),
                );
                validate_current_snapshot(&snapshot, &mut oracle)
                    .map_err(AgentdIntelligenceProductError::Canonical)?;
                let dispatch_proposal_digest = canonical_dispatch_proposal_digest_v2(
                    envelope.envelope_digest,
                    snapshot.revocation_frontier_digest(),
                    canonical_request_digest,
                );
                let mut body = b"hepta.agentd.intelligence-body.v1\0".to_vec();
                body.extend_from_slice(snapshot.digest().as_array());
                body.extend_from_slice(&snapshot.body_generation().get().to_be_bytes());
                let body_digest = Digest32::of_bytes(&body);
                let mut run_snapshot = crate::AgentRunSnapshot {
                    run_id: envelope.run_id.to_string(),
                    request_digest: envelope.trace_digest.to_string(),
                    objective_digest: envelope.objective_digest.to_string(),
                    body_digest: body_digest.to_string(),
                    artifact_set_digest: snapshot.digest().to_string(),
                    authority_epoch: snapshot.authority_epoch(),
                    generation,
                    fence_digest,
                    deadline_ms,
                };
                if let (Some(original), Some((entered, deadline))) = (&run_start, durable_window) {
                    let now = crate::intelligence_run_start::wall_clock_micros()?;
                    if now < entered {
                        return Err(AgentdIntelligenceProductError::Clock);
                    }
                    original.require_live_at(now)?;
                    if Instant::now() >= deadline {
                        return Err(AgentdIntelligenceProductError::TimedOut);
                    }
                    run_snapshot = original.runtime_snapshot();
                }
                let context_attachment = crate::AgentContextAttachment {
                    run_id: run_snapshot.run_id.clone(),
                    request_digest: run_snapshot.request_digest.clone(),
                    objective_digest: run_snapshot.objective_digest.clone(),
                    body_digest: run_snapshot.body_digest.clone(),
                    artifact_set_digest: run_snapshot.artifact_set_digest.clone(),
                    authority_epoch: run_snapshot.authority_epoch,
                    generation: run_snapshot.generation,
                    fence_digest: run_snapshot.fence_digest.clone(),
                    deadline_ms: run_snapshot.deadline_ms,
                    context_digest: envelope.context_receipt_digest.to_string(),
                    compilation_receipt_digest: envelope.envelope_digest.to_string(),
                };
                Ok(AgentdIntelligenceProductOutcomeV1::Ready(Box::new(
                    PreparedAgentdIntelligenceRunV1 {
                        original_envelope: std::sync::Arc::new(envelope.clone()),
                        envelope,
                        dispatch_proposal_digest,
                        canonical_request_digest,
                        snapshot,
                        candidate_ids,
                        run_snapshot,
                        context_attachment,
                        run_start,
                        run_start_deadline: durable_window.map(|(_, deadline)| deadline),
                    },
                )))
            }
            CanonicalRunOutcomeV1::Abstained(_) => {
                Ok(AgentdIntelligenceProductOutcomeV1::Abstained)
            }
            CanonicalRunOutcomeV1::SlowPath(_) => Ok(AgentdIntelligenceProductOutcomeV1::SlowPath),
        }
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
                let admitted = coordinator
                    .start_run(
                        wall_clock_ms()?,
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
                let attachment = prepared.context_attachment();
                let run_receipt = coordinator
                    .attach_context(
                        wall_clock_ms()?,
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
        );
        validate_current_snapshot(&snapshot, &mut oracle)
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
        );
        validate_current_snapshot(&pending.snapshot, &mut oracle)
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
