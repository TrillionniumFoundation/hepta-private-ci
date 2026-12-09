//! Typed predecessor handoff within the existing canonical owner worker.

use super::*;
use crate::intelligence_staged::AgentdNeuralStageComputationV1;
use staged_evaluation::AgentdStagedEvaluationContextV1;

impl AgentdOwnerPortsV1 {
    pub(super) fn new_staged(
        value: crate::AgentdStagedOwnerInputsV1,
        evaluation: AgentdStagedEvaluationContextV1,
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
            prompt_request: Some(value.prompt_request),
            intuition_request: Some(value.intuition_request),
            context_request: Some(value.context_request),
            evaluation_request: None,
            evaluation_session: None,
            selected_candidate: None,
            stage_builder: Some(value.builder),
            staged_evaluation: Some(evaluation),
            utility_receipt: None,
            neural_computation: None,
            neural_owner_preparation: None,
            intuition_receipt: None,
            context_receipt: None,
        }
    }

    pub(super) fn collect_staged_neural_signal(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let utility = Self::take(&mut self.utility_receipt, input.stage, "actual NDU output")?;
        if utility.base.objective_digest != input.objective_digest
            || utility.evaluation_digest_v2 != input.predecessor_digest
        {
            return Err(Self::reject(input.stage, "actual NDU binding"));
        }
        let builder = self
            .stage_builder
            .as_mut()
            .ok_or_else(|| Self::reject(input.stage, "stage builder"))?;
        let plan = builder.build_neural_plan(input, &utility)?;
        Self::within_budget(input, started)?;
        let numerical = match plan {
            crate::AgentdNeuralStagePlanV1::Numerical(numerical) => numerical,
            crate::AgentdNeuralStagePlanV1::Owned(request) => {
                let evaluation = self
                    .staged_evaluation
                    .as_ref()
                    .ok_or_else(|| Self::reject(input.stage, "host neuron context"))?;
                let mut oracle = FileBackedFreshnessOracleV1::new(
                    evaluation.authority_file.clone(),
                    evaluation.authority_verifier.clone(),
                );
                let snapshot = &evaluation.request.snapshot;
                let prepared = request
                    .prepare(input, snapshot, &mut || {
                        validate_current_snapshot(snapshot, &mut oracle)
                            .map_err(crate::AgentdNeuronBridgeErrorV1::Authority)
                    })
                    .map_err(|error| CanonicalPortFailureV1 {
                        class: match error {
                            crate::AgentdNeuronBridgeErrorV1::Unavailable
                            | crate::AgentdNeuronBridgeErrorV1::Runtime(
                                codex_hepta_neuron::NeuronRuntimeError::Model(
                                    codex_hepta_neuron::NeuronModelError::Unavailable,
                                ),
                            ) => CanonicalPortFailureClassV1::Unavailable,
                            crate::AgentdNeuronBridgeErrorV1::Runtime(
                                codex_hepta_neuron::NeuronRuntimeError::Model(
                                    codex_hepta_neuron::NeuronModelError::Indeterminate,
                                ),
                            ) => CanonicalPortFailureClassV1::Indeterminate,
                            _ => CanonicalPortFailureClassV1::Rejected,
                        },
                        evidence_digest: Digest32::of_bytes(error.to_string().as_bytes()),
                    })?;
                Self::within_budget(input, started)?;
                let preview = prepared.preview();
                let decision = if preview.tick.abstain || preview.signal.abstain {
                    CanonicalPortDecisionV1::Abstained
                } else {
                    CanonicalPortDecisionV1::Continue
                };
                let receipt = Self::receipt(
                    input,
                    "neuron.runtime",
                    preview.tick.checkpoint_after,
                    decision,
                )?;
                self.neural_owner_preparation = Some(prepared);
                return Ok(receipt);
            }
        };
        let crate::AgentdNeuralStageInputsV1 {
            config,
            tick,
            previous,
        } = numerical;
        if tick.objective_digest != input.objective_digest
            || tick.ndu_digest != utility.evaluation_digest_v2
        {
            return Err(Self::reject(input.stage, "neural binding"));
        }
        let (checkpoint, receipt) = sparse_tick(&config, &tick, previous.as_ref())
            .map_err(|_| Self::reject(input.stage, "neural tick"))?;
        Self::within_budget(input, started)?;
        if receipt.authority.grants_any() {
            return Err(Self::reject(input.stage, "neural authority"));
        }
        let output = Self::receipt(
            input,
            "neuron.runtime",
            receipt.checkpoint_after,
            CanonicalPortDecisionV1::Continue,
        )?;
        self.neural_computation = Some(AgentdNeuralStageComputationV1 {
            input: input.clone(),
            config,
            tick,
            receipt,
            checkpoint,
        });
        Ok(output)
    }

    pub(super) fn evaluate_staged_candidate(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        let started = Instant::now();
        let selection = Self::take(&mut self.intuition_receipt, input.stage, "actual selection")?;
        let context = Self::take(&mut self.context_receipt, input.stage, "actual context")?;
        let CalibratedDispositionV1::Selected(candidate) = &selection.disposition else {
            return Err(Self::reject(input.stage, "selected candidate required"));
        };
        if self.selected_candidate.as_ref() != Some(candidate)
            || context.context_digest != input.predecessor_digest
            || selection.authority.grants_any()
            || context.authority.grants_any()
        {
            return Err(Self::reject(
                input.stage,
                "actual evaluation predecessor binding",
            ));
        }
        let builder = self
            .stage_builder
            .as_mut()
            .ok_or_else(|| Self::reject(input.stage, "stage builder"))?;
        let prediction = self
            .staged_evaluation
            .as_ref()
            .and_then(|evaluation| evaluation.prediction.as_deref());
        let evidence = builder.build_evaluation(input, &selection, &context, prediction)?;
        Self::within_budget(input, started)?;
        let evaluation = Self::take(
            &mut self.staged_evaluation,
            input.stage,
            "host evaluation context",
        )?;
        let now = wall_clock_ms().map_err(|_| Self::reject(input.stage, "evaluation clock"))?;
        let receipt = evaluation
            .evaluate(evidence, input, candidate, now)
            .map_err(|_| Self::reject(input.stage, "signed evaluation binding or evidence"))?;
        Self::within_budget(input, started)?;
        Self::receipt(
            input,
            "learning.eval",
            receipt,
            CanonicalPortDecisionV1::Continue,
        )
    }
}
