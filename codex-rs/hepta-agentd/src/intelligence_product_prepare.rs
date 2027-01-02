//! Preserve the original canonical preparation window while observing actual work.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(super) async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        mut inputs: AgentdIntelligenceOwnerInputsV2,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
        invocation_budget: Option<AgentdInvocationBudgetV1>,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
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
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::CandidateSetMismatch);
        }

        self.telemetry.record_candidate_count(candidate_ids.len());
        let snapshot = request.snapshot.clone();
        let timeout_micros = request.budget.total_micros;
        let invocation_budget = invocation_budget
            .map(|budget| budget.constrain(timeout_micros))
            .transpose()?;
        if let Some(budget) = &invocation_budget {
            let original = run_start
                .as_ref()
                .ok_or(AgentdIntelligenceProductError::Run(
                    crate::AgentRunError::MixedSnapshot,
                ))?;
            budget.require_provenance(original)?;
        }
        let started = Instant::now();
        let mut durable_window = match &run_start {
            Some(original) => {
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
        // Reject an untrusted signed input before admitting any blocking work.
        // Its current-owner file read belongs to the same bounded worker below.
        let signed_evaluation = match &mut inputs {
            AgentdIntelligenceOwnerInputsV2::Legacy(inputs) => inputs.signed_evaluation.take(),
            AgentdIntelligenceOwnerInputsV2::CurrentMemory(inputs) => {
                inputs.signed_evaluation.take()
            }
            AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(inputs) => {
                inputs.signed_evaluation.take()
            }
        };
        let signed_evaluation = match signed_evaluation {
            None => None,
            Some(signed) => {
                let trust = self
                    .evaluation_trust
                    .as_ref()
                    .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                Some((std::sync::Arc::clone(trust), signed))
            }
        };
        let worker_original = run_start.clone();
        let worker_telemetry = std::sync::Arc::clone(&self.telemetry);
        // File reads, owner work and the final freshness fence all share this
        // first absolute cutoff, including the non-durable entry.
        let mut worker_deadline = match durable_window {
            Some((_, deadline)) => deadline,
            None => started
                .checked_add(Duration::from_micros(timeout_micros))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        let mut preparation_deadline_ms = match (&run_start, durable_window) {
            (Some(original), Some((entered, _))) => {
                entered
                    .checked_add(original.remaining_budget_at(entered, timeout_micros)?)
                    .ok_or(AgentdIntelligenceProductError::Clock)?
                    / 1_000
            }
            _ => deadline_ms,
        };
        let permit = match &invocation_budget {
            Some(budget) => {
                worker_deadline = worker_deadline.min(budget.deadline.into_std());
                preparation_deadline_ms = preparation_deadline_ms.min(budget.deadline_ms());
                std::sync::Arc::clone(&budget.permit)
            }
            None => self.reserve_owner_capacity()?,
        };
        durable_window = durable_window.map(|(entered, _)| (entered, worker_deadline));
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
        let (
            outcome,
            canonical_request_digest,
            memory_observation,
            utility_observation,
            prompt_observation,
        ) = self
            .run_reserved_owner_work_until(
                worker_deadline,
                std::sync::Arc::clone(&permit),
                move || {
                    if let (Some(original), Some((entered, deadline))) =
                        (&worker_original, durable_window)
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
                    let evaluation_session = match signed_evaluation {
                        None => None,
                        Some((trust, signed)) => {
                            let mut oracle = FileBackedFreshnessOracleV1::new(
                                authority_file.clone(),
                                authority_verifier.clone(),
                                std::sync::Arc::clone(&authority_rollback),
                            )
                            .with_telemetry(std::sync::Arc::clone(&worker_telemetry));
                            let owner_id = StableId::new("learning.eval").map_err(|_| {
                                AgentdIntelligenceProductError::InvalidAuthorityVerifier
                            })?;
                            let current_owner = oracle
                                .current(&owner_id)
                                .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                                .map_err(AgentdIntelligenceProductError::Canonical)?;
                            Some(AgentdEvaluationSessionV1 {
                                run_id: request.run_id.clone(),
                                current_owner,
                                trust,
                                signed,
                            })
                        }
                    };
                    let commitment_request = request.clone();
                    let ports = match inputs {
                        AgentdIntelligenceOwnerInputsV2::Legacy(inputs) => {
                            AgentdOwnerPortsV1::new(*inputs, evaluation_session)
                        }
                        AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(inputs) => {
                            AgentdOwnerPortsV1::new_memory_context(
                                *inputs,
                                evaluation_session,
                                body_generation,
                                preparation_deadline_ms,
                            )
                        }
                        AgentdIntelligenceOwnerInputsV2::CurrentMemory(inputs) => {
                            AgentdOwnerPortsV1::new_memory(
                                *inputs,
                                evaluation_session,
                                body_generation,
                                preparation_deadline_ms,
                            )
                        }
                    };
                    let mut ports = ObservedAgentdOwnerPortsV1::new(
                        ports,
                        std::sync::Arc::clone(&worker_telemetry),
                    );
                    let mut oracle = FileBackedFreshnessOracleV1::new(
                        authority_file,
                        authority_verifier,
                        authority_rollback,
                    )
                    .with_telemetry(std::sync::Arc::clone(&worker_telemetry));
                    // Reuse the existing absolute-window continuation without pausing or
                    // rerunning any owner stage. Each stage retains its original budget.
                    let (outcome, canonical_request_digest) =
                        suspend_after_ndu(request, &mut ports, &mut oracle, worker_deadline)
                            .and_then(codex_hepta_intelligence::CanonicalNduPrefixV1::resume)
                            .and_then(|outcome| {
                                let canonical_request_digest =
                            crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
                                &commitment_request,
                            )?;
                                Ok((outcome, canonical_request_digest))
                            })
                            .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                            .map_err(AgentdIntelligenceProductError::Canonical)?;
                    let ports = ports.into_inner();
                    Ok((
                        outcome,
                        canonical_request_digest,
                        ports.memory_observation,
                        ports.utility_observation,
                        ports.prompt_observation,
                    ))
                },
            )
            .await?;
        if let Some(budget) = &invocation_budget {
            budget.require_live()?;
        }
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
                let final_snapshot = snapshot.clone();
                let authority_file = self.authority_file.clone();
                let authority_verifier = self.authority_verifier.clone();
                let authority_rollback = std::sync::Arc::clone(&self.authority_rollback);
                let final_telemetry = std::sync::Arc::clone(&self.telemetry);
                let prompt_observation = self
                    .run_reserved_owner_work_until(
                        worker_deadline,
                        std::sync::Arc::clone(&permit),
                        move || {
                            let mut oracle = FileBackedFreshnessOracleV1::new(
                                authority_file,
                                authority_verifier,
                                authority_rollback,
                            )
                            .with_telemetry(std::sync::Arc::clone(&final_telemetry));
                            validate_current_snapshot(&final_snapshot, &mut oracle)
                                .inspect_err(|error| final_telemetry.record_canonical_error(error))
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
                            Ok(prompt_observation)
                        },
                    )
                    .await?;
                if let Some(budget) = &invocation_budget {
                    budget.require_live()?;
                }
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
                let outcome = AgentdIntelligenceProductOutcomeV1::Ready(Box::new(
                    PreparedAgentdIntelligenceRunV1 {
                        original_envelope: std::sync::Arc::new(envelope.clone()),
                        envelope,
                        dispatch_proposal_digest,
                        canonical_request_digest,
                        snapshot,
                        candidate_ids,
                        run_snapshot,
                        context_attachment,
                        prompt_observation,
                        preparation_deadline_ms,
                        run_start,
                        run_start_deadline: durable_window.map(|(_, deadline)| deadline),
                    },
                ));
                // Assembly shares the original cutoff for both entry routes.
                // It cannot return Ready after the final IO worker's window.
                if Instant::now() >= worker_deadline {
                    return Err(AgentdIntelligenceProductError::TimedOut);
                }
                self.telemetry.record_ready();
                Ok(outcome)
            }
            CanonicalRunOutcomeV1::Abstained(_) => {
                self.telemetry.record_abstained();
                Ok(AgentdIntelligenceProductOutcomeV1::Abstained)
            }
            CanonicalRunOutcomeV1::SlowPath(_) => {
                self.telemetry.record_slow_path();
                Ok(AgentdIntelligenceProductOutcomeV1::SlowPath)
            }
        }
    }
}
