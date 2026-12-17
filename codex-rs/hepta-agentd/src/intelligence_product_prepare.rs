//! Preserve the original canonical preparation window while observing actual work.

use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    pub(super) async fn prepare_with_run_fence(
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
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::CandidateSetMismatch);
        }

        self.telemetry.record_candidate_count(candidate_ids.len());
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
                )
                .with_telemetry(std::sync::Arc::clone(&self.telemetry));
                let owner_id = StableId::new("learning.eval")
                    .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                let current_owner = oracle
                    .current(&owner_id)
                    .inspect_err(|error| self.telemetry.record_canonical_error(error))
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
        let worker_telemetry = std::sync::Arc::clone(&self.telemetry);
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
            let mut ports = ObservedAgentdOwnerPortsV1::new(
                AgentdOwnerPortsV1::new(inputs, evaluation_session),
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
            .inspect_err(|error| worker_telemetry.record_canonical_error(error))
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
                )
                .with_telemetry(std::sync::Arc::clone(&self.telemetry));
                validate_current_snapshot(&snapshot, &mut oracle)
                    .inspect_err(|error| self.telemetry.record_canonical_error(error))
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
                self.telemetry.record_ready();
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
