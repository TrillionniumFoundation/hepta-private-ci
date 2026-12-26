//! Shared test-only seven-owner input fixtures; independent host selection is
//! supplied by each caller. This module is not compiled into the product.
use super::*;
#[path = "intelligence_objective_test_fixture.rs"]
mod objective_fixture;
pub(crate) use objective_fixture::*;

#[path = "intelligence_authority_test_support.rs"]
mod authority_support;
pub(crate) use authority_support::authority_test_directory;
pub(crate) use authority_support::fixture_runner;

pub(crate) fn owner_bindings() -> Vec<OwnerBindingV1> {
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

pub(crate) fn authority_signing_key() -> SigningKey {
    SigningKey::from_bytes(&[7_u8; 32])
}

pub(crate) fn authority_verifier() -> IntelligenceAuthorityVerifierV1 {
    let signing = authority_signing_key();
    IntelligenceAuthorityVerifierV1 {
        signer_id: "qualification.intelligence-authority".to_string(),
        verifying_key: signing.verifying_key().to_bytes(),
        signer_key_epoch: 1,
    }
}

pub(crate) fn write_authority_file(path: &std::path::Path, owners: &[OwnerBindingV1], frontier: Digest32) {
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

pub(crate) struct Fixture {
    pub(crate) request: CanonicalIntelligenceRunRequestV1,
    pub(crate) inputs: AgentdIntelligenceOwnerInputsV1,
    pub(crate) owners: Vec<OwnerBindingV1>,
}

pub(crate) fn fixture() -> Fixture {
    fixture_with_owners(owner_bindings())
}

pub(crate) fn fixture_with_owners(owners: Vec<OwnerBindingV1>) -> Fixture {
    let profile = objective_profile();
    let envelope = objective_envelope();
    let objective_context = objective_context(&profile, &envelope);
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
        generation: generation(7),
        contributions: vec![UtilityContribution {
            candidate_id: id("action.read"),
            organ_id: id("planner"),
            objective_digest,
            generation: generation(7),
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
        generation: generation(7),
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
    let (_, neural_receipt) = sparse_tick(&neural_config, &neural_tick, None).expect("neural tick");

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
        body_generation: generation(7),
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

fn authority_signing_payload(
    file: &IntelligenceAuthorityFileV1,
) -> Result<Vec<u8>, serde_json::Error> {
    intelligence_authority_signing_payload_v2(file)
}

/// Binding-consistent data fixture only; it is not independently authenticated
/// or a substitute for AgentdState's real RunStart currentness checks.
pub(crate) fn run_record(
    value: &Fixture,
    agent_id: &str,
) -> codex_hepta_learning_ledger::RunStartRecordV1 {
    use codex_hepta_learning_ledger::*;
    let admitted = codex_hepta_objective::admit_and_compile_objective_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
    )
    .expect("objective admission");
    let compiled = admitted.compile_result.as_ref().expect("compiled objective");
    let protocol = codex_hepta_objective::encode_objective_function_v1(
        compiled,
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &admitted.receipt,
    )
    .expect("canonical ObjectiveFunctionV1");
    let now = wall_clock_ms().expect("clock");
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent_id.as_bytes());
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
        objective_semantic_bytes:
            codex_hepta_objective::canonical_native_objective_semantic_bytes_v1(&compiled.objective),
        objective_function_v1_digest: protocol.protocol_digest(),
        objective_function_v1_bytes: protocol.canonical_bytes().to_vec(),
    }
}
