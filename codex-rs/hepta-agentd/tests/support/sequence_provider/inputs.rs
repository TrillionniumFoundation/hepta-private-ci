//! Existing owner-algorithm fixtures for the other canonical stages. Source,
//! Prompt and numerical inputs are read from their actual retained owners. The
//! independent qualification metrics remain explicit fixture data, not benefit.

use super::*;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_prompt_optimizer::PromptCandidate;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_types::FixedQ32;
use std::time::Instant;

#[derive(Clone, Copy)]
pub(super) enum Mutation {
    None,
    Drive,
    State,
    Objective,
}

pub(super) struct ObservedInputs {
    pub control: Arc<Mutex<DurableInferenceControl>>,
    pub request: NeuronFeatureRequestV1,
    pub scope: Digest32,
    pub prompt: PromptEnumerationRequestV1,
    pub qualification_time: u64,
    pub started: Instant,
    pub mutation: Mutation,
}

pub(super) fn rescope_utility(
    inputs: &mut crate::AgentdIntelligenceOwnerInputsV1,
    objective: Digest32,
) -> Digest32 {
    inputs.utility_contributions.objective_digest = objective;
    for row in &mut inputs.utility_contributions.contributions {
        row.objective_digest = objective;
    }
    evaluate_candidates_with_policy(
        inputs.utility_contributions.clone(),
        inputs.utility_profile.clone(),
        inputs.utility_scalarization.clone(),
        inputs.utility_policy.clone(),
    )
    .expect("actual NDU fixture evaluation")
    .evaluation_digest_v2
}

impl AgentdIntelligenceInvocationProviderV1 for ObservedInputs {
    fn build(
        &self,
        _: &AgentdIdentity,
        _: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "published objective required by fixture".into(),
        ))
    }

    fn build_published(
        &self,
        _: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let receipt = self
            .control
            .lock()
            .unwrap()
            .neuron_feature_record(&self.request)
            .unwrap()
            .and_then(|record| record.receipt.clone())
            .expect("actual original owner numerical fact");
        assert_eq!(receipt.drive_q24, vec![10_485_760, 0, 0, 0, 0]);
        assert!(receipt.observed_memory_bytes > 0);
        let (mut value, _) = super::owners::signed_fixture();
        let inputs = &mut value.inputs;
        inputs.objective_envelope = objective.objective_envelope().clone();
        inputs.objective_profile = objective.objective_profile().clone();
        inputs.objective_context = objective.objective_context().clone();
        let objective_digest = record.snapshot.objective_digest;
        let ndu = rescope_utility(inputs, objective_digest);
        inputs.neural_config.model_digest = receipt.head_digest;
        inputs.neural_config.normalization_digest = digest("normalizer:fixture");
        inputs.neural_config.generation = Generation::new(record.snapshot.generation).unwrap();
        inputs.neural_config.width = receipt.drive_q24.len();
        inputs.neural_tick.scope_digest = self.scope;
        inputs.neural_tick.objective_digest = objective_digest;
        inputs.neural_tick.ndu_digest = ndu;
        inputs.neural_tick.body_digest =
            objective.signed_body().runtime_body_digest.parse().unwrap();
        inputs.neural_tick.input_digest = receipt.receipt_digest;
        inputs.neural_tick.monotonic_micros = u64::try_from(self.started.elapsed().as_micros())
            .unwrap()
            .max(1);
        inputs.neural_tick.drive_q24 = receipt.drive_q24;
        inputs.neural_tick.prediction_q24 = receipt.prediction_q24;
        let (_, neural) = sparse_tick(
            &inputs.neural_config,
            &inputs.neural_tick,
            inputs.neural_previous.as_ref(),
        )
        .unwrap();
        inputs.intuition_request.objective_digest = objective_digest;
        inputs.intuition_request.state_digest = neural.checkpoint_after;
        let current = objective.current_prompt_registry().unwrap();
        let mut prompt = self.prompt.clone();
        prompt.objective_digest = objective_digest;
        let enumerated = objective
            .enumerate_prompt_candidates(&current, prompt)
            .unwrap();
        inputs.prompt_request.objective_digest = objective_digest;
        inputs.prompt_request.registry_snapshot_digest = current.snapshot_digest;
        inputs.prompt_request.budget = 128;
        inputs.prompt_request.candidates = enumerated
            .candidates
            .into_iter()
            .map(|candidate| PromptCandidate {
                candidate_id: candidate.realization.realization_id.clone(),
                factor_id: candidate.factor_id,
                realization_id: candidate.realization.realization_id,
                admitted: true,
                legal: true,
                expected_gain: FixedQ32::ONE,
                cost: u64::from(candidate.realization.token_cost),
                registry_digest: current.snapshot_digest,
                support_digest: candidate.binding_digest,
            })
            .collect();
        let previous = &value.request.snapshot;
        value.request.snapshot =
            CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
                objective_digest,
                authority_epoch: record.snapshot.authority_epoch,
                body_generation: Generation::new(record.snapshot.generation).unwrap(),
                configuration_digest: previous.configuration_digest(),
                revocation_frontier_digest: previous.revocation_frontier_digest(),
                owner_bindings: value.owners.clone(),
            })
            .unwrap();
        value.request.run_id = record.snapshot.run_id.clone();
        value.request.legal_candidates.state_digest = objective_digest;
        inputs.context_request.objective_digest = objective_digest;
        inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
        inputs.context_request.items[0].content_digest =
            Digest32::of_bytes(&record.objective_semantic_bytes);
        inputs.context_request.items[0].source_digest = record.admission.supplied_source_digest;
        inputs.evaluation_request.objective_digest = objective_digest;
        let binding = crate::AgentdEvaluationBindingV1 {
            run_id: value.request.run_id.clone(),
            objective_digest,
            snapshot_digest: value.request.snapshot.digest(),
            context_receipt_digest: codex_hepta_context_compiler::compile(
                inputs.context_request.clone(),
            )
            .unwrap()
            .context_digest,
            candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
                value.request.legal_candidates.clone(),
            )
            .unwrap()
            .candidate_set_digest,
            selected_candidate_id: inputs.evaluation_request.candidate_id.clone(),
        };
        let (_, signed) = super::evaluation::evidence_fixture(&binding, self.qualification_time);
        inputs.signed_evaluation = Some(signed);
        match self.mutation {
            Mutation::None => {}
            Mutation::Drive => inputs.neural_tick.drive_q24[0] += 1,
            Mutation::State => {
                inputs.intuition_request.state_digest = digest("substituted neural state")
            }
            Mutation::Objective => {
                inputs.objective_envelope.intent_digest = digest("substituted objective")
            }
        }
        Ok(AgentdIntelligenceInvocationV1 {
            request: value.request,
            inputs: value.inputs,
            intuition_product: None,
        })
    }
}
