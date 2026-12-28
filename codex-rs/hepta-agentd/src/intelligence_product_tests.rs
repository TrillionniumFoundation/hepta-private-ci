fn product_test_coordinator() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.product".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: digest("runtime-config").to_string(),
        ports_digest: digest("runtime-ports").to_string(),
        max_active_runs: 8,
    })
    .expect("test runtime coordinator")
}

use crate::AgentRunCoordinator;
#[cfg(feature = "qualification-legacy-learning-write")]
use crate::RunPhase;
use crate::RuntimeComposition;
#[cfg(feature = "qualification-legacy-learning-write")]
use std::fs::OpenOptions;

use super::*;
use crate::intelligence_authority_test_support::authority_test_directory;
use crate::intelligence_authority_test_support::fixture_runner;
use codex_hepta_context_compiler::ContextItem;
use codex_hepta_context_compiler::ContextRole;
use codex_hepta_intelligence::CanonicalBudgetV1;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
use codex_hepta_intelligence::LegalActionCandidateV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::AppendDisposition;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::DurableLedger;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerAnchor;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerEvent;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::LedgerRecovery;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::OutcomeFinality;
use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisAggregationRule;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_objective::ConstraintClass;
use codex_hepta_objective::ObjectiveAbstentionRuleProfileV1;
use codex_hepta_objective::ObjectiveActionProfileV1;
use codex_hepta_objective::ObjectiveConstraintComparatorV1;
use codex_hepta_objective::ObjectiveConstraintProfileV1;
use codex_hepta_objective::ObjectiveEvidenceProfileV1;
use codex_hepta_objective::ObjectiveEvidenceRequirementV1;
use codex_hepta_objective::ObjectivePredicateComparatorV1;
use codex_hepta_objective::ObjectivePredicateProfileV1;
use codex_hepta_objective::ObjectiveProvenanceV1;
use codex_hepta_objective::ObjectiveResourceAxisProfileV1;
use codex_hepta_objective::ObjectiveResourceProfileV1;
use codex_hepta_objective::ObjectiveResourcesV1;
use codex_hepta_objective::ObjectiveRiskClassV1;
use codex_hepta_objective::ObjectiveRiskProfileV1;
use codex_hepta_objective::ObjectiveRiskV1;
use codex_hepta_objective::ObjectiveRollbackClassV1;
use codex_hepta_objective::ObjectiveSoftDimensionProfileV1;
use codex_hepta_objective::ObjectiveSoftDimensionV1;
use codex_hepta_objective::ObjectiveSoftDirectionV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceConstraintV1;
use codex_hepta_objective::ObjectiveSourcePredicateV1;
use codex_hepta_objective::ObjectiveSourceTrustV1;
use codex_hepta_objective::ObjectiveStructuredIntentV1;
use codex_hepta_objective::admit_and_compile_objective_v1;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_prompt_optimizer::PromptCandidate;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::str::FromStr;

const Q24: i64 = 1 << 24;
const OBSERVED_MICROS: u64 = 1_788_861_600_000_000;
const NOW_MICROS: u64 = OBSERVED_MICROS + 1_000_000;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

fn revision(value: u64) -> Revision {
    Revision::new(value).expect("revision")
}

fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).expect("probability")
}

fn resource_axis(name: &str, class: ConstraintClass) -> ObjectiveResourceAxisProfileV1 {
    ObjectiveResourceAxisProfileV1 {
        constraint_id: id(&format!("resource.{name}.ceiling")),
        axis: id(&format!("resource.{name}")),
        class,
        q32_per_source_unit: FixedQ32::from_raw(/*raw*/ 1),
        evidence_source: id("objective.resource.profile"),
    }
}

pub(crate) fn objective_profile() -> ObjectiveAdmissionProfileV1 {
    ObjectiveAdmissionProfileV1 {
        profile_id: id("objective.profile.agentd.v1"),
        profile_revision: revision(/*value*/ 1),
        expected_input_schema_digest: digest("schema-v1"),
        expected_normalization_profile_digest: digest("normalization-v1"),
        principal_scope_digest: digest("principal-scope"),
        principal_scope: id("principal.alpha"),
        allowed_locales: vec!["en-US".to_string()],
        maximum_source_age_micros: 60_000_000,
        maximum_future_skew_micros: 1_000_000,
        deadline_required: true,
        allowed_trusted_source_identities: vec![id("adapter.console")],
        constraints: vec![ObjectiveConstraintProfileV1 {
            source_constraint_id: "latency.ceiling".to_string(),
            expected_unit: "micros".to_string(),
            class: ConstraintClass::Task,
            axis: id("latency.micros"),
        }],
        predicates: vec![
            ObjectivePredicateProfileV1 {
                source_predicate_id: "task.success".to_string(),
                expected_unit: "ratio".to_string(),
                axis: id("task.success.ratio"),
            },
            ObjectivePredicateProfileV1 {
                source_predicate_id: "task.terminal".to_string(),
                expected_unit: "boolean".to_string(),
                axis: id("task.terminal"),
            },
        ],
        actions: vec![
            ObjectiveActionProfileV1 {
                source_action_class: "read".to_string(),
                action_id: id("action.read"),
            },
            ObjectiveActionProfileV1 {
                source_action_class: "network".to_string(),
                action_id: id("action.network"),
            },
        ],
        soft_dimensions: vec![ObjectiveSoftDimensionProfileV1 {
            source_dimension_id: "quality".to_string(),
            expected_unit: "ratio".to_string(),
            expected_direction: ObjectiveSoftDirectionV1::Maximize,
            dimension: id("quality.ratio"),
            baseline_weight: FixedQ32::from_raw(1_i64 << 31),
        }],
        evidence_requirements: vec![ObjectiveEvidenceProfileV1 {
            source_requirement_id: "evidence.quality".to_string(),
            axis: id("evidence.confidence"),
        }],
        resources: ObjectiveResourceProfileV1 {
            time_micros: resource_axis("time", ConstraintClass::Task),
            token_count: resource_axis("tokens", ConstraintClass::Task),
            compute_micros: resource_axis("compute", ConstraintClass::Environment),
            memory_bytes: resource_axis("memory", ConstraintClass::Environment),
            network_bytes: resource_axis("network", ConstraintClass::Principal),
            external_effect_count: resource_axis("effects", ConstraintClass::Principal),
        },
        risk: ObjectiveRiskProfileV1 {
            evidence_source: id("objective.risk.profile"),
            class: ConstraintClass::Principal,
            risk_constraint_id: id("risk.class"),
            risk_axis: id("risk.class.value"),
            low_value: FixedQ32::from_raw(/*raw*/ 0),
            medium_value: FixedQ32::from_raw(/*raw*/ 1),
            high_value: FixedQ32::from_raw(/*raw*/ 2),
            critical_value: FixedQ32::from_raw(/*raw*/ 3),
            rollback_constraint_id: id("risk.rollback"),
            rollback_axis: id("risk.rollback.value"),
            rollback_none_value: FixedQ32::from_raw(/*raw*/ 0),
            rollback_reversible_value: FixedQ32::from_raw(/*raw*/ 1),
            rollback_compensatable_value: FixedQ32::from_raw(/*raw*/ 2),
            rollback_irreversible_value: FixedQ32::from_raw(/*raw*/ 3),
            compensation_constraint_id: id("risk.compensation"),
            compensation_axis: id("risk.compensation.value"),
            compensation_false_value: FixedQ32::from_raw(/*raw*/ 0),
            compensation_true_value: FixedQ32::from_raw(/*raw*/ 1),
            abstention_constraint_id: id("risk.abstention"),
            abstention_axis: id("risk.abstention.value"),
            abstention_rules: vec![ObjectiveAbstentionRuleProfileV1 {
                source_rule: "ask".to_string(),
                value: FixedQ32::from_raw(/*raw*/ 1),
            }],
        },
    }
}

fn objective_envelope() -> ObjectiveSourceEnvelopeV1 {
    let mut envelope = ObjectiveSourceEnvelopeV1 {
        request_id: "request.agentd.001".to_string(),
        principal_scope_digest: digest("principal-scope"),
        intent_digest: Digest32::ZERO,
        structured_intent: ObjectiveStructuredIntentV1 {
            success_predicates: vec![ObjectiveSourcePredicateV1 {
                predicate_id: "task.success".to_string(),
                unit: "ratio".to_string(),
                comparator: ObjectivePredicateComparatorV1::GreaterThanOrEqual,
                bound_q32: 1_i64 << 31,
                evidence_source_id: "observer.task".to_string(),
                terminal: false,
            }],
            terminal_conditions: vec![ObjectiveSourcePredicateV1 {
                predicate_id: "task.terminal".to_string(),
                unit: "boolean".to_string(),
                comparator: ObjectivePredicateComparatorV1::Equal,
                bound_q32: FixedQ32::ONE.raw(),
                evidence_source_id: "observer.task".to_string(),
                terminal: true,
            }],
            legal_action_classes: vec!["read".to_string()],
            forbidden_action_classes: vec!["network".to_string()],
            confirmation_action_classes: Vec::new(),
            constraints: vec![ObjectiveSourceConstraintV1 {
                constraint_id: "latency.ceiling".to_string(),
                unit: "micros".to_string(),
                comparator: ObjectiveConstraintComparatorV1::LessThanOrEqual,
                bound_q32: 5_000,
                evidence_source_id: "observer.clock".to_string(),
                terminal: false,
            }],
            soft_dimensions: vec![ObjectiveSoftDimensionV1 {
                dimension_id: "quality".to_string(),
                unit: "ratio".to_string(),
                direction: ObjectiveSoftDirectionV1::Maximize,
                minimum_weight_q32: 0,
                maximum_weight_q32: FixedQ32::ONE.raw(),
            }],
            evidence_requirements: vec![ObjectiveEvidenceRequirementV1 {
                requirement_id: "evidence.quality".to_string(),
                evidence_source_id: "observer.evidence".to_string(),
                minimum_confidence_ppm: 900_000,
                terminal: true,
            }],
            resources: ObjectiveResourcesV1 {
                time_micros: 10_000,
                token_count: 1_000,
                compute_micros: 50_000,
                memory_bytes: 1_048_576,
                network_bytes: 0,
                external_effect_count: 0,
            },
            risk: ObjectiveRiskV1 {
                risk_class: ObjectiveRiskClassV1::Low,
                abstention_rule: "ask".to_string(),
                rollback_class: ObjectiveRollbackClassV1::Reversible,
                compensation_required: false,
            },
            provenance: ObjectiveProvenanceV1 {
                source_digest: digest("source-bytes"),
                normalization_profile_digest: digest("normalization-v1"),
            },
        },
        source_trust_class: ObjectiveSourceTrustV1::Principal,
        locale: "en-US".to_string(),
        observed_at: "2026-09-08T10:00:00Z".to_string(),
        deadline: Some("2026-09-08T10:05:00Z".to_string()),
        input_schema_digest: digest("schema-v1"),
    };
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(&envelope).expect("objective intent");
    envelope
}

fn objective_context(
    profile: &ObjectiveAdmissionProfileV1,
    envelope: &ObjectiveSourceEnvelopeV1,
) -> ObjectiveAdmissionContextV1 {
    ObjectiveAdmissionContextV1 {
        revision: revision(/*value*/ 7),
        now_unix_micros: NOW_MICROS,
        selected_profile_digest: profile.digest().expect("profile digest"),
        source_authentication: ObjectiveSourceAuthenticationV1::Principal {
            principal_scope_digest: envelope.principal_scope_digest,
            source_digest: envelope.structured_intent.provenance.source_digest,
        },
    }
}

fn owner_bindings() -> Vec<OwnerBindingV1> {
    [
        "objective.compiler",
        "utility.ndu",
        "neuron.runtime",
        "prompt.optimizer",
        "intuition.policy",
        "context.compiler",
        "learning.eval",
    ]
    .into_iter()
    .enumerate()
    .map(|(index, owner)| OwnerBindingV1 {
        owner_id: id(owner),
        generation: generation((index + 1) as u64),
        implementation_digest: digest(&format!("{owner}:impl")),
        key_digest: digest(&format!("{owner}:key")),
        key_epoch: (index + 1) as u64,
    })
    .collect()
}

fn authority_signing_key() -> SigningKey {
    SigningKey::from_bytes(&[7_u8; 32])
}

fn authority_verifier() -> IntelligenceAuthorityVerifierV1 {
    let signing = authority_signing_key();
    IntelligenceAuthorityVerifierV1 {
        signer_id: "qualification.intelligence-authority".to_string(),
        verifying_key: signing.verifying_key().to_bytes(),
        signer_key_epoch: 1,
    }
}

fn write_authority_file(path: &std::path::Path, owners: &[OwnerBindingV1], frontier: Digest32) {
    let not_before_ms = wall_clock_ms().expect("authority fixture clock");
    write_authority_file_with_window(
        path,
        owners,
        frontier,
        not_before_ms,
        not_before_ms.checked_add(60_000).expect("fixture expiry"),
        /*signer_key_epoch*/ 1,
    );
}

fn write_authority_file_with_window(
    path: &std::path::Path,
    owners: &[OwnerBindingV1],
    frontier: Digest32,
    not_before_ms: u64,
    expires_at_ms: u64,
    signer_key_epoch: u64,
) {
    let file = IntelligenceAuthorityFileV1 {
        schema_version: 2,
        authority_epoch: 11,
        not_before_ms,
        expires_at_ms,
        signer_key_epoch,
        revocation_frontier_digest: frontier.to_string(),
        owners: owners
            .iter()
            .map(|owner| IntelligenceAuthorityOwnerFileV1 {
                owner_id: owner.owner_id.to_string(),
                generation: owner.generation.get(),
                implementation_digest: owner.implementation_digest.to_string(),
                key_digest: owner.key_digest.to_string(),
                key_epoch: owner.key_epoch,
            })
            .collect(),
        signer_id: "qualification.intelligence-authority".to_string(),
        signature: Vec::new(),
    };
    let mut file = file;
    let signing = authority_signing_key();
    file.signature = signing
        .sign(&authority_signing_payload(&file).expect("authority payload"))
        .to_bytes()
        .to_vec();
    std::fs::write(path, serde_json::to_vec(&file).expect("authority json"))
        .expect("write authority");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
            .expect("private authority file");
    }
}

struct Fixture {
    request: CanonicalIntelligenceRunRequestV1,
    inputs: AgentdIntelligenceOwnerInputsV1,
    owners: Vec<OwnerBindingV1>,
}

fn fixture() -> Fixture {
    fixture_with_owners(owner_bindings())
}

fn fixture_with_owners(owners: Vec<OwnerBindingV1>) -> Fixture {
    fixture_with_envelope(owners, objective_envelope())
}

fn fixture_with_envelope(
    owners: Vec<OwnerBindingV1>,
    envelope: ObjectiveSourceEnvelopeV1,
) -> Fixture {
    let profile = objective_profile();
    let objective_context = objective_context(&profile, &envelope);
    fixture_with_admitted_envelope(owners, envelope, profile, objective_context)
}

fn fixture_with_admitted_envelope(
    owners: Vec<OwnerBindingV1>,
    envelope: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    objective_context: ObjectiveAdmissionContextV1,
) -> Fixture {
    let objective = admit_and_compile_objective_v1(&envelope, &profile, &objective_context)
        .expect("objective admission")
        .compile_result
        .expect("compiled objective");
    let objective_digest = objective.objective.semantic_digest;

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
        generation: generation(/*value*/ 7),
        contributions: vec![UtilityContribution {
            candidate_id: id("action.read"),
            organ_id: id("planner"),
            objective_digest,
            generation: generation(/*value*/ 7),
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
            support_digest: digest("utility-support"),
        }],
    };
    let mut abstain = utility_contributions.contributions[0].clone();
    abstain.candidate_id = id("abstain");
    abstain.utility[0].value = FixedQ32::ZERO;
    utility_contributions.contributions.push(abstain);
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
    .expect("NDU");

    let model_digest = digest("model-artifact");
    let neural_config = SparseConfig {
        model_digest,
        normalization_digest: digest("normalization"),
        generation: generation(/*value*/ 7),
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
        scope_digest: digest("scope"),
        objective_digest,
        ndu_digest: ndu.evaluation_digest_v2,
        body_digest: digest("body"),
        input_digest: digest("approved-input"),
        sequence: 1,
        monotonic_micros: 1,
        drive_q24: vec![Q24, Q24 / 2, 0, 0, 0],
        prediction_q24: vec![0; 5],
    };
    let (_, neural_receipt) =
        sparse_tick(&neural_config, &neural_tick, /*previous*/ None).expect("neural tick");

    let prompt_registry = digest("prompt-registry");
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
            support_digest: digest("prompt-support"),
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
        support_digest: digest("action-support"),
    }];
    let intuition_candidate_digest =
        canonical_candidate_set_digest_v1(&intuition_candidates).expect("candidate digest");
    let intuition_order_digest =
        canonical_candidate_order_digest_v1(&intuition_candidates).expect("order digest");
    let policy_digest = digest("intuition-policy");
    let objective_class_digest = digest("objective-class");
    let intuition_request = CalibratedDecisionRequestV1 {
        decision_id: id("run:agentd-intelligence"),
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
        authority_epoch: 11,
        body_generation: generation(/*value*/ 7),
        configuration_digest: digest("agentd-intelligence-config"),
        revocation_frontier_digest: digest("revocation-frontier"),
        owner_bindings: owners.clone(),
    })
    .expect("canonical snapshot");

    let context_request = CompilationRequest {
        compilation_id: id("context.agentd"),
        run_snapshot_digest: snapshot.digest(),
        objective_digest,
        token_budget: 16,
        items: vec![ContextItem {
            item_id: id("instruction.readonly"),
            role: ContextRole::TrustedInstruction,
            content_digest: digest("instruction"),
            source_digest: digest("instruction-source"),
            token_count: 2,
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
            support_digest: digest("evaluation-support"),
        }],
    };

    Fixture {
        request: CanonicalIntelligenceRunRequestV1 {
            run_id: id("run:agentd-intelligence"),
            snapshot,
            legal_candidates: LegalActionCandidateSetRequestV1 {
                candidate_set_id: id("candidate-set.agentd"),
                state_digest: objective_digest,
                generator_id: id("intelligence.control"),
                grammar_digest: digest("legal-grammar"),
                candidates: vec![LegalActionCandidateV1 {
                    candidate_id: id("action.read"),
                    support_digest: digest("action-support"),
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
            objective_envelope: envelope,
            objective_profile: profile,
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
        owners,
    }
}

pub(crate) fn run_record(
    value: &Fixture,
    agent_id: &str,
) -> codex_hepta_learning_ledger::RunStartRecordV1 {
    use codex_hepta_learning_ledger::*;
    let now = wall_clock_ms().expect("clock");
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent_id.as_bytes());
    // Retain the exact protocol bytes of the admitted fixture. Identity
    // projection must never succeed on the historical empty placeholder.
    let inputs = &value.inputs;
    let admitted = admit_and_compile_objective_v1(
        &inputs.objective_envelope,
        &inputs.objective_profile,
        &inputs.objective_context,
    )
    .expect("admit original objective");
    let compiled = admitted.compile_result.expect("compile original objective");
    let protocol = codex_hepta_objective::encode_authenticated_objective_function_v1(
        &compiled,
        &inputs.objective_envelope,
        &inputs.objective_profile,
        &inputs.objective_context,
        &admitted.receipt,
    )
    .expect("canonical objective protocol");
    let semantic =
        codex_hepta_objective::canonical_native_objective_semantic_bytes_v1(&compiled.objective);
    let original = value.request.snapshot.objective_digest();
    assert_eq!(protocol.native_semantic_digest(), original);
    assert_eq!(Digest32::of_bytes(&semantic), original);
    RunStartRecordV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: id("issuer.objective"),
            key_epoch: 1,
            message_id: id("message.cell"),
            sequence: 1,
            expires_at_ms: now + 60_000,
            scope_digest: Digest32::of_bytes(&scope),
            signed_body_digest: digest("signed-cell-body"),
            signature: [7; 64],
        },
        admission: RunStartAdmissionBindingV1 {
            profile_id: value.inputs.objective_profile.profile_id.clone(),
            profile_revision: value.inputs.objective_profile.profile_revision.get(),
            profile_digest: value.inputs.objective_profile.digest().expect("profile"),
            supplied_source_digest: digest("supplied-cell-source"),
            intent_digest: digest("cell-intent"),
            admitted_source_digest: digest("admitted-cell-source"),
            observed_at_unix_micros: now * 1000,
            deadline_unix_micros: (now + 60_000) * 1000,
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        },
        disposition: RunStartObjectiveDispositionV1::Compiled,
        snapshot: RunStartSnapshotV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            hard_constraint_digest: digest("hard"),
            preference_state_digest: digest("preference"),
            model_tuple_digest: digest("model"),
            prompt_registry_digest: digest("prompt"),
            artifact_set_digest: digest("artifact"),
            authority_epoch: value.request.snapshot.authority_epoch(),
            generation: value.request.snapshot.body_generation().get(),
            fence_digest: digest("fence"),
        },
        runtime_body_digest: digest("body"),
        objective_semantic_bytes: semantic,
        objective_function_v1_digest: protocol.protocol_digest(),
        objective_function_v1_bytes: protocol.canonical_bytes().to_vec(),
    }
}

#[test]
fn cell_fixture_requires_both_original_protocol_fields() {
    let f = fixture();
    let mut record = run_record(&f, "agent.product");
    let project = crate::lane_b_runtime::revalidated_run_start_snapshot;
    project(&record).expect("admitted original identity");
    let encoded = std::mem::take(&mut record.objective_function_v1_bytes);
    assert!(matches!(
        project(&record),
        Err(crate::AgentRunError::InvalidRunStart(
            "canonical ObjectiveFunctionV1 identity"
        ))
    ));
    record.objective_function_v1_bytes = encoded;
    record.objective_function_v1_digest = Digest32::from_array([0; 32]);
    assert!(matches!(
        project(&record),
        Err(crate::AgentRunError::InvalidRunStart(
            "canonical ObjectiveFunctionV1 identity"
        ))
    ));
}

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_owner_product_path_records_decision_outcome_and_reopens() {
    let (fixture, evaluation_trust) = signed::signed_fixture();
    let temp = authority_test_directory().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("host-root evaluator trust");
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit(&mut coordinator, fixture.request, fixture.inputs)
        .await
        .expect("product prepare and Agentd admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt: attached,
    } = outcome
    else {
        panic!("selected real-owner path must be ready");
    };
    assert!(!prepared.envelope.utility_receipt_digest.is_zero());
    assert!(!prepared.dispatch_proposal_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(attached.phase, RunPhase::ContextAttached);
    assert_eq!(
        attached.compilation_receipt_digest.as_deref(),
        Some(prepared.envelope.envelope_digest.to_string().as_str())
    );
    let dispatched = coordinator
        .mark_dispatched(
            wall_clock_ms().expect("dispatch clock"),
            &attached.run_id,
            attached.revision,
        )
        .expect("commit dispatch before physical effect");
    assert_eq!(dispatched.phase, RunPhase::Dispatched);

    let ledger_path = temp.path().join("learning-ledger");
    let binding = digest("agentd-intelligence-ledger-binding");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&ledger_path)
        .expect("create ledger");
    let mut ledger = DurableLedger::create(file, binding, 16).expect("ledger");
    let decision = runner
        .append_decision(
            &mut ledger,
            Digest32::ZERO,
            &prepared,
            id("episode.agentd"),
            id("intuition.policy"),
        )
        .expect("decision append");
    assert_eq!(decision.disposition, AppendDisposition::Appended);

    let outcome = runner
        .append_outcome(
            &mut ledger,
            decision.chain_digest,
            &prepared,
            id("outcome-record.agentd"),
            id("outcome.agentd"),
            id("episode.agentd"),
            id("observer.independent"),
            FixedQ32::ONE,
            OutcomeFinality::Terminal,
            digest("terminal-observation"),
        )
        .expect("outcome append");
    assert_eq!(outcome.disposition, AppendDisposition::Appended);
    let terminal = coordinator
        .observe_terminal(
            &dispatched.run_id,
            dispatched.revision,
            RunPhase::Succeeded,
            /*terminal_observed*/ true,
        )
        .expect("commit independently observed terminal");
    assert_eq!(terminal.phase, RunPhase::Succeeded);
    assert!(terminal.terminal_observed);
    assert_eq!(
        terminal.compilation_receipt_digest.as_deref(),
        Some(prepared.envelope.envelope_digest.to_string().as_str())
    );
    assert_eq!(ledger.records().expect("records").len(), 2);
    assert!(matches!(
        ledger.records().expect("records")[0].event,
        LedgerEvent::Decision(_)
    ));
    assert!(matches!(
        ledger.records().expect("records")[1].event,
        LedgerEvent::Outcome(_)
    ));

    drop(ledger);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&ledger_path)
        .expect("reopen ledger");
    let mut recovered = DurableLedger::recover(
        file,
        binding,
        16,
        LedgerRecovery::Acknowledged(LedgerAnchor {
            sequence: 2,
            chain_digest: outcome.chain_digest,
        }),
    )
    .expect("recover");
    assert_eq!(recovered.records().expect("recovered records").len(), 2);

    let replay = runner
        .append_outcome(
            &mut recovered,
            decision.chain_digest,
            &prepared,
            id("outcome-record.agentd"),
            id("outcome.agentd"),
            id("episode.agentd"),
            id("observer.independent"),
            FixedQ32::ONE,
            OutcomeFinality::Terminal,
            digest("terminal-observation"),
        )
        .expect("exact outcome retry");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn unsigned_currentness_substitution_fails_before_owner_use() {
    let fixture = fixture();
    let temp = authority_test_directory().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&authority).expect("authority bytes"))
            .expect("authority json");
    value["authority_epoch"] = serde_json::json!(12);
    std::fs::write(
        &authority,
        serde_json::to_vec(&value).expect("tampered authority json"),
    )
    .expect("tamper authority");
    let runner = fixture_runner(authority, authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::FreshnessUnavailable(_)
        ))
    ));
}

#[cfg(feature = "qualification-legacy-learning-write")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn final_use_revocation_race_fails_before_decision_publication() {
    let (fixture, evaluation_trust) = signed::signed_fixture();
    let temp = authority_test_directory().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority.clone(), authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("host-root evaluator trust");
    let outcome = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await
        .expect("prepare");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("ready");
    };
    let checkpoint = runner
        .authority_rollback
        .current()
        .expect("accepted checkpoint");
    let floor_path = runner.authority_rollback.path().to_owned();
    let floor_bytes = std::fs::read(&floor_path).expect("durable checkpoint bytes");

    write_authority_file(
        &authority,
        &fixture.owners,
        digest("new-revocation-frontier"),
    );

    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(temp.path().join("ledger"))
        .expect("create ledger");
    let mut ledger =
        DurableLedger::create(file, digest("binding"), 16).expect("create durable ledger");
    assert!(matches!(
        runner.append_decision(
            &mut ledger,
            Digest32::ZERO,
            &prepared,
            id("episode.agentd"),
            id("intuition.policy"),
        ),
        Err(AgentdIntelligenceLedgerError::Currentness(
            CanonicalIntelligenceError::FreshnessUnavailable(_)
        ))
    ));
    // The same epoch now names a different signed manifest. The independent
    // floor rejects it before the canonical frontier comparison can run.
    assert_eq!(
        runner.authority_rollback.current().expect("checkpoint"),
        checkpoint
    );
    assert_eq!(
        std::fs::read(&floor_path).expect("durable checkpoint"),
        floor_bytes
    );
    assert!(ledger.records().expect("records").is_empty());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_current_owner_fails_before_product_use() {
    let fixture = fixture();
    let temp = authority_test_directory().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    let mut owners = fixture.owners.clone();
    owners.retain(|owner| owner.owner_id.as_str() != "utility.ndu");
    write_authority_file(
        &authority,
        &owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::FreshnessUnavailable(_)
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_manifest_validity_and_signer_epoch_fail_closed() {
    // Keep the original three manifest failures at the real product runner,
    // in addition to the lower-level whole-manifest and durable-floor cases.
    for case in 0..3 {
        let fixture = fixture();
        let temp = authority_test_directory().expect("private authority directory");
        let authority = temp.path().join("intelligence-authority.json");
        let now_ms = wall_clock_ms().expect("authority wall clock");
        let (not_before_ms, expires_at_ms, signer_key_epoch) = match case {
            0 => (
                now_ms.checked_sub(2_000).expect("past issue"),
                now_ms.checked_sub(1_000).expect("past expiry"),
                3,
            ),
            1 => (
                now_ms.checked_add(60_000).expect("future issue"),
                now_ms.checked_add(61_000).expect("future expiry"),
                3,
            ),
            2 => (
                now_ms.checked_sub(1_000).expect("current issue"),
                now_ms.checked_add(60_000).expect("current expiry"),
                4,
            ),
            _ => unreachable!("three original authority cases"),
        };
        write_authority_file_with_window(
            &authority,
            &fixture.owners,
            fixture.request.snapshot.revocation_frontier_digest(),
            not_before_ms,
            expires_at_ms,
            signer_key_epoch,
        );
        let mut verifier = authority_verifier();
        verifier.signer_key_epoch = 3;
        let runner = fixture_runner(authority, verifier).expect("runner");
        let before = runner
            .authority_rollback
            .current()
            .expect("trusted checkpoint");
        assert!(
            matches!(
                runner
                    .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
                    .await,
                Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::FreshnessUnavailable(_)
                ))
            ),
            "original authority case {case}"
        );
        assert_eq!(
            runner
                .authority_rollback
                .current()
                .expect("unchanged floor"),
            before,
            "original authority case {case}"
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn total_budget_timeout_never_creates_a_dispatch_or_ledger_capability() {
    let mut fixture = fixture();
    fixture.request.budget = CanonicalBudgetV1 {
        total_micros: 7,
        objective_micros: 1,
        utility_micros: 1,
        neural_micros: 1,
        prompt_micros: 1,
        intuition_micros: 1,
        context_micros: 1,
        evaluation_micros: 1,
    };
    let temp = authority_test_directory().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier()).expect("runner");
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await;
    assert!(
        matches!(
            result,
            Err(AgentdIntelligenceProductError::TimedOut)
                | Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        class: CanonicalPortFailureClassV1::TimedOut,
                        ..
                    }
                ))
        ),
        "either total or owner-local deadline must reject before admission: {result:?}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn aborted_owner_work_retains_its_budget_until_computation_finishes() {
    let temp = authority_test_directory().expect("tempdir");
    let runner =
        fixture_runner(temp.path().join("authority.json"), authority_verifier()).expect("runner");
    let mut releases = Vec::new();
    let mut workers = Vec::new();
    for _ in 0..MAX_CANONICAL_OWNER_WORKERS {
        let (started, ready) = tokio::sync::oneshot::channel();
        let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
        let worker = runner
            .spawn_owner_work(move || {
                started.send(()).expect("announce worker start");
                finish.recv().expect("test releases worker");
            })
            .expect("bounded admission");
        timeout(Duration::from_secs(5), ready)
            .await
            .expect("worker started")
            .expect("start acknowledgement");
        worker.abort();
        releases.push(release);
        workers.push(worker);
    }
    assert_eq!(runner.worker_slots.available_permits(), 0);
    let fixture = fixture();
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await;
    let saturated = matches!(
        runner.spawn_owner_work(|| ()),
        Err(AgentdIntelligenceProductError::Busy)
    );
    for release in releases {
        release.send(()).expect("release real worker");
    }
    assert!(matches!(result, Err(AgentdIntelligenceProductError::Busy)));
    assert!(
        saturated,
        "a fifth owner worker must fail closed while aborted work still runs"
    );
    for worker in workers {
        timeout(Duration::from_secs(5), worker)
            .await
            .expect("bounded completion")
            .expect("already-running worker completes");
    }
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    let ready = runner
        .spawn_owner_work(|| 7_u32)
        .expect("capacity restored");
    assert_eq!(ready.await.expect("new work completes"), 7);
}

#[path = "intelligence_product_deadline_tests.rs"]
mod deadline;
#[path = "intelligence_product_signed_tests.rs"]
mod signed;

#[path = "intelligence_product_qualified_tests.rs"]
mod qualified;

#[path = "intelligence_cell_tests.rs"]
mod cell;
#[path = "intelligence_published_qualified_tests.rs"]
pub(super) mod product_qualified;

#[path = "intelligence_selected_evaluation_tests.rs"]
mod selected_evaluation;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn committed_cell_runner_uses_the_durable_running_generation_and_fence() {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_paths::HeptaFleetRoot;

    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("evaluation owner");
    evaluator.key_digest = super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_with_owners(owners);
    let eval_binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    let (evaluation_trust, signed_evaluation) =
        super::evaluation_tests::evidence_fixture(&eval_binding, wall_clock_ms().expect("clock"));
    fixture.inputs.signed_evaluation = Some(signed_evaluation.into());
    let tmp = authority_test_directory().expect("temporary authority root");
    let root = tmp.path().canonicalize().expect("absolute path");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("test agent");
    let layout = fleet.layout().agent(&agent_id);
    let running = fixture.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: running.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = run_record(&fixture, "agent.product");
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    let observed_micros =
        crate::intelligence_run_start::wall_clock_micros().expect("current clock");
    record.admission.observed_at_unix_micros = observed_micros;
    record.admission.deadline_unix_micros = observed_micros
        .checked_add(fixture.request.budget.total_micros)
        .expect("bounded original deadline");
    let canonical_snapshot = fixture.request.snapshot.clone();
    let fence = crate::state::objective_run_fence(&identity, running);
    record.snapshot.fence_digest = Digest32::from_str(&fence).expect("durable fence");
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 60_000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;

    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let expected_canonical_request_digest =
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&fixture.request)
            .expect("canonical request commitment");
    let cell = cell::support::stage(
        &root,
        &fixture,
        /*observation*/ 3,
        std::sync::Arc::new(std::sync::Mutex::new(cell::support::ControlState::default())),
        std::sync::Arc::new(std::sync::Mutex::new(Vec::new())),
    );
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(&identity, &record)
        .expect("matching Running generation");
    let mut shifted = record.clone();
    shifted.snapshot.generation = identity.spawn_generation;
    assert!(invocation.validate(&identity, &shifted).is_err());
    shifted.snapshot.generation = running;
    shifted.snapshot.fence_digest = digest("foreign process fence");
    assert!(invocation.validate(&identity, &shifted).is_err());
    let runner = fixture_runner(authority, authority_verifier())
        .expect("registered seven-owner runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("activated independent evaluator trust");
    let completed = runner
        .prepare_cell_for_run_start(
            &record,
            invocation.request,
            invocation.inputs,
            cell.scope().clone(),
            cell,
            /*selected_evaluation*/ None,
        )
        .await
        .expect("owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome else {
        panic!("expected ready fixture");
    };
    assert_eq!(
        prepared.canonical_request_digest(),
        expected_canonical_request_digest
    );
    assert_eq!(prepared.run_snapshot().generation, running);
    assert_eq!(prepared.context_attachment().generation, running);
    assert_eq!(prepared.run_snapshot().fence_digest, fence);
    assert_eq!(prepared.context_attachment().fence_digest, fence);
    assert_eq!(prepared.snapshot, canonical_snapshot);
    assert_eq!(
        prepared.run_snapshot().request_digest,
        record.admission.admitted_source_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().body_digest,
        record.runtime_body_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().artifact_set_digest,
        record.snapshot.artifact_set_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().deadline_ms,
        record.admission.deadline_unix_micros.div_ceil(1_000)
    );
    prepared
        .require_run_start(&record)
        .expect("exact original provenance");
    let mut wrong_dispatch = prepared.clone();
    wrong_dispatch.dispatch_proposal_digest = digest("other dispatch proposal");
    assert!(matches!(
        wrong_dispatch.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_commitment = prepared.clone();
    wrong_commitment.canonical_request_digest = digest("other canonical request");
    assert!(matches!(
        wrong_commitment.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut other = record.clone();
    other.authentication.sequence += 1;
    assert!(matches!(
        prepared.require_run_start(&other),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut no_provenance = prepared.clone();
    no_provenance.run_start = None;
    assert!(matches!(
        no_provenance.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_runtime = prepared.clone();
    wrong_runtime.run_snapshot.request_digest = digest("other admitted source").to_string();
    assert!(matches!(
        wrong_runtime.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_context = prepared;
    wrong_context.context_attachment.body_digest = digest("other runtime body").to_string();
    assert!(matches!(
        wrong_context.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_preparation_does_not_restart_an_elapsed_original_budget() -> anyhow::Result<()> {
    let fixture = fixture();
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = fixture.request.snapshot.body_generation().get();
    let now = crate::intelligence_run_start::wall_clock_micros()?;
    record.admission.observed_at_unix_micros = now
        .checked_sub(2_000)
        .ok_or_else(|| anyhow::anyhow!("fixture observation"))?;
    record.admission.deadline_unix_micros = now
        .checked_sub(1_000)
        .ok_or_else(|| anyhow::anyhow!("fixture deadline"))?;
    // Isolate admission expiration with authentication still live.
    record.authentication.expires_at_ms = now.div_ceil(1_000) + 60_000;
    let root = authority_test_directory()?;
    let runner = fixture_runner(
        root.path()
            .join("authority-not-needed-for-expired-admission.json"),
        authority_verifier(),
    )?;
    assert!(matches!(
        runner
            .prepare_for_run_start(&record, fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    Ok(())
}

#[path = "intelligence_request_commitment_tests.rs"]
mod request_commitment;

#[path = "intelligence_product_worker_tests.rs"]
mod worker_lifecycle;

#[path = "intelligence_invocation_worker_tests.rs"]
mod invocation_worker;

#[path = "intelligence_owner_work_tests.rs"]
mod owner_work;

#[path = "intelligence_prepared_integrity_tests.rs"]
mod prepared_integrity;

#[path = "intelligence_product_observability_tests.rs"]
mod observability;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_runner_uses_the_durable_running_generation_and_fence_with_product_qualification()
{
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
    use codex_hepta_paths::HeptaFleetRoot;

    let (fixture, evaluation_trust, product) =
        product_qualified::qualified_fixture(signed::signed_fixture().0, generation(/*value*/ 7));
    let tmp = authority_test_directory().expect("temporary authority root");
    let root = tmp.path().canonicalize().expect("absolute path");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("test agent");
    let layout = fleet.layout().agent(&agent_id);
    let running = fixture.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: running.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    let observed_micros =
        crate::intelligence_run_start::wall_clock_micros().expect("current clock");
    record.admission.observed_at_unix_micros = observed_micros;
    record.admission.deadline_unix_micros = observed_micros
        .checked_add(fixture.request.budget.total_micros)
        .expect("bounded original deadline");
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let canonical_snapshot = fixture.request.snapshot.clone();
    let fence = crate::state::objective_run_fence(&identity, running);
    record.snapshot.fence_digest = Digest32::from_str(&fence).expect("durable fence");

    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let expected_canonical_request_digest =
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&fixture.request)
            .expect("canonical request commitment");
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(&identity, &record)
        .expect("matching Running generation");
    let mut shifted = record.clone();
    shifted.snapshot.generation = identity.spawn_generation;
    assert!(invocation.validate(&identity, &shifted).is_err());
    shifted.snapshot.generation = running;
    shifted.snapshot.fence_digest = digest("foreign process fence");
    assert!(invocation.validate(&identity, &shifted).is_err());
    let runner = fixture_runner(authority, authority_verifier())
        .expect("registered seven-owner runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("activated independent evaluator trust");
    let outcome = runner
        .prepare_product_qualified_for_run_start(
            &record,
            invocation.request,
            invocation.inputs,
            product,
        )
        .await
        .expect("owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("expected ready fixture");
    };
    assert_eq!(
        prepared.canonical_request_digest(),
        expected_canonical_request_digest
    );
    assert_eq!(prepared.run_snapshot().generation, running);
    assert_eq!(prepared.context_attachment().generation, running);
    assert_eq!(prepared.run_snapshot().fence_digest, fence);
    assert_eq!(prepared.context_attachment().fence_digest, fence);
    assert_eq!(prepared.snapshot, canonical_snapshot);
    assert_eq!(
        prepared.run_snapshot().request_digest,
        record.admission.admitted_source_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().body_digest,
        record.runtime_body_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().artifact_set_digest,
        record.snapshot.artifact_set_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().deadline_ms,
        record.admission.deadline_unix_micros.div_ceil(1_000)
    );
    prepared
        .require_run_start(&record)
        .expect("exact original provenance");
    let mut wrong_dispatch = prepared.clone();
    wrong_dispatch.dispatch_proposal_digest = digest("other dispatch proposal");
    assert!(matches!(
        wrong_dispatch.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_commitment = prepared.clone();
    wrong_commitment.canonical_request_digest = digest("other canonical request");
    assert!(matches!(
        wrong_commitment.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut other = record.clone();
    other.authentication.sequence += 1;
    assert!(matches!(
        prepared.require_run_start(&other),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut no_provenance = prepared.clone();
    no_provenance.run_start = None;
    assert!(matches!(
        no_provenance.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_runtime = prepared.clone();
    wrong_runtime.run_snapshot.request_digest = digest("other admitted source").to_string();
    assert!(matches!(
        wrong_runtime.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_context = prepared;
    wrong_context.context_attachment.body_digest = digest("other runtime body").to_string();
    assert!(matches!(
        wrong_context.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_runner_uses_the_durable_running_generation_and_fence() {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
    use codex_hepta_paths::HeptaFleetRoot;

    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("evaluation owner");
    evaluator.key_digest = super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_with_owners(owners);
    let eval_binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    let (evaluation_trust, signed_evaluation) =
        super::evaluation_tests::evidence_fixture(&eval_binding, wall_clock_ms().expect("clock"));
    fixture.inputs.signed_evaluation = Some(signed_evaluation.into());
    let tmp = authority_test_directory().expect("temporary authority root");
    let root = tmp.path().canonicalize().expect("absolute path");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("test agent");
    let layout = fleet.layout().agent(&agent_id);
    let running = fixture.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: running.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    let observed_micros =
        crate::intelligence_run_start::wall_clock_micros().expect("current clock");
    record.admission.observed_at_unix_micros = observed_micros;
    record.admission.deadline_unix_micros = observed_micros
        .checked_add(fixture.request.budget.total_micros)
        .expect("bounded original deadline");
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros.div_ceil(1_000);
    let canonical_snapshot = fixture.request.snapshot.clone();
    let fence = crate::state::objective_run_fence(&identity, running);
    record.snapshot.fence_digest = Digest32::from_str(&fence).expect("durable fence");

    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let expected_canonical_request_digest =
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&fixture.request)
            .expect("canonical request commitment");
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(&identity, &record)
        .expect("matching Running generation");
    let mut shifted = record.clone();
    shifted.snapshot.generation = identity.spawn_generation;
    assert!(invocation.validate(&identity, &shifted).is_err());
    shifted.snapshot.generation = running;
    shifted.snapshot.fence_digest = digest("foreign process fence");
    assert!(invocation.validate(&identity, &shifted).is_err());
    let runner = fixture_runner(authority, authority_verifier())
        .expect("registered seven-owner runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("activated independent evaluator trust");
    let outcome = runner
        .prepare_for_run_start(&record, invocation.request, invocation.inputs)
        .await
        .expect("owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("expected ready fixture");
    };
    assert_eq!(
        prepared.canonical_request_digest(),
        expected_canonical_request_digest
    );
    assert_eq!(prepared.run_snapshot().generation, running);
    assert_eq!(prepared.context_attachment().generation, running);
    assert_eq!(prepared.run_snapshot().fence_digest, fence);
    assert_eq!(prepared.context_attachment().fence_digest, fence);
    assert_eq!(prepared.snapshot, canonical_snapshot);
    assert_eq!(
        prepared.run_snapshot().request_digest,
        record.admission.admitted_source_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().body_digest,
        record.runtime_body_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().artifact_set_digest,
        record.snapshot.artifact_set_digest.to_string()
    );
    assert_eq!(
        prepared.run_snapshot().deadline_ms,
        record.admission.deadline_unix_micros.div_ceil(1_000)
    );
    prepared
        .require_run_start(&record)
        .expect("exact original provenance");
    let mut wrong_dispatch = prepared.clone();
    wrong_dispatch.dispatch_proposal_digest = digest("other dispatch proposal");
    assert!(matches!(
        wrong_dispatch.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_commitment = prepared.clone();
    wrong_commitment.canonical_request_digest = digest("other canonical request");
    assert!(matches!(
        wrong_commitment.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut other = record.clone();
    other.authentication.sequence += 1;
    assert!(matches!(
        prepared.require_run_start(&other),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut no_provenance = prepared.clone();
    no_provenance.run_start = None;
    assert!(matches!(
        no_provenance.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_runtime = prepared.clone();
    wrong_runtime.run_snapshot.request_digest = digest("other admitted source").to_string();
    assert!(matches!(
        wrong_runtime.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
    let mut wrong_context = prepared;
    wrong_context.context_attachment.body_digest = digest("other runtime body").to_string();
    assert!(matches!(
        wrong_context.require_run_start(&record),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
}

#[path = "intelligence_retained_io_tests.rs"]
mod retained_io;

#[path = "objective_publication_validation_tests.rs"]
mod objective_publication_validation;

#[path = "intelligence_checkpointed_preparation_tests.rs"]
pub(super) mod checkpointed_preparation;
