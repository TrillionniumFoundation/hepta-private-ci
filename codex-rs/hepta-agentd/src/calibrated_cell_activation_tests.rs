use super::*;
use codex_hepta_intuition::AbstentionReasonV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::SlowPathReasonV1;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::ProbabilityQ32;

// Authored numeric examples only. No signing keys, grants, trusted source,
// actual teacher observation or real-user training success are asserted.
fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).unwrap()
}
fn spec() -> CalibratedCellProfileSpecV1 {
    CalibratedCellProfileSpecV1 {
        candidate_ids: [id("route:a"), id("route:b")],
        action_semantics_digest: digest("two-route-definition"),
        score_semantics_digest: digest("upstream-score-units-and-calibration"),
        policy_digest: digest("fixed-policy"),
        policy_generation: 3,
        objective_class_digest: digest("fixed-objective-class"),
        maximum_in_domain_ood_score: probability(1_u64 << 30),
        utility_lower: FixedQ32::from_raw(-4 * (1_i64 << 32)),
        utility_upper: FixedQ32::from_raw(4 * (1_i64 << 32)),
    }
}
fn profile() -> CalibratedCellActivationProfileV1 {
    CalibratedCellActivationProfileV1::new(spec()).unwrap()
}
fn request() -> CalibratedDecisionRequestV1 {
    let spec = spec();
    let candidates = vec![
        CalibratedActionCandidateV1 {
            candidate_id: spec.candidate_ids[0].clone(),
            legal: true,
            hard_veto: false,
            utility: FixedQ32::from_raw(-2 * (1_i64 << 32)),
            calibrated_confidence: probability(3 * (1_u64 << 30)),
            ood_score: probability(1_u64 << 29),
            assignment_probability: ProbabilityQ32::ONE,
            support_digest: digest("support-a"),
        },
        CalibratedActionCandidateV1 {
            candidate_id: spec.candidate_ids[1].clone(),
            legal: false,
            hard_veto: true,
            utility: FixedQ32::from_raw(2 * (1_i64 << 32)),
            calibrated_confidence: ProbabilityQ32::ONE,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::ZERO,
            support_digest: digest("support-b"),
        },
    ];
    CalibratedDecisionRequestV1 {
        decision_id: id("input:one"),
        objective_digest: digest("objective"),
        objective_class_digest: spec.objective_class_digest,
        state_digest: digest("state-one"),
        policy_digest: spec.policy_digest,
        policy_generation: spec.policy_generation,
        sequence: 10,
        minimum_confidence: probability(1_u64 << 31),
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Elevated,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("complete"),
            generator_digest: digest("generator"),
            grammar_digest: digest("grammar"),
            hard_filter_digest: digest("filter"),
            truncation_digest: digest("truncation"),
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates).unwrap(),
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates).unwrap(),
            candidate_count: 2,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("calibration"),
            policy_digest: spec.policy_digest,
            objective_class_digest: spec.objective_class_digest,
            generation: spec.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            measured_ece_ppm: 10_000,
            subgroup_audit_digest: digest("subgroups"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("ood"),
            policy_digest: spec.policy_digest,
            detector_digest: digest("detector"),
            support_digest: digest("ood-support"),
            generation: spec.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            maximum_in_domain_score: probability(1_u64 << 30),
            measured_false_acceptance_ppm: 100,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    }
}

#[test]
fn calibrated_cell_coordinate_units_and_rounding_are_exact() {
    let profile = profile();
    let mut input = request();
    assert_eq!(
        *profile.encode(&input).unwrap().values_q24(),
        [
            Q,
            0,
            3 * Q / 4,
            Q / 8,
            Q / 4,
            0,
            Q,
            Q,
            0,
            3 * Q / 4,
            0,
            Q,
            0,
            Q / 2
        ]
    );
    for (raw, expected) in [
        (0, 0),
        (127, 0),
        (128, 1),
        (129, 1),
        ((1_u64 << 32) - 1, Q),
        (1_u64 << 32, Q),
    ] {
        input.minimum_confidence = probability(raw);
        assert_eq!(profile.encode(&input).unwrap().values_q24()[13], expected);
    }
    for (risk, one) in [
        (RiskClass::Low, 10),
        (RiskClass::Elevated, 11),
        (RiskClass::High, 12),
    ] {
        input.risk_class = risk;
        let activation = profile.encode(&input).unwrap();
        assert_eq!(activation.values_q24()[one], Q);
        assert_eq!(activation.values_q24()[10..13].iter().sum::<i64>(), Q);
    }
}

#[test]
fn calibrated_cell_identity_and_teacher_labels_never_enter_coordinates() {
    let profile = profile();
    let input = request();
    let original = profile.encode(&input).unwrap();
    let mut changed = input;
    changed.decision_id = id("input:two");
    changed.state_digest = digest("other-state");
    changed.candidates[0].support_digest = digest("other-source");
    changed.candidates[0].assignment_probability = ProbabilityQ32::ZERO;
    changed.candidates[1].assignment_probability = ProbabilityQ32::ONE;
    let second = profile.encode(&changed).unwrap();
    assert_eq!(original.values_q24(), second.values_q24());
    assert_eq!(original.input_digest(), second.input_digest());
    assert_ne!(original.request_digest(), second.request_digest());
    assert_eq!(
        profile
            .teacher_label(&CalibratedDispositionV1::Selected(id("route:a")))
            .unwrap(),
        [Q, 0]
    );
    assert_eq!(
        profile
            .teacher_label(&CalibratedDispositionV1::Selected(id("route:b")))
            .unwrap(),
        [0, Q]
    );
    assert_eq!(original, profile.encode(&request()).unwrap());
}

#[test]
fn calibrated_cell_refuses_unsupported_actions_policies_and_assignment() {
    use CalibratedCellActivationErrorV1 as E;
    let profile = profile();
    let mutations: [(fn(&mut CalibratedDecisionRequestV1), E); 9] = [
        (|r| r.candidates.swap(0, 1), E::CandidateOrder),
        (
            |r| {
                r.candidates.pop();
            },
            E::CandidateOrder,
        ),
        (
            |r| r.candidates[1].candidate_id = id("route:a"),
            E::CandidateOrder,
        ),
        (|r| r.policy_digest = digest("new-policy"), E::PolicyBinding),
        (|r| r.policy_generation += 1, E::PolicyBinding),
        (
            |r| r.objective_class_digest = digest("new-class"),
            E::PolicyBinding,
        ),
        (
            |r| r.ood.maximum_in_domain_score = ProbabilityQ32::ONE,
            E::PolicyBinding,
        ),
        (
            |r| r.completeness.omitted_count_bound = 1,
            E::IncompleteCandidateSet,
        ),
        (
            |r| {
                r.assignment = AssignmentModeV1::CounterBased {
                    random_stream_digest: digest("stream"),
                    draw: ProbabilityQ32::ZERO,
                    abstain_probability: ProbabilityQ32::ZERO,
                }
            },
            E::RandomAssignment,
        ),
    ];
    for (mutate, expected) in mutations {
        let mut input = request();
        mutate(&mut input);
        assert_eq!(profile.encode(&input), Err(expected));
    }
    assert_eq!(
        profile.teacher_label(&CalibratedDispositionV1::Selected(id("unknown"))),
        Err(E::UnknownTeacherAction)
    );
    assert_eq!(
        profile.teacher_label(&CalibratedDispositionV1::SlowPath(
            SlowPathReasonV1::Unsupported
        )),
        Err(E::UnsupportedTeacherDisposition)
    );
    assert_eq!(
        profile.teacher_label(&CalibratedDispositionV1::Abstained(
            AbstentionReasonV1::NoLegalCandidate
        )),
        Err(E::UnsupportedTeacherDisposition)
    );
}

#[test]
fn calibrated_cell_extreme_utility_bounds_do_not_overflow_or_clip() {
    let mut config = spec();
    config.utility_lower = FixedQ32::from_raw(i64::MIN);
    config.utility_upper = FixedQ32::from_raw(i64::MAX);
    let wide = CalibratedCellActivationProfileV1::new(config).unwrap();
    let mut input = request();
    input.candidates[0].utility = FixedQ32::from_raw(i64::MIN);
    input.candidates[1].utility = FixedQ32::from_raw(i64::MAX);
    let activation = wide.encode(&input).unwrap();
    assert_eq!(
        [activation.values_q24()[4], activation.values_q24()[9]],
        [0, Q]
    );
    input.candidates[0].utility = FixedQ32::ZERO;
    assert_eq!(wide.encode(&input).unwrap().values_q24()[4], Q / 2);
    let narrow = profile();
    assert_eq!(
        narrow.encode(&input),
        Err(CalibratedCellActivationErrorV1::UtilityOutOfRange(1))
    );
    let mut config = spec();
    config.utility_upper = config.utility_lower;
    assert_eq!(
        CalibratedCellActivationProfileV1::new(config),
        Err(CalibratedCellActivationErrorV1::InvalidProfile)
    );
}

#[test]
fn calibrated_cell_real_owner_preserves_adjacent_generation_and_head_semantics() {
    let profile = profile();
    let activation = profile.encode(&request()).unwrap();
    let generation = Generation::new(1).unwrap();
    let mut owner = profile.encoder_owner(generation).unwrap();
    let mut next = profile.encoder_owner(generation.next().unwrap()).unwrap();
    let cells = [id("real-action-head")];
    let before = activation.encode_for_cells(&mut owner, &cells).unwrap();
    let after = activation.encode_for_cells(&mut next, &cells).unwrap();
    assert_eq!(before.feature_vector_q24(), after.feature_vector_q24());
    assert_eq!(before.feature_digest(), after.feature_digest());
    assert_eq!(before.encoder_digest(), after.encoder_digest());
    assert_ne!(before.generation(), after.generation());
    let mut weights = vec![0; 4 * CALIBRATED_CELL_ACTIVATION_WIDTH_V1];
    weights[4] = Q;
    weights[CALIBRATED_CELL_ACTIVATION_WIDTH_V1 + 9] = Q;
    let bias = vec![0, 0, Q / 4, Q / 2];
    let head_digest = canonical_cell_head_digest_v1(
        &cells[0],
        generation,
        owner.encoder_digest(),
        /*input_width*/ 14,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q,
    );
    let head = CellHeadV1::new(
        cells[0].clone(),
        generation,
        owner.encoder_digest(),
        head_digest,
        /*input_width*/ 14,
        /*action_width*/ 2,
        weights,
        bias,
        Q,
    )
    .unwrap();
    let prediction = head.evaluate(&before).unwrap();
    assert_eq!(prediction.action_logits_q24.as_ref(), [Q / 4, 3 * Q / 4]);
    assert_eq!(
        (
            prediction.value_q24,
            prediction.uncertainty_q24,
            prediction.abstain
        ),
        (Q / 4, Q / 2, false)
    );
    assert!(head.evaluate(&after).is_err());
}

#[test]
fn calibrated_cell_profile_changes_cannot_reuse_the_original_owner() {
    let original = profile();
    let activation = original.encode(&request()).unwrap();
    let mutations: [fn(&mut CalibratedCellProfileSpecV1); 4] = [
        |s| s.action_semantics_digest = digest("different-actions"),
        |s| s.score_semantics_digest = digest("different-score-units"),
        |s| s.utility_upper = FixedQ32::from_raw(8 * (1_i64 << 32)),
        |s| s.maximum_in_domain_ood_score = ProbabilityQ32::ONE,
    ];
    for mutate in mutations {
        let mut config = spec();
        mutate(&mut config);
        let changed = CalibratedCellActivationProfileV1::new(config).unwrap();
        assert_ne!(
            original.source_profile_digest(),
            changed.source_profile_digest()
        );
        let mut owner = changed.encoder_owner(Generation::new(1).unwrap()).unwrap();
        assert_eq!(
            activation.encode_for_cells(&mut owner, &[id("head")]),
            Err(CalibratedCellActivationErrorV1::EncoderBinding)
        );
    }
}

#[test]
fn calibrated_cell_lossy_coordinates_do_not_preserve_all_teacher_decisions() {
    use codex_hepta_intuition::decide_calibrated_v2;
    let profile = profile();
    let mut left = request();
    left.risk_class = RiskClass::Low;
    for candidate in &mut left.candidates {
        candidate.legal = true;
        candidate.hard_veto = false;
        candidate.calibrated_confidence = ProbabilityQ32::ONE;
        candidate.ood_score = ProbabilityQ32::ZERO;
    }
    left.candidates[0].utility = FixedQ32::from_raw(0);
    left.candidates[1].utility = FixedQ32::from_raw(1);
    left.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&left.candidates).unwrap();
    let mut right = left.clone();
    right.candidates[0].utility = FixedQ32::from_raw(1);
    right.candidates[1].utility = FixedQ32::from_raw(0);
    right.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&right.candidates).unwrap();
    let left_encoded = profile.encode(&left).unwrap();
    let right_encoded = profile.encode(&right).unwrap();
    assert_eq!(left_encoded.values_q24(), right_encoded.values_q24());
    assert_eq!(left_encoded.input_digest(), right_encoded.input_digest());
    assert_ne!(
        left_encoded.request_digest(),
        right_encoded.request_digest()
    );
    assert_eq!(
        decide_calibrated_v2(left).unwrap().disposition,
        CalibratedDispositionV1::Selected(id("route:b"))
    );
    assert_eq!(
        decide_calibrated_v2(right).unwrap().disposition,
        CalibratedDispositionV1::Selected(id("route:a"))
    );
}

#[path = "calibrated_cell_activation_learning_tests.rs"]
mod learning;
