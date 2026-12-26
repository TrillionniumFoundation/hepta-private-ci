//! Preserve the original canonical preparation window while observing actual work.

use super::evaluation_profile::EvaluationEvidenceV1;
use super::evaluation_profile::EvaluationInputV1;
use super::evaluation_profile::EvaluationSessionV1;
use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(super) async fn prepare_with_run_fence(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence_profile(
            request,
            inputs,
            generation,
            fence_digest,
            run_start,
            EvaluationInputV1::Current,
        )
        .await
    }

    pub(super) async fn prepare_with_run_fence_profile(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
        profile: EvaluationInputV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence_profile_cell(
            request, inputs, generation, fence_digest, run_start, profile, None,
        )
        .await
        .map(|(outcome, _)| outcome)
    }

    pub(super) async fn prepare_with_run_fence_profile_cell(
        &self,
        request: CanonicalIntelligenceRunRequestV1,
        mut inputs: AgentdIntelligenceOwnerInputsV1,
        generation: u64,
        fence_digest: String,
        run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
        profile: EvaluationInputV1,
        mut cell: Option<super::cell_runner::CellRunWindowV1>,
    ) -> Result<
        (AgentdIntelligenceProductOutcomeV1, Option<crate::AgentdCellScoredPolicyV1>),
        AgentdIntelligenceProductError,
    > {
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
        if cell.is_some() && !matches!(&profile, EvaluationInputV1::Current) {
            return Err(AgentdIntelligenceProductError::MixedEvaluationProfile);
        }
        let cell_evaluation = match cell.as_mut() {
            None => None,
            Some(window) => {
                let prebuilt = inputs.signed_evaluation.take();
                match window.selected_evaluation.take() {
                    Some(port) => Some(AgentdEvaluationMaterialV1::ForSelected(port)),
                    None => prebuilt.map(|signed| {
                        AgentdEvaluationMaterialV1::Prebuilt(Box::new(signed))
                    }),
                }
            }
        };
        let cell_evaluation = match cell_evaluation {
            None => None,
            Some(material) => {
                let trust = self.evaluation_trust.as_ref()
                    .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                Some((std::sync::Arc::clone(trust), material))
            }
        };
        let evidence = match profile {
            EvaluationInputV1::Current => inputs
                .signed_evaluation
                .take()
                .map(|signed| EvaluationEvidenceV1::Current(Box::new(signed))),
            EvaluationInputV1::Source16d(signed) => {
                if inputs.signed_evaluation.is_some() {
                    return Err(AgentdIntelligenceProductError::MixedEvaluationProfile);
                }
                Some(EvaluationEvidenceV1::Source16d(signed))
            }
            EvaluationInputV1::Product(signed) => {
                if inputs.signed_evaluation.is_some() {
                    return Err(AgentdIntelligenceProductError::MixedEvaluationProfile);
                }
                Some(EvaluationEvidenceV1::Product(signed))
            }
        };
        let product_qualification = match &evidence {
            Some(EvaluationEvidenceV1::Product(signed)) => match signed.as_ref() {
                AgentdSignedEvaluationInputV2::Product(product) => {
                    Some(product.qualification.clone())
                }
                AgentdSignedEvaluationInputV2::Action(_) => None,
            },
            _ => None,
        };
        let signed_evaluation = match evidence {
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
        let worker_deadline = match durable_window {
            Some((_, deadline)) => deadline,
            None => started
                .checked_add(Duration::from_micros(timeout_micros))
                .ok_or(AgentdIntelligenceProductError::Clock)?,
        };
        let worker_deadline = cell.as_ref().map_or(worker_deadline, |window| {
            worker_deadline.min(window.deadline)
        });
        let cell_runtime = cell.as_ref().map(|_| tokio::runtime::Handle::current());
        let (outcome, canonical_request_digest, cell_policy) = self
            .run_owner_work_until(worker_deadline, move || {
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
                        Some(match signed {
                            EvaluationEvidenceV1::Current(signed) => {
                                EvaluationSessionV1::Current(Box::new(AgentdEvaluationSessionV1 {
                                    run_id: request.run_id.clone(),
                                    current_owner,
                                    trust,
                                    signed: *signed,
                                }))
                            }
                            EvaluationEvidenceV1::Product(signed) => {
                                EvaluationSessionV1::Product(Box::new(
                                    super::product_evaluation::AgentdEvaluationSessionV2 {
                                        run_id: request.run_id.clone(),
                                        current_owner,
                                        trust,
                                        signed: *signed,
                                        policy_digest: inputs.intuition_request.policy_digest,
                                        policy_generation: inputs.intuition_request.policy_generation,
                                    },
                                ))
                            }
                            EvaluationEvidenceV1::Source16d(signed) => {
                                EvaluationSessionV1::Source16d(Box::new(
                                    crate::intelligence_evaluation_source16d_v1::AgentdEvaluationSessionV1 {
                                        run_id: request.run_id.clone(),
                                        current_owner,
                                        trust,
                                        signed: *signed,
                                    },
                                ))
                            }
                        })
                    }
                };
                let cell_evaluation_source = match cell_evaluation {
                    None => None,
                    Some((trust, material)) => {
                        let mut oracle = FileBackedFreshnessOracleV1::new(
                            authority_file.clone(),
                            authority_verifier.clone(),
                            std::sync::Arc::clone(&authority_rollback),
                        )
                        .with_telemetry(std::sync::Arc::clone(&worker_telemetry));
                        let owner_id = StableId::new("learning.eval")
                            .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                        let current_owner = oracle.current(&owner_id)
                            .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                            .map_err(AgentdIntelligenceProductError::Canonical)?;
                        Some(AgentdEvaluationSourceV1 {
                            run_id: request.run_id.clone(),
                            current_owner,
                            trust,
                            material,
                        })
                    }
                };
                let commitment_request = request.clone();
                let inner = AgentdOwnerPortsV1::new(inputs, evaluation_session);
                let inner = match cell {
                    None => inner,
                    Some(window) => inner.with_cell(
                        window.expected_scopes,
                        window.stage,
                        cell_runtime.ok_or(AgentdIntelligenceProductError::CellRunBindingMismatch)?,
                        worker_deadline,
                        cell_evaluation_source,
                    ),
                };
                let mut ports = ObservedAgentdOwnerPortsV1::new(
                    inner,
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
                suspend_after_ndu(request, &mut ports, &mut oracle, worker_deadline)
                    .and_then(codex_hepta_intelligence::CanonicalNduPrefixV1::resume)
                    .and_then(|outcome| {
                        let canonical_request_digest =
                            crate::intelligence_ingress::canonical_intelligence_request_digest_v1(
                                &commitment_request,
                            )?;
                        Ok((outcome, canonical_request_digest, ports.take_cell_policy()))
                    })
                    .inspect_err(|error| worker_telemetry.record_canonical_error(error))
                    .map_err(AgentdIntelligenceProductError::Canonical)
            })
            .await?;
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
                    let mut oracle = FileBackedFreshnessOracleV1::new(
                        authority_file,
                        authority_verifier,
                        authority_rollback,
                    )
                    .with_telemetry(std::sync::Arc::clone(&final_telemetry));
                    validate_current_snapshot(&final_snapshot, &mut oracle)
                        .inspect_err(|error| final_telemetry.record_canonical_error(error))
                        .map_err(AgentdIntelligenceProductError::Canonical)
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
                        run_start,
                        run_start_deadline: durable_window.map(|_| worker_deadline),
                        product_qualification,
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
