//! Shared current seven-owner fixture for retained integration tests.
use super::*;
use codex_hepta_agentd::intelligence_authority_signing_payload_v2 as authority_signing_payload;

pub(crate) const Q24: i64 = 1 << 24;
pub(crate) const OBSERVED_MICROS: u64 = 1_788_861_600_000_000;
pub(crate) const NOW_MICROS: u64 = OBSERVED_MICROS + 1_000_000;

pub(crate) fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(crate) fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

pub(crate) fn revision(value: u64) -> Revision {
    Revision::new(value).expect("revision")
}

pub(crate) fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).expect("probability")
}

pub(crate) fn resource_axis(name: &str, class: ConstraintClass) -> ObjectiveResourceAxisProfileV1 {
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

pub(crate) fn objective_envelope() -> ObjectiveSourceEnvelopeV1 {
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

pub(crate) fn objective_context(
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

pub(crate) fn write_authority_file(
    path: &std::path::Path,
    owners: &[OwnerBindingV1],
    frontier: Digest32,
) {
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

pub(crate) fn write_authority_file_with_window(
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
    fixture_with_envelope(owners, objective_envelope())
}

pub(crate) fn fixture_with_envelope(
    owners: Vec<OwnerBindingV1>,
    envelope: ObjectiveSourceEnvelopeV1,
) -> Fixture {
    let profile = objective_profile();
    let objective_context = objective_context(&profile, &envelope);
    fixture_with_admitted_envelope(owners, envelope, profile, objective_context)
}

pub(crate) fn fixture_with_admitted_envelope(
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
