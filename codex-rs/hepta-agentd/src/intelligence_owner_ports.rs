//! Real owner implementations; instrumentation is a separate delegating adapter.

use super::*;
use std::collections::BTreeSet;

pub(super) struct AgentdOwnerPortsV1 {
    objective_envelope: Option<ObjectiveSourceEnvelopeV1>,
    objective_profile: Option<ObjectiveAdmissionProfileV1>,
    objective_context: Option<ObjectiveAdmissionContextV1>,
    #[cfg(any(unix, test))]
    objective_publication:
        Option<super::checkpointed_preparation::CheckpointedObjectiveValidationV1>,
    utility_contributions: Option<ContributionSet>,
    utility_profile: Option<UtilityProfile>,
    utility_scalarization: Option<Option<ScalarizationProfile>>,
    utility_policy: Option<EvaluationPolicyV1>,
    neural_config: Option<SparseConfig>,
    neural_tick: Option<SparseTick>,
    neural_previous: Option<Option<SparseCheckpoint>>,
    prompt_request: Option<OptimizationRequest>,
    intuition_request: Option<CalibratedDecisionRequestV1>,
    context_request: Option<CompilationRequest>,
    evaluation_request: Option<EvaluationRequest>,
    evaluation_session: Option<AgentdOwnerEvaluationSessionV1>,
    selected_candidate: Option<StableId>,
    prompt_delivery: Option<std::sync::Arc<crate::AgentdIntelligencePromptDeliveryV1>>,
    neural_output: Option<Digest32>,
    prompt_output: Option<Digest32>,
}

impl AgentdOwnerPortsV1 {
    pub(super) fn new(
        value: AgentdIntelligenceOwnerInputsV1,
        evaluation_session: Option<AgentdOwnerEvaluationSessionV1>,
    ) -> Self {
        Self {
            objective_envelope: Some(value.objective_envelope),
            objective_profile: Some(value.objective_profile),
            objective_context: Some(value.objective_context),
            #[cfg(any(unix, test))]
            objective_publication: None,
            utility_contributions: Some(value.utility_contributions),
            utility_profile: Some(value.utility_profile),
            utility_scalarization: Some(value.utility_scalarization),
            utility_policy: Some(value.utility_policy),
            neural_config: Some(value.neural_config),
            neural_tick: Some(value.neural_tick),
            neural_previous: Some(value.neural_previous),
            prompt_request: Some(value.prompt_request),
            intuition_request: Some(value.intuition_request),
            context_request: Some(value.context_request),
            evaluation_request: Some(value.evaluation_request),
            evaluation_session,
            selected_candidate: None,
            prompt_delivery: None,
            neural_output: None,
            prompt_output: None,
        }
    }

    pub(super) fn with_prompt_delivery(
        mut self,
        prompt: Option<std::sync::Arc<crate::AgentdIntelligencePromptDeliveryV1>>,
    ) -> Self {
        self.prompt_delivery = prompt;
        self
    }

    #[cfg(any(unix, test))]
    pub(super) fn with_objective_publication(
        mut self,
        publication: Option<super::checkpointed_preparation::CheckpointedObjectiveValidationV1>,
    ) -> Self {
        self.objective_publication = publication;
        self
    }

    pub(super) fn reject(stage: CanonicalStageV1, label: &'static str) -> CanonicalPortFailureV1 {
        let evidence = format!("hepta.agentd.intelligence.owner-failure.v1:{stage:?}:{label}");
        CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: Digest32::of_bytes(evidence.as_bytes()),
        }
    }

    fn receipt(
        input: &CanonicalPortInputV1,
        owner: &str,
        output_digest: Digest32,
        decision: CanonicalPortDecisionV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        if output_digest.is_zero() {
            return Err(Self::reject(input.stage, "zero output"));
        }
        let producer =
            StableId::new(owner).map_err(|_| Self::reject(input.stage, "producer identity"))?;
        Ok(CanonicalPortReceiptV1 {
            stage: input.stage,
            producer,
            snapshot_digest: input.snapshot_digest,
            predecessor_digest: input.predecessor_digest,
            output_digest,
            decision,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn within_budget(
        input: &CanonicalPortInputV1,
        started: Instant,
    ) -> Result<(), CanonicalPortFailureV1> {
        let elapsed = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        if elapsed > input.budget_micros {
            return Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::TimedOut,
                evidence_digest: Digest32::of_bytes(
                    format!(
                        "hepta.agentd.intelligence.stage-timeout.v1:{:?}:{elapsed}:{}",
                        input.stage, input.budget_micros
                    )
                    .as_bytes(),
                ),
            });
        }
        Ok(())
    }

    fn take<T>(
        slot: &mut Option<T>,
        stage: CanonicalStageV1,
        label: &'static str,
    ) -> Result<T, CanonicalPortFailureV1> {
        slot.take().ok_or_else(|| Self::reject(stage, label))
    }
}

impl CanonicalOwnerPortsV1 for AgentdOwnerPortsV1 {
    fn validate_objective(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let envelope = Self::take(
            &mut self.objective_envelope,
            input.stage,
            "objective envelope",
        )?;
        let profile = Self::take(
            &mut self.objective_profile,
            input.stage,
            "objective profile",
        )?;
        let context = Self::take(
            &mut self.objective_context,
            input.stage,
            "objective context",
        )?;
        let started = Instant::now();
        let candidates = &self
            .intuition_request
            .as_ref()
            .ok_or_else(|| Self::reject(input.stage, "objective candidate binding"))?
            .candidates;
        #[cfg(any(unix, test))]
        if let Some(publication) = self.objective_publication.take() {
            use super::checkpointed_preparation::CheckpointedObjectiveValidationV1;
            let output_digest = match publication {
                CheckpointedObjectiveValidationV1::CurrentAdmission(publication) => {
                    let profile = codex_hepta_objective::ValidatedAdmissionProfileV1::new(profile)
                        .map_err(|_| Self::reject(input.stage, "checkpointed objective profile"))?;
                    let receipt = publication
                        .validate_admission(
                            &envelope,
                            &profile,
                            &context,
                            &input.run_id,
                            input.objective_digest,
                        )
                        .map_err(|_| {
                            Self::reject(input.stage, "checkpointed objective publication")
                        })?;
                    if receipt.authority.grants_any() {
                        return Err(Self::reject(
                            input.stage,
                            "checkpointed objective authority",
                        ));
                    }
                    if candidates.iter().any(|candidate| {
                        !publication
                            .allowed_action_ids()
                            .contains(&candidate.candidate_id)
                    }) {
                        return Err(Self::reject(
                            input.stage,
                            "objective legal candidate binding",
                        ));
                    }
                    receipt.output_digest
                }
                #[cfg(unix)]
                CheckpointedObjectiveValidationV1::AuthenticatedReplay {
                    run_id,
                    objective_digest,
                    publication,
                } => {
                    // The host authenticated the exact durable replay and its
                    // current proof/profile before creating the retained context.
                    // This stage consumes that publication, not a new source admission.
                    if run_id != input.run_id || objective_digest != input.objective_digest {
                        return Err(Self::reject(input.stage, "checkpointed replay binding"));
                    }
                    if candidates.iter().any(|candidate| {
                        !publication
                            .allowed_action_ids()
                            .contains(&candidate.candidate_id)
                    }) {
                        return Err(Self::reject(
                            input.stage,
                            "objective legal candidate binding",
                        ));
                    }
                    objective_digest
                }
            };
            Self::within_budget(input, started)?;
            return Self::receipt(
                input,
                "objective.compiler",
                output_digest,
                CanonicalPortDecisionV1::Continue,
            );
        }
        let outcome = admit_and_compile_objective_v1(&envelope, &profile, &context)
            .map_err(|_| Self::reject(input.stage, "objective admission"))?;
        Self::within_budget(input, started)?;
        if outcome.receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "objective authority"));
        }
        let receipt = outcome
            .compile_result
            .map_err(|_| Self::reject(input.stage, "objective conflict"))?;
        if receipt.disposition != CompileDisposition::Compiled
            || receipt.objective.semantic_digest != input.objective_digest
        {
            return Err(Self::reject(input.stage, "objective binding"));
        }
        if candidates.iter().any(|candidate| {
            !receipt
                .objective
                .legal_actions
                .iter()
                .any(|action| action.id == candidate.candidate_id)
        }) {
            return Err(Self::reject(
                input.stage,
                "objective legal candidate binding",
            ));
        }
        Self::receipt(
            input,
            "objective.compiler",
            receipt.objective.semantic_digest,
            CanonicalPortDecisionV1::Continue,
        )
    }

    fn evaluate_utility(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let set = Self::take(
            &mut self.utility_contributions,
            input.stage,
            "utility contributions",
        )?;
        if set.objective_digest != input.objective_digest {
            return Err(Self::reject(input.stage, "utility objective"));
        }
        let expected = self
            .intuition_request
            .as_ref()
            .ok_or_else(|| Self::reject(input.stage, "utility candidate binding"))?
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect();
        let actual = set
            .contributions
            .iter()
            .map(|contribution| contribution.candidate_id.clone())
            .collect();
        validate_utility_universe(&expected, &actual)?;
        let profile = Self::take(&mut self.utility_profile, input.stage, "utility profile")?;
        let scalarization = Self::take(
            &mut self.utility_scalarization,
            input.stage,
            "utility scalarization",
        )?;
        let policy = Self::take(&mut self.utility_policy, input.stage, "utility policy")?;
        let started = Instant::now();
        let receipt = evaluate_candidates_with_policy(set, profile, scalarization, policy)
            .map_err(|_| Self::reject(input.stage, "utility evaluation"))?;
        Self::within_budget(input, started)?;
        if receipt.base.objective_digest != input.objective_digest {
            return Err(Self::reject(input.stage, "utility receipt objective"));
        }
        Self::receipt(
            input,
            "utility.ndu",
            receipt.evaluation_digest_v2,
            CanonicalPortDecisionV1::Continue,
        )
    }

    fn collect_neural_signal(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let config = Self::take(&mut self.neural_config, input.stage, "neural config")?;
        let tick = Self::take(&mut self.neural_tick, input.stage, "neural tick")?;
        let previous = Self::take(&mut self.neural_previous, input.stage, "neural previous")?;
        if tick.objective_digest != input.objective_digest
            || tick.ndu_digest != input.predecessor_digest
        {
            return Err(Self::reject(input.stage, "neural binding"));
        }
        let started = Instant::now();
        let (_, receipt) = sparse_tick(&config, &tick, previous.as_ref())
            .map_err(|_| Self::reject(input.stage, "neural tick"))?;
        Self::within_budget(input, started)?;
        if receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "neural authority"));
        }
        self.neural_output = Some(receipt.checkpoint_after);
        Self::receipt(
            input,
            "neuron.runtime",
            receipt.checkpoint_after,
            CanonicalPortDecisionV1::Continue,
        )
    }

    fn build_prompt_portfolio(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let request = Self::take(&mut self.prompt_request, input.stage, "prompt request")?;
        if request.objective_digest != input.objective_digest {
            return Err(Self::reject(input.stage, "prompt objective"));
        }
        let started = Instant::now();
        if let Some(prompt) = &self.prompt_delivery {
            if self.neural_output != Some(input.predecessor_digest) {
                return Err(Self::reject(
                    input.stage,
                    "physical prompt neural predecessor",
                ));
            }
            let binding = prompt
                .require_stage(input.objective_digest, input.snapshot_digest)
                .map_err(|_| Self::reject(input.stage, "owner-backed prompt delivery"))?;
            Self::within_budget(input, started)?;
            self.prompt_output = Some(binding.prompt_stage_digest);
            return Self::receipt(
                input,
                "prompt.optimizer",
                binding.prompt_stage_digest,
                CanonicalPortDecisionV1::Continue,
            );
        }
        let receipt =
            optimize(request).map_err(|_| Self::reject(input.stage, "prompt optimization"))?;
        Self::within_budget(input, started)?;
        if receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "prompt authority"));
        }
        Self::receipt(
            input,
            "prompt.optimizer",
            receipt.receipt_digest,
            CanonicalPortDecisionV1::Continue,
        )
    }

    fn decide_intuition(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let request = Self::take(
            &mut self.intuition_request,
            input.stage,
            "intuition request",
        )?;
        if request.objective_digest != input.objective_digest {
            return Err(Self::reject(input.stage, "intuition objective"));
        }
        let started = Instant::now();
        if self.prompt_delivery.is_some() {
            let neural = self
                .neural_output
                .ok_or_else(|| Self::reject(input.stage, "actual neural output missing"))?;
            let prompt = self
                .prompt_output
                .ok_or_else(|| Self::reject(input.stage, "actual prompt output missing"))?;
            if input.predecessor_digest != prompt
                || request.state_digest != crate::prompt_conditioned_state_digest_v1(neural, prompt)
            {
                return Err(Self::reject(
                    input.stage,
                    "signed prompt-conditioned policy state",
                ));
            }
        }
        let receipt = decide_calibrated_v2(request)
            .map_err(|_| Self::reject(input.stage, "intuition decision"))?;
        Self::within_budget(input, started)?;
        if receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "intuition authority"));
        }
        let decision = match &receipt.disposition {
            CalibratedDispositionV1::Selected(candidate_id) => {
                let probability = receipt
                    .propensities
                    .iter()
                    .find(|row| &row.candidate_id == candidate_id)
                    .map(|row| row.probability)
                    .filter(|value| value.raw() > 0)
                    .ok_or_else(|| Self::reject(input.stage, "selected propensity"))?;
                self.selected_candidate = Some(candidate_id.clone());
                CanonicalPortDecisionV1::Selected {
                    candidate_id: candidate_id.clone(),
                    propensity: probability,
                }
            }
            CalibratedDispositionV1::Abstained(_) => CanonicalPortDecisionV1::Abstained,
            CalibratedDispositionV1::SlowPath(_) => CanonicalPortDecisionV1::SlowPath,
        };
        Self::receipt(input, "intuition.policy", receipt.receipt_digest, decision)
    }

    fn compile_context(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let request = Self::take(&mut self.context_request, input.stage, "context request")?;
        if request.objective_digest != input.objective_digest
            || request.run_snapshot_digest != input.snapshot_digest
        {
            return Err(Self::reject(input.stage, "context binding"));
        }
        let started = Instant::now();
        if let Some(prompt) = &self.prompt_delivery {
            let binding = prompt
                .require_stage(input.objective_digest, input.snapshot_digest)
                .map_err(|_| Self::reject(input.stage, "owner-backed context delivery"))?;
            if self.prompt_output != Some(binding.prompt_stage_digest) {
                return Err(Self::reject(
                    input.stage,
                    "physical prompt/context substitution",
                ));
            }
            Self::within_budget(input, started)?;
            return Self::receipt(
                input,
                "context.compiler",
                binding.context_attachment_digest,
                CanonicalPortDecisionV1::Continue,
            );
        }
        let receipt = compile(request).map_err(|_| Self::reject(input.stage, "context compile"))?;
        Self::within_budget(input, started)?;
        if receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "context authority"));
        }
        Self::receipt(
            input,
            "context.compiler",
            receipt.context_digest,
            CanonicalPortDecisionV1::Continue,
        )
    }

    fn evaluate_candidate(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let request = Self::take(
            &mut self.evaluation_request,
            input.stage,
            "evaluation request",
        )?;
        if request.objective_digest != input.objective_digest
            || self.selected_candidate.as_ref() != Some(&request.candidate_id)
        {
            return Err(Self::reject(input.stage, "evaluation binding"));
        }
        let session = Self::take(
            &mut self.evaluation_session,
            input.stage,
            "signed evaluation",
        )?;
        let started = Instant::now();
        let now = wall_clock_ms().map_err(|_| Self::reject(input.stage, "evaluation clock"))?;
        let receipt = session.evaluate(input, &request.candidate_id, now)?;
        Self::within_budget(input, started)?;
        Self::receipt(
            input,
            "learning.eval",
            receipt,
            CanonicalPortDecisionV1::Continue,
        )
    }
}

pub(super) fn validate_utility_universe(
    expected: &BTreeSet<StableId>,
    actual: &BTreeSet<StableId>,
) -> Result<(), CanonicalPortFailureV1> {
    if !expected.is_subset(actual)
        || actual
            .iter()
            .any(|candidate| !expected.contains(candidate) && candidate.as_str() != "abstain")
    {
        return Err(AgentdOwnerPortsV1::reject(
            CanonicalStageV1::UtilityEvaluated,
            "utility candidate universe",
        ));
    }
    Ok(())
}
