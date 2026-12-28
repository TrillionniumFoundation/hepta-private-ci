//! Preserve the original canonical preparation window while observing actual work.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(super) async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
        mode: AgentdPreparationModeV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence_and_cell(
            request,
            inputs,
            generation,
            fence_digest,
            run_start,
            mode,
            /*cell*/ None,
        )
        .await
        .map(|(outcome, _)| outcome)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) async fn prepare_with_run_fence_and_cell(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        mut inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
        mode: AgentdPreparationModeV1,
        mut cell: Option<CellPreparationV1>,
    ) -> Result<
        (
            AgentdIntelligenceProductOutcomeV1,
            Option<super::CapturedCellPolicyV1>,
        ),
        AgentdIntelligenceProductError,
    > {
        let selected_evaluation = cell
            .as_mut()
            .and_then(|cell| cell.selected_evaluation.take());
        let cell_execution = tokio::runtime::Handle::current();
        let AgentdPreparationModeV1 {
            evaluation: evaluation_mode,
            prompt_delivery,
            writer_custody,
            original_deadline,
            #[cfg(any(unix, test))]
            objective_publication,
            #[cfg(unix)]
            checkpointed_custody,
        } = mode;
        #[cfg(any(unix, test))]
        if objective_publication.is_some()
            != run_start.as_ref().is_some_and(
                super::super::intelligence_run_start::RunStartProvenance::is_checkpointed,
            )
        {
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        #[cfg(unix)]
        if objective_publication
            .as_ref()
            .is_some_and(super::checkpointed_preparation::CheckpointedObjectiveValidationV1::is_authenticated_replay)
            != checkpointed_custody
                .as_ref()
                .is_some_and(crate::AgentdCheckpointedIntelligenceInvocationContextV1::authenticated_replay)
        {
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        #[cfg(unix)]
        if let Some(context) = &checkpointed_custody {
            let original = run_start
                .as_ref()
                .ok_or(AgentdIntelligenceProductError::Run(
                    crate::AgentRunError::MixedSnapshot,
                ))?;
            context.require_provenance(original)?;
        }
        let prompt_delivery = prompt_delivery.map(std::sync::Arc::new);
        if let Some(prompt) = &prompt_delivery {
            prompt
                .require_request(&request)
                .map_err(AgentdIntelligenceProductError::Canonical)?;
        }
        let worker_prompt_delivery = prompt_delivery.clone();
        let final_writer_custody = writer_custody.clone();
        #[cfg(unix)]
        let worker_checkpointed_custody = checkpointed_custody.clone();
        #[cfg(unix)]
        let final_checkpointed_custody = checkpointed_custody.clone();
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
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::CandidateSetMismatch);
        }

        self.telemetry.record_candidate_count(candidate_ids.len());
        let snapshot = request.snapshot.clone();
        let timeout_micros = request.budget.total_micros;
        let started = Instant::now();
        let durable_window = match &run_start {
            Some(original) => {
                let now = crate::intelligence_run_start::wall_clock_micros()?;
                let remaining = original.remaining_budget_at(now, timeout_micros)?;
                let deadline = started
                    .checked_add(Duration::from_micros(remaining))
                    .ok_or(AgentdIntelligenceProductError::Clock)?;
                Some((
                    now,
                    original_deadline.map_or(deadline, |original| original.min(deadline)),
                ))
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
        let policy_digest = inputs.intuition_request.policy_digest;
        let policy_generation = inputs.intuition_request.policy_generation;
        let product_qualification = match (&evaluation_mode, &inputs.signed_evaluation) {
            (
                AgentdEvaluationModeV1::Signed,
                Some(AgentdSignedEvaluationInputV2::Product(product)),
            ) => Some(product.qualification.clone()),
            (AgentdEvaluationModeV1::Product(product), None) => Some(product.qualification.clone()),
            _ => None,
        };
        // Reject untrusted or mixed evidence before admitting any blocking work.
        // The current-owner file read remains in the same bounded worker below.
        let signed = match inputs.signed_evaluation.take() {
            Some(AgentdSignedEvaluationInputV2::Action(_))
                if selected_evaluation.is_some()
                    && matches!(&evaluation_mode, AgentdEvaluationModeV1::Signed) =>
            {
                None
            }
            signed => signed,
        };
        let selected_evaluation = if let Some(port) = selected_evaluation {
            let trust = self
                .evaluation_trust
                .as_ref()
                .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
            Some((std::sync::Arc::clone(trust), port))
        } else {
            None
        };
        let evaluation_input = match (evaluation_mode, signed) {
            (AgentdEvaluationModeV1::Signed, None) => None,
            (AgentdEvaluationModeV1::Product(_), Some(_)) => {
                return Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        stage: CanonicalStageV1::EvaluationAdmitted,
                        class: CanonicalPortFailureClassV1::Rejected,
                        evidence_digest: Digest32::of_bytes(
                            b"hepta.agentd.product-evaluation.mixed-input.v1",
                        ),
                    },
                ));
            }
            (mode, signed) => {
                let trust = self
                    .evaluation_trust
                    .as_ref()
                    .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                Some((std::sync::Arc::clone(trust), mode, signed))
            }
        };
        let worker_original = run_start.clone();
        let worker_telemetry = std::sync::Arc::clone(&self.telemetry);
        // File reads, owner work and the final freshness fence all share this
        // first absolute cutoff, including the non-durable entry.
        let worker_deadline = match durable_window {
            Some((_, deadline)) => deadline,
            None => started
                .checked_add(Duration::from_micros(timeout_micros))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        let (outcome, canonical_request_digest, cell_policy) = self
            .run_owner_work_until(worker_deadline, move || {
                let _writer_custody = writer_custody;
                #[cfg(unix)]
                if let Some(context) = &worker_checkpointed_custody {
                    context.require_live_for_preparation()?;
                }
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
                let evaluation_session = match evaluation_input {
                    None => None,
                    Some((trust, mode, signed)) => {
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
                        Some(match mode {
                            AgentdEvaluationModeV1::Signed => {
                                AgentdOwnerEvaluationSessionV1::Signed(Box::new(
                                    AgentdEvaluationSessionV2 {
                                        run_id: request.run_id.clone(),
                                        current_owner,
                                        trust,
                                        signed: signed.ok_or(
                                            AgentdIntelligenceProductError::InvalidAuthorityVerifier,
                                        )?,
                                        policy_digest,
                                        policy_generation,
                                    },
                                ))
                            }
                            AgentdEvaluationModeV1::Product(product) => {
                                AgentdOwnerEvaluationSessionV1::Product(Box::new(
                                    AgentdProductEvaluationSessionV1 {
                                        run_id: request.run_id.clone(),
                                        current_owner,
                                        trust,
                                        product: *product,
                                    },
                                ))
                            }
                        })
                    }
                };
                let selected_evaluation = if let Some((trust, port)) = selected_evaluation {
                    let mut oracle = FileBackedFreshnessOracleV1::new(
                        authority_file.clone(), authority_verifier.clone(),
                        std::sync::Arc::clone(&authority_rollback),
                    ).with_telemetry(std::sync::Arc::clone(&worker_telemetry));
                    let owner_id = StableId::new("learning.eval")
                        .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                    let current_owner = oracle.current(&owner_id)
                        .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                        .map_err(AgentdIntelligenceProductError::Canonical)?;
                    Some(AgentdEvaluationSourceV1 {
                        run_id: request.run_id.clone(), current_owner, trust,
                        port,
                    })
                } else {
                    None
                };
                let commitment_request = request.clone();
                let owner_ports = AgentdOwnerPortsV1::new(inputs, evaluation_session)
                    .with_prompt_delivery(worker_prompt_delivery)
                    .with_cell(cell, cell_execution, worker_deadline, selected_evaluation);
                #[cfg(any(unix, test))]
                let owner_ports = owner_ports.with_objective_publication(objective_publication);
                let mut ports = ObservedAgentdOwnerPortsV1::new(
                    owner_ports,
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
                let result = suspend_after_ndu(request, &mut ports, &mut oracle, worker_deadline)
                    .and_then(codex_hepta_intelligence::CanonicalNduPrefixV1::resume)
                    .and_then(|outcome| {
                        let canonical_request_digest =
                            crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
                                &commitment_request,
                            )?;
                        Ok((outcome, canonical_request_digest))
                    })
                    .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                    .map_err(AgentdIntelligenceProductError::Canonical);
                #[cfg(unix)]
                if let Some(context) = &worker_checkpointed_custody {
                    context.require_live_for_preparation()?;
                }
                let (outcome, request_digest) = result?;
                Ok((outcome, request_digest, ports.take_cell_policy()))
            })
            .await?;
        #[cfg(unix)]
        if let Some(context) = &checkpointed_custody {
            context.require_live_for_preparation()?;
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
                self.run_owner_work_until(worker_deadline, move || {
                    let _writer_custody = final_writer_custody;
                    #[cfg(unix)]
                    if let Some(context) = &final_checkpointed_custody {
                        context.require_live_for_preparation()?;
                    }
                    let mut oracle = FileBackedFreshnessOracleV1::new(
                        authority_file,
                        authority_verifier,
                        authority_rollback,
                    )
                    .with_telemetry(std::sync::Arc::clone(&final_telemetry));
                    let result = validate_current_snapshot(&final_snapshot, &mut oracle)
                        .inspect_err(|error| final_telemetry.record_canonical_error(error))
                        .map_err(AgentdIntelligenceProductError::Canonical);
                    #[cfg(unix)]
                    if let Some(context) = &final_checkpointed_custody {
                        context.require_live_for_preparation()?;
                    }
                    result
                })
                .await?;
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
                        product_qualification,
                        run_start,
                        run_start_deadline: durable_window.map(|(_, deadline)| deadline),
                        prompt_delivery,
                    },
                ));
                // Assembly shares the original cutoff for both entry routes.
                // It cannot return Ready after the final IO worker's window.
                if Instant::now() >= worker_deadline {
                    return Err(AgentdIntelligenceProductError::TimedOut);
                }
                self.telemetry.record_ready();
                Ok((outcome, cell_policy))
            }
            CanonicalRunOutcomeV1::Abstained(_) => {
                self.telemetry.record_abstained();
                Ok((AgentdIntelligenceProductOutcomeV1::Abstained, cell_policy))
            }
            CanonicalRunOutcomeV1::SlowPath(_) => {
                self.telemetry.record_slow_path();
                Ok((AgentdIntelligenceProductOutcomeV1::SlowPath, cell_policy))
            }
        }
    }
}
