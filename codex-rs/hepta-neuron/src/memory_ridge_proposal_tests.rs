use super::*;
use pretty_assertions::assert_eq;

#[test]
fn c01_conflicting_soft_labels_produce_actual_integer_candidate_and_next_read() {
    let _trace = TraceScope::begin("C01");
    let (anchor, state) = noisy_state();
    let before = state.clone();
    let proposal = state.propose(&anchor, &request(&state, &anchor)).unwrap();
    let MemoryCellRidgeProposalV1::Candidate { artifact, receipt } = proposal else {
        panic!("expected changed candidate")
    };
    let candidate = MemoryCellArtifactV1::from_bytes(&artifact).unwrap();
    assert_eq!(candidate.weights, vec![Q as i16, 0, 2, 2]);
    let positive = candidate.predict_q12(&[Q as i16]).unwrap();
    let retained = candidate.predict_q12(&[-(Q as i16)]).unwrap();
    assert_eq!(positive.logits_q24, vec![4 * Q]);
    assert_eq!(retained.logits_q24, vec![0]);
    assert_eq!(
        receipt.anchor_objective,
        MemoryCellRidgeObjectiveV1 {
            data: i128::from(80 * Q * Q),
            anchor: 0,
            total: i128::from(80 * Q * Q)
        }
    );
    assert_eq!(
        receipt.candidate_objective,
        MemoryCellRidgeObjectiveV1 {
            data: i128::from(16 * Q * Q),
            anchor: i128::from(8 * Q * Q),
            total: i128::from(24 * Q * Q)
        }
    );
    assert_eq!(receipt.head_bound.raw_logit_delta_bound_q24, vec![4 * Q]);
    assert_eq!(receipt.candidate_digest, candidate.digest);
    assert_eq!(
        receipt.integer_constraints[0].candidate_logits_q24,
        retained.logits_q24
    );
    let mut next = request(&state, &candidate);
    next.active_generation = 2;
    let MemoryCellRidgeProposalV1::NoUpdate(next_receipt) =
        state.propose(&candidate, &next).unwrap()
    else {
        panic!("same solution must retain NoUpdate")
    };
    assert_eq!(next_receipt.active_digest, candidate.digest);
    assert_eq!(next_receipt.active_generation, 2);
    assert_eq!(
        next_receipt.candidate_objective,
        receipt.candidate_objective
    );
    assert_ne!(next_receipt.request_digest, receipt.request_digest);
    unchanged(&state, &before);
    emit(
        "C01",
        serde_json::json!({"candidate":candidate.digest.to_string(),"logits_q24":positive.logits_q24,"preserved_q24":retained.logits_q24,"objective":receipt.candidate_objective.total.to_string(),"anchor_objective":receipt.anchor_objective.total.to_string(),"maximum_relative_residual":receipt.solver.maximum_relative_residual,"factor_wall_ns":receipt.solver.factor_wall_nanos.to_string(),"solve_wall_ns":receipt.solver.solve_wall_nanos.to_string(),"diagnostic_wall_ns":receipt.solver.diagnostic_wall_nanos.to_string(),"prepare_guards_wall_ns":receipt.prepare_guards_wall_nanos.to_string(),"finalize_wall_ns":receipt.finalize_wall_nanos.to_string(),"objective_wall_ns":receipt.objective_wall_nanos.to_string(),"total_wall_ns":receipt.total_wall_nanos.to_string(),"next_declared_generation":next_receipt.active_generation,"next_result":"NoUpdate"}),
    );
}

#[test]
fn c08_active_model_and_all_feature_bindings_are_checked_before_a_proposal() {
    let _trace = TraceScope::begin("C08");
    let (anchor, state) = noisy_state();
    let before = state.clone();
    let changed_feature = artifact(Feature::Zero, &[0, 0]);
    assert_eq!(
        state.propose(&changed_feature, &request(&state, &changed_feature)),
        Err(MemoryCellRidgeProposalErrorV1::FeatureMap(
            super::super::super::MemoryCellHeadEditErrorV1::FeatureMapChanged
        ))
    );
    for index in 0..4 {
        let mut invalid = request(&state, &anchor);
        match index {
            0 => invalid.expected_active_digest = digest(b"wrong-active"),
            1 => invalid.active_generation = 0,
            2 => invalid.hard_guards.encoder_digest = digest(b"different-encoder"),
            _ => invalid.hard_guards.objective_digest = digest(b"different-objective"),
        }
        let expected = if index == 0 {
            MemoryCellRidgeProposalErrorV1::ActiveBinding
        } else {
            MemoryCellRidgeProposalErrorV1::InvalidRequest
        };
        assert_eq!(state.propose(&anchor, &invalid), Err(expected));
    }
    unchanged(&state, &before);
    emit(
        "C08",
        serde_json::json!({"preserved_revision":state.revision,"active_digest":anchor.digest.to_string()}),
    );
}

#[test]
fn c09_soft_fit_does_not_override_original_hard_quality_and_movement_gates() {
    let _trace = TraceScope::begin("C09");
    let (anchor, state) = noisy_state();
    let before = state.clone();
    let mut preserve = request(&state, &anchor);
    preserve.hard_guards.constraints[0].input_q12[0] = Q as i16;
    assert_eq!(
        state.propose(&anchor, &preserve),
        Err(MemoryCellRidgeProposalErrorV1::Integer(
            MemoryCellWeightEditErrorV1::IntegerResidual
        ))
    );
    let mut drift = request(&state, &anchor);
    drift.hard_guards.maximum_raw_logit_delta_q24 = 0;
    assert_eq!(
        state.propose(&anchor, &drift),
        Err(MemoryCellRidgeProposalErrorV1::Integer(
            MemoryCellWeightEditErrorV1::DriftBudget
        ))
    );
    let mut trust = request(&state, &anchor);
    trust.hard_guards.maximum_delta_l2 = 0.0;
    assert_eq!(
        state.propose(&anchor, &trust),
        Err(MemoryCellRidgeProposalErrorV1::FloatTrustRegion)
    );
    unchanged(&state, &before);
    emit(
        "C09",
        serde_json::json!({"verified_refusals":["IntegerResidual","DriftBudget","FloatTrustRegion"],"preserved_revision":state.revision}),
    );
}

#[test]
fn c10_quantized_movement_and_half_word_tie_do_not_inherit_float_quality() {
    let _trace = TraceScope::begin("C10");
    let anchor = artifact(Feature::Zero, &[0, 0]);
    let mut config = epoch();
    config.lambda_raw = (3 * Q * Q) as u64;
    for target in [3 * Q, 2 * Q] {
        let mut state = MemoryCellRidgeStateV1::new(&anchor, config.clone()).unwrap();
        observe(&mut state, row(/*identity*/ 1, /*input*/ 0, &[target])).unwrap();
        let before = state.clone();
        let mut hard = request(&state, &anchor);
        hard.hard_guards.constraints[0] = MemoryCellEditConstraintV1 {
            input_q12: vec![0],
            goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![Q]),
        };
        if target == 3 * Q {
            hard.hard_guards.maximum_delta_l2 = (7.0 / 8.0) / Q as f64;
            assert_eq!(
                state.propose(&anchor, &hard),
                Err(MemoryCellRidgeProposalErrorV1::Integer(
                    MemoryCellWeightEditErrorV1::QuantizedTrustRegion
                ))
            );
        } else {
            assert_eq!(
                state.propose(&anchor, &hard),
                Err(MemoryCellRidgeProposalErrorV1::ObjectiveNotImproved)
            );
        }
        unchanged(&state, &before);
    }
    emit(
        "C10",
        serde_json::json!({"verified_refusals":["QuantizedTrustRegion","ObjectiveNotImproved"]}),
    );
}

#[test]
fn c11_valid_soft_target_can_exceed_representable_artifact_range() {
    let _trace = TraceScope::begin("C11");
    let anchor = artifact(Feature::Zero, &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    observe(&mut state, row(/*identity*/ 1, /*input*/ 0, &[1_i64 << 38])).unwrap();
    let before = state.clone();
    let mut hard = request(&state, &anchor);
    hard.hard_guards.maximum_delta_l2 = 1e6;
    hard.hard_guards.constraints[0] = MemoryCellEditConstraintV1 {
        input_q12: vec![0],
        goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![0]),
    };
    assert_eq!(
        state.propose(&anchor, &hard),
        Err(MemoryCellRidgeProposalErrorV1::Integer(
            MemoryCellWeightEditErrorV1::QuantizationRange
        ))
    );
    unchanged(&state, &before);
    emit(
        "C11",
        serde_json::json!({"admitted_target":1_i64 << 38,"verified_refusal":"QuantizationRange","preserved_revision":state.revision}),
    );
}

#[test]
fn c12_no_update_and_explicit_private_faults_keep_original_state() {
    let _trace = TraceScope::begin("C12");
    let anchor = artifact(Feature::Identity, &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap();
    for index in 0..2 {
        if index == 1 {
            let mut value = row(/*identity*/ 1, /*input*/ 0, &[Q]);
            value.weight = 0;
            observe(&mut state, value).unwrap();
        }
        let before = state.clone();
        assert!(matches!(
            state.propose(&anchor, &request(&state, &anchor)),
            Ok(MemoryCellRidgeProposalV1::NoUpdate(_))
        ));
        unchanged(&state, &before);
    }
    let mut broken = state.clone();
    broken.statistics.b.pop();
    assert!(matches!(
        broken.solve(),
        Err(MemoryCellRidgeSolveErrorV1::Statistics(
            MemoryCellRidgeErrorV1::InvalidStatistics
        ))
    ));
    let mut broken = state.clone();
    broken.statistics.s[0] = 0;
    assert!(matches!(
        broken.solve(),
        Err(MemoryCellRidgeSolveErrorV1::NonPositivePivot)
    ));
    let mut broken = state.clone();
    broken.statistics.c = i128::MAX;
    let before = broken.clone();
    assert_eq!(
        observe(&mut broken, row(/*identity*/ 2, /*input*/ 0, &[Q])),
        Err(MemoryCellRidgeErrorV1::ArithmeticOverflow)
    );
    unchanged(&broken, &before);
    emit(
        "C12",
        serde_json::json!({"no_update_count":2,"private_faults":["InvalidStatistics","NonPositivePivot","ArithmeticOverflow"],"private_faults_are_not_public_ingress":true}),
    );
}
