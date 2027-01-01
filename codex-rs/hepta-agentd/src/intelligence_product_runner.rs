//! Bounded execution of the existing canonical owner composition.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub fn new(
        authority_file: PathBuf,
        authority_verifier: IntelligenceAuthorityVerifierV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if !authority_file.is_absolute()
            || authority_verifier.signer_id.is_empty()
            || authority_verifier.signer_id.len() > 128
            || authority_verifier.signer_id.as_bytes().contains(&0)
            || VerifyingKey::from_bytes(&authority_verifier.verifying_key).is_err()
        {
            return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier);
        }
        Ok(Self {
            worker_slots: std::sync::Arc::new(tokio::sync::Semaphore::new(
                MAX_CANONICAL_OWNER_WORKERS,
            )),
            authority_file,
            authority_verifier,
            evaluation_trust: None,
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

    // The permit belongs to the worker, not the request future. Aborting a
    // running spawn_blocking task cannot stop its computation; releasing its
    // permit on request timeout would allow unbounded abandoned work. A
    // preparation may hand the same permit to its final post-await read phase.
    pub(super) fn spawn_owner_work<F, T>(
        &self,
        work: F,
    ) -> Result<tokio::task::JoinHandle<T>, AgentdIntelligenceProductError>
    where
        F: FnOnce(tokio::sync::OwnedSemaphorePermit) -> T + Send + 'static,
        T: Send + 'static,
    {
        let permit = std::sync::Arc::clone(&self.worker_slots)
            .try_acquire_owned()
            .map_err(|_| AgentdIntelligenceProductError::Busy)?;
        Ok(tokio::task::spawn_blocking(move || work(permit)))
    }

    pub(super) async fn await_owner_work<T>(
        deadline: tokio::time::Instant,
        mut worker: tokio::task::JoinHandle<T>,
    ) -> Result<T, AgentdIntelligenceProductError> {
        let remaining = deadline.saturating_duration_since(tokio::time::Instant::now());
        let outcome = timeout(remaining, &mut worker)
            .await
            .map_err(|_| {
                worker.abort();
                AgentdIntelligenceProductError::TimedOut
            })?
            .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
        // A ready JoinHandle may be polled before an already-expired timer.
        // It must not return a late preparation or restart a phase's budget.
        if tokio::time::Instant::now() >= deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(outcome)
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
            .map(|result| result.outcome)
    }

    /// The signed ObjectiveStart path supplies the previously revalidated durable
    /// RunStart. Its Running epoch may differ from the daemon's process spawn.
    #[cfg(test)]
    pub(crate) async fn prepare_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence(
            request,
            AgentdIntelligenceOwnerInputsV2::Legacy(Box::new(inputs)),
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            None,
            None,
        )
        .await
        .map(|result| result.outcome)
    }

    /// Test the selected-Cell route without changing the legacy helper's API.
    #[cfg(test)]
    pub(crate) async fn prepare_selected_cells_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        memory_cells: Option<std::sync::Arc<crate::AgentdMemoryCellRunV1>>,
    ) -> Result<AgentdCanonicalOwnerResultV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence(
            request,
            AgentdIntelligenceOwnerInputsV2::Legacy(Box::new(inputs)),
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            None,
            memory_cells,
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
        memory_cells: Option<std::sync::Arc<crate::AgentdMemoryCellRunV1>>,
    ) -> Result<AgentdCanonicalOwnerResultV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence(
            request,
            inputs,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            Some(budget),
            memory_cells,
        )
        .await
    }

    async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        mut inputs: AgentdIntelligenceOwnerInputsV2,
        generation: u64,
        fence_digest: String,
        invocation_budget: Option<AgentdInvocationBudgetV1>,
        memory_cells: Option<std::sync::Arc<crate::AgentdMemoryCellRunV1>>,
    ) -> Result<AgentdCanonicalOwnerResultV1, AgentdIntelligenceProductError> {
        if memory_cells.is_some()
            && !matches!(&inputs, AgentdIntelligenceOwnerInputsV2::Legacy(_))
        {
            return Err(AgentdIntelligenceProductError::CurrentNeuron(
                AgentdMemoryNeuronErrorV1::RunBinding,
            ));
        }
        let candidate_ids = request
            .legal_candidates
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect::<Vec<_>>();
        let intuition_ids = inputs
            .intuition_request()
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect::<Vec<_>>();
        if candidate_ids != intuition_ids {
            return Err(AgentdIntelligenceProductError::CandidateSetMismatch);
        }

        let snapshot = request.snapshot.clone();
        let timeout_micros = request.budget.total_micros;
        let invocation_budget = invocation_budget
            .map(|budget| budget.constrain(timeout_micros))
            .transpose()?;
        let (deadline, deadline_ms) = match &invocation_budget {
            Some(budget) => (budget.deadline, budget.deadline_ms()),
            None => {
                let deadline = tokio::time::Instant::now()
                    .checked_add(Duration::from_micros(timeout_micros))
                    .ok_or(AgentdIntelligenceProductError::Clock)?;
                let started_ms = wall_clock_ms()?;
                let timeout_ms = timeout_micros.saturating_add(999) / 1_000;
                let deadline_ms = started_ms
                    .checked_add(timeout_ms.max(1))
                    .ok_or(AgentdIntelligenceProductError::Clock)?;
                (deadline, deadline_ms)
            }
        };
        let authority_file = self.authority_file.clone();
        let authority_verifier = self.authority_verifier.clone();
        let signed_evaluation = match &mut inputs {
            AgentdIntelligenceOwnerInputsV2::Legacy(inputs) => inputs.signed_evaluation.take(),
            AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(inputs) => {
                inputs.signed_evaluation.take()
            }
            AgentdIntelligenceOwnerInputsV2::CurrentMemory(inputs) => {
                inputs.signed_evaluation.take()
            }
        };
        let evaluation_trust = match &signed_evaluation {
            None => None,
            Some(_) => Some(std::sync::Arc::clone(
                self.evaluation_trust
                    .as_ref()
                    .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?,
            )),
        };
        let memory_route = !matches!(&inputs, AgentdIntelligenceOwnerInputsV2::Legacy(_));
        let current_prompt = matches!(
            &inputs,
            AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(_)
        );
        let current_utility = match &inputs {
            AgentdIntelligenceOwnerInputsV2::Legacy(_) => false,
            AgentdIntelligenceOwnerInputsV2::CurrentMemory(inputs) => matches!(
                &inputs.utility,
                AgentdMemoryUtilityInputsV1::CurrentOwner(_)
            ),
            AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(inputs) => matches!(
                &inputs.utility,
                AgentdMemoryUtilityInputsV1::CurrentOwner(_)
            ),
        };
        let body_generation = snapshot.body_generation().get();
        let work = move |permit| {
            let evaluation_session = match signed_evaluation {
                None => None,
                Some(signed) => {
                    let trust = evaluation_trust
                        .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                    let mut oracle = FileBackedFreshnessOracleV1::new(
                        authority_file.clone(),
                        authority_verifier.clone(),
                    );
                    let owner_id = StableId::new("learning.eval")
                        .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                    let current_owner = oracle
                        .current(&owner_id)
                        .map_err(AgentdIntelligenceProductError::Canonical)?;
                    Some(AgentdEvaluationSessionV1 {
                        run_id: request.run_id.clone(),
                        current_owner,
                        trust,
                        signed,
                    })
                }
            };
            let mut ports = match inputs {
                AgentdIntelligenceOwnerInputsV2::Legacy(inputs) => {
                    AgentdOwnerPortsV1::new(*inputs, evaluation_session)
                }
                AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(inputs) => {
                    AgentdOwnerPortsV1::new_memory_context(
                        *inputs,
                        evaluation_session,
                        body_generation,
                        deadline_ms,
                    )
                }
                AgentdIntelligenceOwnerInputsV2::CurrentMemory(inputs) => {
                    AgentdOwnerPortsV1::new_memory(
                        *inputs,
                        evaluation_session,
                        body_generation,
                        deadline_ms,
                    )
                }
            };
            ports.memory_cells = memory_cells;
            let mut oracle = FileBackedFreshnessOracleV1::new(authority_file, authority_verifier);
            let outcome = prepare_intelligence_run(request, &mut ports, &mut oracle)
                .map_err(AgentdIntelligenceProductError::Canonical)?;
            Ok::<_, AgentdIntelligenceProductError>((
                outcome,
                ports.memory_observation,
                ports.utility_observation,
                ports.prompt_observation,
                ports.effective_intuition_request,
                permit,
            ))
        };
        let worker = match invocation_budget {
            Some(budget) => tokio::task::spawn_blocking(move || work(budget.permit)),
            None => self.spawn_owner_work(work)?,
        };
        let (
            outcome,
            memory_observation,
            utility_observation,
            prompt_observation,
            intuition_request,
            permit,
        ) = Self::await_owner_work(deadline, worker).await??;

        let outcome = match outcome {
            CanonicalRunOutcomeV1::Ready(envelope) => {
                let authority_file = self.authority_file.clone();
                let authority_verifier = self.authority_verifier.clone();
                let final_snapshot = snapshot.clone();
                let worker = tokio::task::spawn_blocking(move || {
                    let _permit = permit;
                    let mut oracle =
                        FileBackedFreshnessOracleV1::new(authority_file, authority_verifier);
                    validate_current_snapshot(&final_snapshot, &mut oracle)
                        .map_err(AgentdIntelligenceProductError::Canonical)?;
                    if memory_route {
                        memory_observation
                            .as_ref()
                            .ok_or(AgentdIntelligenceProductError::CurrentNeuron(
                                AgentdMemoryNeuronErrorV1::MissingObservation,
                            ))?
                            .revalidate()
                            .map_err(AgentdIntelligenceProductError::CurrentNeuron)?;
                    }
                    if current_prompt {
                        prompt_observation
                            .as_ref()
                            .ok_or_else(|| {
                                AgentdIntelligenceProductError::CurrentContext(
                                    crate::AgentdPromptPipelineError::CandidateSource(
                                        "missing current prompt observation".to_owned(),
                                    ),
                                )
                            })?
                            .revalidate()
                            .map_err(AgentdIntelligenceProductError::CurrentContext)?;
                    }
                    if current_utility {
                        utility_observation
                            .as_ref()
                            .ok_or(AgentdIntelligenceProductError::CurrentUtility(
                                AgentdNduOwnerErrorV1::MissingObservation,
                            ))?
                            .revalidate()
                            .map_err(AgentdIntelligenceProductError::CurrentUtility)?;
                    }
                    Ok::<_, AgentdIntelligenceProductError>(prompt_observation)
                });
                let prompt_observation = Self::await_owner_work(deadline, worker).await??;
                let mut bytes = b"hepta.agentd.intelligence-dispatch-proposal.v1\0".to_vec();
                bytes.extend_from_slice(envelope.envelope_digest.as_array());
                bytes.extend_from_slice(snapshot.revocation_frontier_digest().as_array());
                let dispatch_proposal_digest = Digest32::of_bytes(&bytes);
                let mut body = b"hepta.agentd.intelligence-body.v1\0".to_vec();
                body.extend_from_slice(snapshot.digest().as_array());
                body.extend_from_slice(&snapshot.body_generation().get().to_be_bytes());
                let body_digest = Digest32::of_bytes(&body);
                let run_snapshot = crate::AgentRunSnapshot {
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
                if tokio::time::Instant::now() >= deadline {
                    return Err(AgentdIntelligenceProductError::TimedOut);
                }
                Ok(AgentdIntelligenceProductOutcomeV1::Ready(
                    PreparedAgentdIntelligenceRunV1 {
                        original_envelope: envelope.clone(),
                        envelope,
                        dispatch_proposal_digest,
                        snapshot,
                        candidate_ids,
                        run_snapshot,
                        context_attachment,
                        prompt_observation,
                    },
                ))
            }
            CanonicalRunOutcomeV1::Abstained(_) => {
                Ok(AgentdIntelligenceProductOutcomeV1::Abstained)
            }
            CanonicalRunOutcomeV1::SlowPath(_) => Ok(AgentdIntelligenceProductOutcomeV1::SlowPath),
        }?;
        Ok(AgentdCanonicalOwnerResultV1 {
            outcome,
            intuition_request,
        })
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
        );
        validate_current_snapshot(&snapshot, &mut oracle)
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        match journal.append_qualification(expected_predecessor, event.clone()) {
            Ok(receipt) => Ok(receipt),
            Err(DurableLedgerError::Indeterminate | DurableLedgerError::Io(_)) => Err(
                AgentdIntelligenceLedgerError::Indeterminate(PendingIntelligenceLedgerAppendV1 {
                    expected_predecessor,
                    snapshot,
                    event,
                }),
            ),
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
        );
        validate_current_snapshot(&pending.snapshot, &mut oracle)
            .map_err(AgentdIntelligenceLedgerError::Currentness)?;
        journal
            .append_qualification(pending.expected_predecessor, pending.event)
            .map_err(AgentdIntelligenceLedgerError::Ledger)
    }
}
