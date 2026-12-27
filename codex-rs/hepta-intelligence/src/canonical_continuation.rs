//! An in-process suspension after the actual Objective and NDU stages. The
//! same mutable ports and freshness oracle remain borrowed until resume/drop.
use super::*;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

#[path = "canonical_neural_publication.rs"]
mod neural_publication;
pub use neural_publication::CanonicalNeuralRequestV1;

struct Prefix {
    request: CanonicalIntelligenceRunRequestV1,
    legal: LegalActionCandidateSetV1,
    predecessor: Digest32,
    traces: Vec<CanonicalStageTraceV1>,
    output: BTreeMap<CanonicalStageV1, Digest32>,
}
#[derive(Clone, Copy)]
struct Window {
    overall: Instant,
    neural: Instant,
}
impl Window {
    fn cutoff(self, stage: CanonicalStageV1) -> Instant {
        if stage == CanonicalStageV1::NeuralSignalCollected {
            self.neural
        } else {
            self.overall
        }
    }
}
fn remaining(
    deadline: Instant,
    stage: CanonicalStageV1,
) -> Result<u64, CanonicalIntelligenceError> {
    let micros = u64::try_from(
        deadline
            .saturating_duration_since(Instant::now())
            .as_micros(),
    )
    .unwrap_or(u64::MAX);
    if micros == 0 {
        return Err(CanonicalIntelligenceError::ContinuationDeadline(stage));
    }
    Ok(micros)
}

/// Non-cloneable, non-serializable continuation bound to the two actual prefix
/// receipts, the original owner-port instances, oracle, and absolute windows.
pub struct CanonicalNduPrefixV1<'a, P, O> {
    prefix: Prefix,
    ports: &'a mut P,
    oracle: &'a mut O,
    window: Window,
    incarnation: Arc<()>,
    neural_request_issued: bool,
}
impl<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1> CanonicalNduPrefixV1<'_, P, O> {
    pub fn neural_deadline(&self) -> Instant {
        self.window.neural
    }

    pub fn neural_input(&self) -> Result<CanonicalPortInputV1, CanonicalIntelligenceError> {
        self.prefix
            .input(CanonicalStageV1::NeuralSignalCollected, Some(self.window))
    }

    /// Revalidate every frozen owner immediately before deferred physical
    /// work. Hosts call this again after acquisition/queueing, not just when
    /// extracting the input. The original absolute cutoff is never renewed.
    pub fn revalidate_neural_input(
        &mut self,
    ) -> Result<CanonicalPortInputV1, CanonicalIntelligenceError> {
        remaining(self.window.neural, CanonicalStageV1::NeuralSignalCollected)?;
        validate_current_snapshot(&self.prefix.request.snapshot, self.oracle)?;
        // A blocking freshness read may itself exhaust the original window.
        self.neural_input()
    }

    /// Revalidate all frozen owners after the pause before contacting the
    /// neural port. Neither NDU nor Objective runs a second time.
    pub fn resume(mut self) -> Result<CanonicalRunOutcomeV1, CanonicalIntelligenceError> {
        if self.neural_request_issued {
            return Err(CanonicalIntelligenceError::ContinuationBinding);
        }
        self.revalidate_neural_input()?;
        finish(
            self.prefix,
            self.ports,
            self.oracle,
            Some(self.window),
            P::collect_neural_signal,
        )
    }
}

/// The host must pass its existing absolute cutoff covering admission and
/// queue time. Deriving a new duration at resume would extend the run.
pub fn suspend_after_ndu<'a, P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1>(
    request: CanonicalIntelligenceRunRequestV1,
    ports: &'a mut P,
    oracle: &'a mut O,
    overall_deadline: Instant,
) -> Result<CanonicalNduPrefixV1<'a, P, O>, CanonicalIntelligenceError> {
    let stage = CanonicalStageV1::ObjectiveValidated;
    let entered = Instant::now();
    let overall = overall_deadline.min(
        entered
            .checked_add(Duration::from_micros(request.budget.total_micros))
            .ok_or(CanonicalIntelligenceError::InvalidBudget)?,
    );
    remaining(overall, stage)?;
    let prefix = prefix(
        request,
        ports,
        oracle,
        Some(Window {
            overall,
            neural: overall,
        }),
    )?;
    let neural = overall.min(
        Instant::now()
            .checked_add(Duration::from_micros(prefix.request.budget.neural_micros))
            .ok_or(CanonicalIntelligenceError::InvalidBudget)?,
    );
    remaining(neural, CanonicalStageV1::NeuralSignalCollected)?;
    Ok(CanonicalNduPrefixV1 {
        prefix,
        ports,
        oracle,
        window: Window { overall, neural },
        incarnation: Arc::new(()),
        neural_request_issued: false,
    })
}

pub fn prepare_intelligence_run<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1>(
    request: CanonicalIntelligenceRunRequestV1,
    ports: &mut P,
    oracle: &mut O,
) -> Result<CanonicalRunOutcomeV1, CanonicalIntelligenceError> {
    let p = prefix(request, ports, oracle, /*window*/ None)?;
    finish(
        p,
        ports,
        oracle,
        /*window*/ None,
        P::collect_neural_signal,
    )
}
fn prefix<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1>(
    request: CanonicalIntelligenceRunRequestV1,
    ports: &mut P,
    oracle: &mut O,
    window: Option<Window>,
) -> Result<Prefix, CanonicalIntelligenceError> {
    request.budget.validate()?;
    if request.snapshot.objective_digest() != request.legal_candidates.state_digest {
        return Err(CanonicalIntelligenceError::InvalidCandidateSet(
            "objective/state binding",
        ));
    }
    let legal = build_legal_candidates(request.legal_candidates.clone())?;
    let predecessor = legal.candidate_set_digest;
    let mut p = Prefix {
        request,
        legal,
        predecessor,
        traces: Vec::with_capacity(7),
        output: BTreeMap::new(),
    };
    p.stage(
        CanonicalStageV1::ObjectiveValidated,
        ports,
        oracle,
        window,
        P::validate_objective,
    )?;
    p.stage(
        CanonicalStageV1::UtilityEvaluated,
        ports,
        oracle,
        window,
        P::evaluate_utility,
    )?;
    Ok(p)
}

fn finish<P, O, N>(
    mut p: Prefix,
    ports: &mut P,
    oracle: &mut O,
    window: Option<Window>,
    neural: N,
) -> Result<CanonicalRunOutcomeV1, CanonicalIntelligenceError>
where
    P: CanonicalOwnerPortsV1,
    O: CanonicalFreshnessOracleV1,
    N: FnOnce(
        &mut P,
        &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1>,
{
    let snapshot_digest = p.request.snapshot.digest();
    p.stage(
        CanonicalStageV1::NeuralSignalCollected,
        ports,
        oracle,
        window,
        neural,
    )?;
    p.stage(
        CanonicalStageV1::PromptPortfolioBuilt,
        ports,
        oracle,
        window,
        P::build_prompt_portfolio,
    )?;
    let intuition = p.stage(
        CanonicalStageV1::IntuitionDecided,
        ports,
        oracle,
        window,
        P::decide_intuition,
    )?;
    let decision = decide_boundary(&p.request.run_id, p.legal.candidate_set_digest, &intuition)?;

    match &decision.decision {
        AdvisoryDecisionV1::Abstained | AdvisoryDecisionV1::SlowPath => {
            validate_current_snapshot(&p.request.snapshot, oracle)?;
            let trace_digest = digest_trace(
                &p.request.run_id,
                snapshot_digest,
                p.legal.candidate_set_digest,
                &p.traces,
            )?;
            let terminal = CanonicalTerminalReceiptV1 {
                run_id: p.request.run_id,
                snapshot_digest,
                candidate_set_digest: p.legal.candidate_set_digest,
                decision: decision.clone(),
                trace_digest,
                authority: AuthorityPosture::DENY_ALL,
            };
            if let Some(w) = window {
                remaining(w.overall, CanonicalStageV1::IntuitionDecided)?;
            }
            return Ok(match decision.decision {
                AdvisoryDecisionV1::Abstained => CanonicalRunOutcomeV1::Abstained(terminal),
                AdvisoryDecisionV1::SlowPath => CanonicalRunOutcomeV1::SlowPath(terminal),
                AdvisoryDecisionV1::Selected { .. } => unreachable!(),
            });
        }
        AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } => {
            if !p
                .legal
                .candidates
                .iter()
                .any(|candidate| &candidate.candidate_id == candidate_id)
            {
                return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                    "selected candidate absent",
                ));
            }
            if propensity.raw() == 0 {
                return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                    "selected propensity is zero",
                ));
            }
        }
    }

    let context = p.stage(
        CanonicalStageV1::ContextCompiled,
        ports,
        oracle,
        window,
        P::compile_context,
    )?;
    let context_binding = assemble_context(&decision, &context)?;
    p.stage(
        CanonicalStageV1::EvaluationAdmitted,
        ports,
        oracle,
        window,
        P::evaluate_candidate,
    )?;
    let Prefix {
        request,
        legal,
        predecessor,
        traces,
        output,
    } = p;
    // Revalidate every owner once more at the product handoff boundary. A
    // revocation, key rotation or owner generation change after its own stage
    // but before Agentd use must fail closed.
    validate_current_snapshot(&request.snapshot, oracle)?;

    let trace_digest = digest_trace(
        &request.run_id,
        snapshot_digest,
        legal.candidate_set_digest,
        &traces,
    )?;
    let utility_receipt_digest = stage_output(&output, CanonicalStageV1::UtilityEvaluated)?;
    let neural_receipt_digest = stage_output(&output, CanonicalStageV1::NeuralSignalCollected)?;
    let prompt_receipt_digest = stage_output(&output, CanonicalStageV1::PromptPortfolioBuilt)?;
    let context_receipt_digest = stage_output(&output, CanonicalStageV1::ContextCompiled)?;
    // The final chain predecessor is the admitted evaluation output, not an earlier stage.
    let evaluation_receipt_digest = predecessor;

    let mut bytes = b"hepta.intelligence.host-envelope.v1\0".to_vec();
    push_id(&mut bytes, &request.run_id)?;
    for digest in [
        snapshot_digest,
        request.snapshot.objective_digest(),
        legal.candidate_set_digest,
        utility_receipt_digest,
        neural_receipt_digest,
        prompt_receipt_digest,
        decision.decision_digest,
        context_receipt_digest,
        context_binding.assembly_digest,
        evaluation_receipt_digest,
        trace_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }

    if let Some(w) = window {
        remaining(w.overall, CanonicalStageV1::EvaluationAdmitted)?;
    }
    Ok(CanonicalRunOutcomeV1::Ready(IntelligenceHostEnvelopeV1 {
        run_id: request.run_id,
        snapshot_digest,
        objective_digest: request.snapshot.objective_digest(),
        candidate_set_digest: legal.candidate_set_digest,
        utility_receipt_digest,
        neural_receipt_digest,
        prompt_receipt_digest,
        decision,
        context_receipt_digest,
        context_binding_digest: context_binding.assembly_digest,
        evaluation_receipt_digest,
        trace_digest,
        envelope_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    }))
}

impl Prefix {
    fn input(
        &self,
        stage: CanonicalStageV1,
        window: Option<Window>,
    ) -> Result<CanonicalPortInputV1, CanonicalIntelligenceError> {
        let mut budget_micros = self.request.budget.for_stage(stage);
        if let Some(w) = window {
            budget_micros = budget_micros.min(remaining(w.cutoff(stage), stage)?);
        }
        Ok(CanonicalPortInputV1 {
            run_id: self.request.run_id.clone(),
            snapshot_digest: self.request.snapshot.digest(),
            objective_digest: self.request.snapshot.objective_digest(),
            candidate_set_digest: self.legal.candidate_set_digest,
            predecessor_digest: self.predecessor,
            budget_micros,
            stage,
        })
    }
    fn stage<P, O, F>(
        &mut self,
        stage: CanonicalStageV1,
        ports: &mut P,
        oracle: &mut O,
        window: Option<Window>,
        call: F,
    ) -> Result<CanonicalPortReceiptV1, CanonicalIntelligenceError>
    where
        P: CanonicalOwnerPortsV1,
        O: CanonicalFreshnessOracleV1,
        F: FnOnce(
            &mut P,
            &CanonicalPortInputV1,
        ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1>,
    {
        let owner = stage.owner();
        require_current(&self.request.snapshot, oracle, owner)?;
        let input = self.input(stage, window)?;
        let receipt =
            call(ports, &input).map_err(|failure| CanonicalIntelligenceError::PortFailure {
                stage,
                class: failure.class,
                evidence_digest: failure.evidence_digest,
            })?;
        validate_port_receipt(&input, owner, &receipt)?;
        let is_continue = matches!(receipt.decision, CanonicalPortDecisionV1::Continue);
        if (stage == CanonicalStageV1::IntuitionDecided) == is_continue {
            return Err(CanonicalIntelligenceError::UnexpectedDecision);
        }
        require_current(&self.request.snapshot, oracle, owner)?;
        if let Some(w) = window {
            remaining(w.cutoff(stage), stage)?;
        }
        self.predecessor = receipt.output_digest;
        self.output.insert(stage, receipt.output_digest);
        self.traces.push(CanonicalStageTraceV1 {
            stage,
            producer: receipt.producer.clone(),
            predecessor_digest: receipt.predecessor_digest,
            output_digest: receipt.output_digest,
        });
        Ok(receipt)
    }
}
