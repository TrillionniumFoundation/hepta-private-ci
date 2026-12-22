//! Explicit owner-backed Neuron inputs alongside the unchanged V1 route.

use super::*;

/// Six unchanged owner inputs plus a read capability from a real local model
/// owner. There are no placeholder SparseConfig, drive or prediction fields.
/// The host must still obtain legal actions, utility, Context and evaluation
/// material from their original authoritative owners.
pub struct AgentdIntelligenceMemoryInputsV1 {
    pub objective_envelope: ObjectiveSourceEnvelopeV1,
    pub objective_profile: ObjectiveAdmissionProfileV1,
    pub objective_context: ObjectiveAdmissionContextV1,
    pub utility_contributions: ContributionSet,
    pub utility_profile: UtilityProfile,
    pub utility_scalarization: Option<ScalarizationProfile>,
    pub utility_policy: EvaluationPolicyV1,
    pub neural_source: AgentdCurrentMemoryNeuronV1,
    pub prompt_request: OptimizationRequest,
    pub intuition_request: CalibratedDecisionRequestV1,
    pub context_request: CompilationRequest,
    pub evaluation_request: EvaluationRequest,
    pub signed_evaluation: Option<AgentdSignedEvaluationV1>,
}

/// Host-selected source route. Existing providers retain their V1 numerical
/// path; the new route can only read a completed original MemoryCell owner tick.
pub(crate) enum AgentdIntelligenceOwnerInputsV2 {
    Legacy(Box<AgentdIntelligenceOwnerInputsV1>),
    CurrentMemory(Box<AgentdIntelligenceMemoryInputsV1>),
}

impl AgentdIntelligenceOwnerInputsV2 {
    pub(crate) fn intuition_request(&self) -> &CalibratedDecisionRequestV1 {
        match self {
            Self::Legacy(inputs) => &inputs.intuition_request,
            Self::CurrentMemory(inputs) => &inputs.intuition_request,
        }
    }
}

pub(super) struct CurrentMemoryStage {
    source: AgentdCurrentMemoryNeuronV1,
    body_generation: u64,
    deadline_ms: u64,
}

impl AgentdOwnerPortsV1 {
    pub(super) fn new_memory(
        value: AgentdIntelligenceMemoryInputsV1,
        evaluation_session: Option<AgentdEvaluationSessionV1>,
        body_generation: u64,
        deadline_ms: u64,
    ) -> Self {
        Self {
            objective_envelope: Some(value.objective_envelope),
            objective_profile: Some(value.objective_profile),
            objective_context: Some(value.objective_context),
            utility_contributions: Some(value.utility_contributions),
            utility_profile: Some(value.utility_profile),
            utility_scalarization: Some(value.utility_scalarization),
            utility_policy: Some(value.utility_policy),
            neural_config: None,
            neural_tick: None,
            neural_previous: None,
            current_memory: Some(CurrentMemoryStage {
                source: value.neural_source,
                body_generation,
                deadline_ms,
            }),
            memory_observation: None,
            prompt_request: Some(value.prompt_request),
            intuition_request: Some(value.intuition_request),
            context_request: Some(value.context_request),
            evaluation_request: Some(value.evaluation_request),
            evaluation_session,
            selected_candidate: None,
        }
    }

    pub(super) fn collect_current_memory(
        &mut self,
        input: &CanonicalPortInputV1,
        source: CurrentMemoryStage,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let observed = source
            .source
            .observe(input, source.body_generation, source.deadline_ms)
            .map_err(|_| Self::reject(input.stage, "current neural owner"))?;
        Self::within_budget(input, started)?;
        let output = observed.output();
        let decision = if output.tick.abstain || output.signal.abstain {
            CanonicalPortDecisionV1::Abstained
        } else {
            CanonicalPortDecisionV1::Continue
        };
        let receipt = Self::receipt(
            input,
            "neuron.runtime",
            output.tick.checkpoint_after,
            decision,
        )?;
        self.memory_observation = Some(observed);
        Ok(receipt)
    }
}
