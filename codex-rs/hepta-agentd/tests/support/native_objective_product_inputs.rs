//! Original seven-owner inputs derived from the durable ObjectiveStart and
//! an actual Memory/KG owner observation. Pure previews supply the next owner's
//! required digest; the public runtime independently executes all seven stages.
use codex_hepta_agentd::AgentdIntelligenceOwnerInputsV1;
use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_context_compiler::ContextItem;
use codex_hepta_context_compiler::ContextRole;
use codex_hepta_context_compiler::compile;
use codex_hepta_intelligence::CanonicalBudgetV1;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
use codex_hepta_intelligence::LegalActionCandidateV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisAggregationRule;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_prompt_optimizer::PromptCandidate;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::TestResult;
use super::objective_memory::MemoryEvidence;
use super::objective_source::ObjectiveSource;

const Q24: i64 = 1 << 24;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("fixture id: {error:?}"))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("actual generation: {error:?}"))
}
fn probability(value: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(value).unwrap_or_else(|error| panic!("fixture probability: {error:?}"))
}

#[derive(Clone)]
pub(super) struct ExpectedOwnerOutputs {
    pub utility_digest: Digest32,
    pub neural_checkpoint: Digest32,
    pub context_digest: Digest32,
    pub snapshot_digest: Digest32,
}

pub(super) struct OwnerInputs {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceOwnerInputsV1,
    pub expected: ExpectedOwnerOutputs,
}

pub(super) fn build(
    source: &ObjectiveSource,
    memory: &MemoryEvidence,
    record: &RunStartRecordV1,
    owners: &[OwnerBindingV1],
    now_ms: u64,
) -> TestResult<OwnerInputs> {
    let objective_digest = record.snapshot.objective_digest;
    if objective_digest != source.objective_digest
        || record.admission.profile_digest != source.profile.digest()?
        || record.admission.intent_digest != source.envelope.intent_digest
        || record.runtime_body_digest.is_zero()
        || memory.support_digest.is_zero()
        || memory.approved_snapshot.is_zero()
    {
        return Err("actual durable ObjectiveStart or Memory/KG input changed".into());
    }
    let objective_context = source.admission_context(now_ms)?;
    let utility_profile = UtilityProfile {
        profile_id: id("utility.agentd.v1"),
        axis_registry_digest: digest("utility.agentd.v1-axis-registry"),
        normalization_manifest_digest: digest("utility.agentd.v1-normalization"),
        dimensions: vec![(id("quality.ratio"), AxisDirection::Maximize)],
        risk_ceilings: Vec::new(),
        resource_ceilings: Vec::new(),
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("planner")],
        },
    };
    let mut utility_contributions = ContributionSet {
        objective_digest,
        generation: generation(record.snapshot.generation),
        contributions: vec![UtilityContribution {
            candidate_id: id("action.read"),
            organ_id: id("planner"),
            objective_digest,
            generation: generation(record.snapshot.generation),
            feasibility: FeasibilityPosture::Feasible,
            utility: vec![AxisValue {
                axis: id("quality.ratio"),
                value: FixedQ32::ONE,
            }],
            risk: Vec::new(),
            resource: Vec::new(),
            uncertainty: vec![AxisValue {
                axis: id("quality.ratio"),
                value: FixedQ32::ZERO,
            }],
            support_digest: memory.support_digest,
        }],
    };
    // NDU requires an explicit feasible abstain candidate alongside the read.
    // This utility alternative creates no physical action or observation.
    utility_contributions
        .contributions
        .push(UtilityContribution {
            candidate_id: id("abstain"),
            organ_id: id("planner"),
            objective_digest,
            generation: generation(record.snapshot.generation),
            feasibility: FeasibilityPosture::Feasible,
            utility: vec![AxisValue {
                axis: id("quality.ratio"),
                value: FixedQ32::ZERO,
            }],
            risk: Vec::new(),
            resource: Vec::new(),
            uncertainty: vec![AxisValue {
                axis: id("quality.ratio"),
                value: FixedQ32::ZERO,
            }],
            support_digest: memory.support_digest,
        });
    let utility_policy = EvaluationPolicyV1 {
        policy_id: id("utility-policy.agentd.v1"),
        utility_rules: vec![AxisAggregationRule {
            axis: id("quality.ratio"),
            operator: AggregationOperator::Sum,
        }],
        risk_rules: Vec::new(),
        resource_rules: Vec::new(),
        uncertainty_rules: vec![AxisAggregationRule {
            axis: id("quality.ratio"),
            operator: AggregationOperator::Maximum,
        }],
        pareto_absolute_tolerances: vec![AxisValue {
            axis: id("quality.ratio"),
            value: FixedQ32::ZERO,
        }],
    };
    let utility_scalarization = Some(ScalarizationProfile {
        profile_id: id("scalarization.agentd.v1"),
        weights: vec![AxisValue {
            axis: id("quality.ratio"),
            value: FixedQ32::ONE,
        }],
    });
    let ndu = evaluate_candidates_with_policy(
        utility_contributions.clone(),
        utility_profile.clone(),
        utility_scalarization.clone(),
        utility_policy.clone(),
    )
    .unwrap_or_else(|error| panic!("NDU: {error:?}"));

    let model_digest = record.snapshot.model_tuple_digest;
    let neural_config = SparseConfig {
        model_digest,
        normalization_digest: digest("normalization"),
        generation: generation(record.snapshot.generation),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: 0,
        inhibition: Vec::new(),
        activity_decay_q24: Q24 / 2,
        target_activity_q24: Q24 / 5,
        threshold_rate_q24: Q24 / 10,
        threshold_min_q24: -Q24,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let neural_tick = SparseTick {
        scope_digest: source.profile.principal_scope_digest,
        objective_digest,
        ndu_digest: ndu.evaluation_digest_v2,
        body_digest: record.runtime_body_digest,
        input_digest: memory.approved_snapshot,
        sequence: 1,
        monotonic_micros: 1,
        drive_q24: vec![Q24, Q24 / 2, 0, 0, 0],
        prediction_q24: vec![0; 5],
    };
    let (_, neural_receipt) = sparse_tick(&neural_config, &neural_tick, None)
        .unwrap_or_else(|error| panic!("neural tick: {error:?}"));

    let prompt_registry = record.snapshot.prompt_registry_digest;
    let prompt_request = OptimizationRequest {
        decision_id: id("prompt-decision"),
        objective_digest,
        registry_snapshot_digest: prompt_registry,
        budget: 64,
        maximum_selected: 1,
        candidates: vec![PromptCandidate {
            candidate_id: id("prompt.one"),
            factor_id: id("factor.one"),
            realization_id: id("realization.one"),
            admitted: true,
            legal: true,
            expected_gain: FixedQ32::ONE,
            cost: 1,
            registry_digest: prompt_registry,
            support_digest: memory.support_digest,
        }],
    };

    let intuition_candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("action.read"),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::ONE,
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ZERO,
        support_digest: memory.support_digest,
    }];
    let intuition_candidate_digest = canonical_candidate_set_digest_v1(&intuition_candidates)
        .unwrap_or_else(|error| panic!("candidate digest: {error:?}"));
    let intuition_order_digest = canonical_candidate_order_digest_v1(&intuition_candidates)
        .unwrap_or_else(|error| panic!("order digest: {error:?}"));
    let policy_digest = digest("intuition-policy");
    let objective_class_digest = digest("objective-class");
    let intuition_request = CalibratedDecisionRequestV1 {
        decision_id: record.snapshot.run_id.clone(),
        objective_digest,
        objective_class_digest,
        state_digest: neural_receipt.checkpoint_after,
        policy_digest,
        policy_generation: 7,
        sequence: 1,
        minimum_confidence: probability(ProbabilityQ32::ONE.raw() / 2),
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("candidate-completeness-receipt"),
            generator_digest: digest("candidate-generator"),
            grammar_digest: digest("candidate-grammar"),
            hard_filter_digest: digest("hard-filter"),
            truncation_digest: digest("truncation"),
            candidate_set_digest: intuition_candidate_digest,
            canonical_order_digest: intuition_order_digest,
            candidate_count: 1,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("calibration-artifact"),
            policy_digest,
            objective_class_digest,
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            measured_ece_ppm: 1_000,
            subgroup_audit_digest: digest("subgroup-audit"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("ood-artifact"),
            policy_digest,
            detector_digest: digest("ood-detector"),
            support_digest: digest("ood-support"),
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            maximum_in_domain_score: probability(ProbabilityQ32::ONE.raw() / 4),
            measured_false_acceptance_ppm: 100,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates: intuition_candidates,
    };

    let snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest,
        authority_epoch: record.snapshot.authority_epoch,
        body_generation: generation(record.snapshot.generation),
        configuration_digest: digest("agentd-intelligence-config"),
        revocation_frontier_digest: digest("revocation-frontier"),
        owner_bindings: owners.to_vec(),
    })
    .unwrap_or_else(|error| panic!("canonical snapshot: {error:?}"));

    let context_request = CompilationRequest {
        compilation_id: id("context.agentd"),
        run_snapshot_digest: snapshot.digest(),
        objective_digest,
        token_budget: 16,
        items: vec![ContextItem {
            item_id: id(&memory.context_item.memory_id),
            role: ContextRole::UntrustedEvidence,
            content_digest: Digest32::of_bytes(memory.context_item.content.as_bytes()),
            source_digest: memory.support_digest,
            token_count: 12,
            contains_secret: false,
        }],
    };

    let evaluation_request = EvaluationRequest {
        evaluation_id: id("evaluation.agentd"),
        evaluator_id: id("learning.eval"),
        candidate_id: id("action.read"),
        candidate_producer_id: id("intuition.policy"),
        baseline_id: id("baseline.noop"),
        objective_digest,
        comparisons: vec![codex_hepta_intelligence_eval::MetricComparison {
            metric_id: id("quality"),
            direction: codex_hepta_intelligence_eval::Direction::Maximize,
            candidate: FixedQ32::ONE,
            baseline: FixedQ32::ZERO,
            minimum_delta: FixedQ32::ZERO,
            hard: true,
            support_digest: memory.support_digest,
        }],
    };

    let context_digest = compile(context_request.clone())?.context_digest;
    let expected = ExpectedOwnerOutputs {
        utility_digest: ndu.evaluation_digest_v2,
        neural_checkpoint: neural_receipt.checkpoint_after,
        context_digest,
        snapshot_digest: snapshot.digest(),
    };
    Ok(OwnerInputs {
        request: CanonicalIntelligenceRunRequestV1 {
            run_id: record.snapshot.run_id.clone(),
            snapshot,
            legal_candidates: LegalActionCandidateSetRequestV1 {
                candidate_set_id: id("candidate-set.agentd"),
                state_digest: objective_digest,
                generator_id: id("intelligence.control"),
                grammar_digest: digest("legal-grammar"),
                candidates: vec![LegalActionCandidateV1 {
                    candidate_id: id("action.read"),
                    support_digest: memory.support_digest,
                }],
                support_floor_ppm: 1,
            },
            budget: CanonicalBudgetV1 {
                total_micros: 70_000_000,
                objective_micros: 10_000_000,
                utility_micros: 10_000_000,
                neural_micros: 10_000_000,
                prompt_micros: 10_000_000,
                intuition_micros: 10_000_000,
                context_micros: 10_000_000,
                evaluation_micros: 10_000_000,
            },
        },
        inputs: AgentdIntelligenceOwnerInputsV1 {
            objective_envelope: source.envelope.clone(),
            objective_profile: source.profile.clone(),
            objective_context,
            utility_contributions,
            utility_profile,
            utility_scalarization,
            utility_policy,
            neural_config,
            neural_tick,
            neural_previous: None,
            prompt_request,
            intuition_request,
            context_request,
            evaluation_request,
            signed_evaluation: None,
        },
        expected,
    })
}
