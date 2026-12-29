use super::*;
use pretty_assertions::assert_eq;

#[test]
fn f01_zero_embedding_preserves_actual_integer_outputs_and_row_stride() {
    let _scope = TraceScope::begin("F01");
    let anchor = artifact(
        /*shape*/ (2, 2, 2),
        &[-2048, 4096, 4096, -4096, -2, 3],
        &[-7, 5, 2, -3, 1, -2],
    );
    let state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    let before = state.clone();
    let expanded = state
        .expand_features(
            &anchor,
            &request(
                &state,
                &anchor,
                &[4096, -4096, 2048, 2048, -1, 4096],
                /*additional*/ 2,
            ),
        )
        .unwrap();
    let next = MemoryCellArtifactV1::from_bytes(&expanded.padded_active_artifact).unwrap();
    assert_eq!(
        next.weights[..12],
        [
            -2048, 4096, 4096, -4096, 4096, -4096, 2048, 2048, -2, 3, -1, 4096
        ]
    );
    assert_eq!(head(&next), [-7, 5, 2, -3, 0, 0, 0, 0, 1, -2]);
    let inputs = [
        [-4096, -4096],
        [-4096, 4096],
        [0, 0],
        [4096, -4096],
        [4096, 4096],
        [-1, 1],
        [1, -1],
        [2047, -2048],
    ];
    let mut observed = Vec::new();
    for input in inputs {
        let old = anchor.predict_q12(&input).unwrap();
        let new = next.predict_q12(&input).unwrap();
        assert_eq!(old, new);
        observed.push(
            serde_json::json!({"input_q12":input,"bits":new.value,"logits_q24":new.logits_q24}),
        );
    }
    assert_eq!(
        anchor.head_edit_bound(&next),
        Err(MemoryCellHeadEditErrorV1::DimensionsDiffer)
    );
    assert_eq!(expanded.receipt.initial_raw_logit_delta_bound_q24, [0, 0]);
    assert_eq!(expanded.receipt.added_parameter_words, 10);
    assert_eq!(expanded.receipt.expanded.revision, 1);
    assert_non_authorizing(&expanded.receipt);
    unchanged(&state, &before);
    emit(
        "F01",
        serde_json::json!({"observed":observed,"old_hidden":2,"new_hidden":4,
        "added_parameter_words":10,"source_unchanged":true,"port_or_cell_calls":0}),
    );
}

#[test]
fn f02_complementary_feature_changes_real_predictions_through_original_quantizer() {
    let _scope = TraceScope::begin("F02");
    let (anchor, state) = symmetric_state(/*first*/ 0);
    let before = state.clone();
    let expanded = state
        .expand_features(
            &anchor,
            &request(&state, &anchor, &[Q as i16, 0], /*additional*/ 1),
        )
        .unwrap();
    let active = MemoryCellArtifactV1::from_bytes(&expanded.padded_active_artifact).unwrap();
    let proposal = expanded
        .state
        .propose(
            &active,
            &proposal_request(
                &expanded.state,
                &active,
                MemoryCellEditGoalV1::PreserveLogits,
            ),
        )
        .unwrap();
    let MemoryCellRidgeProposalV1::Candidate {
        artifact: bytes,
        receipt,
    } = proposal
    else {
        panic!("actual changed candidate required");
    };
    let candidate = MemoryCellArtifactV1::from_bytes(&bytes).unwrap();
    assert_eq!(head(&candidate), [0, 3, 0]);
    assert_eq!(receipt.anchor_objective.total, 32 * i128::from(Q * Q));
    assert_eq!(receipt.candidate_objective.data, 2 * i128::from(Q * Q));
    assert_eq!(receipt.candidate_objective.anchor, 9 * i128::from(Q * Q));
    assert_eq!(receipt.candidate_objective.total, 11 * i128::from(Q * Q));
    let mut observations = Vec::new();
    for (input, logit, bits) in [(Q as i16, 3 * Q, 1_u32), (-(Q as i16), -3 * Q, 0_u32)] {
        let old = anchor.predict_q12(&[input]).unwrap();
        let new = candidate.predict_q12(&[input]).unwrap();
        assert_eq!(old.logits_q24, [0]);
        assert_eq!(new.logits_q24, [logit]);
        assert_eq!(new.value, bits);
        observations.push(serde_json::json!({"input":input,"old_bits":old.value,"new_bits":new.value,"new_logit":logit}));
    }
    unchanged(&state, &before);
    emit(
        "F02",
        serde_json::json!({"observed":observations,"candidate_head_words":head(&candidate),
        "candidate_data_q2":2,"candidate_anchor_q2":9,"candidate_total_q2":11,
        "training_rows":2,"held_out_utility_established":false}),
    );
}

#[test]
fn f03_duplicate_feature_gain_is_regularization_sharing_without_new_span() {
    let _scope = TraceScope::begin("F03");
    let (anchor, state) = symmetric_state(Q as i16);
    let old_proposal = state
        .propose(
            &anchor,
            &proposal_request(&state, &anchor, MemoryCellEditGoalV1::PreserveLogits),
        )
        .unwrap();
    let MemoryCellRidgeProposalV1::Candidate {
        artifact: old_bytes,
        receipt: old_receipt,
    } = old_proposal
    else {
        panic!("old rounded proposal");
    };
    let old_active = MemoryCellArtifactV1::from_bytes(&old_bytes).unwrap();
    assert_eq!(head(&old_active), [3, 0]);
    assert_eq!(
        old_receipt.candidate_objective.total,
        11 * i128::from(Q * Q)
    );
    let expanded = state
        .expand_features(
            &old_active,
            &request(&state, &old_active, &[Q as i16, 0], /*additional*/ 1),
        )
        .unwrap();
    let active = MemoryCellArtifactV1::from_bytes(&expanded.padded_active_artifact).unwrap();
    let proposal = expanded
        .state
        .propose(
            &active,
            &proposal_request(
                &expanded.state,
                &active,
                MemoryCellEditGoalV1::PreserveLogits,
            ),
        )
        .unwrap();
    let MemoryCellRidgeProposalV1::Candidate {
        artifact: bytes,
        receipt,
    } = proposal
    else {
        panic!("duplicate rounded proposal");
    };
    let candidate = MemoryCellArtifactV1::from_bytes(&bytes).unwrap();
    assert_eq!(head(&candidate), [2, 2, 0]);
    assert_eq!(receipt.candidate_objective.data, 0);
    assert_eq!(receipt.candidate_objective.anchor, 8 * i128::from(Q * Q));
    let same_old_function = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[4, 0]);
    let mut outputs = Vec::new();
    for input in [Q as i16, -(Q as i16)] {
        let new = candidate.predict_q12(&[input]).unwrap();
        assert_eq!(same_old_function.predict_q12(&[input]).unwrap(), new);
        outputs.push(new.logits_q24[0]);
    }
    let alternative = expanded.state.statistics.objective(&[1, 2, 0]).unwrap();
    assert_eq!(alternative, 7 * i128::from(Q * Q));
    emit(
        "F03",
        serde_json::json!({"old_rounded_total_q2":11,"duplicate_rounded_total_q2":8,
        "alternative_integer_total_q2":7,"rounded_proposal_is_integer_optimum":false,
        "same_function_old_head_words":[4,0],"candidate_head_words":head(&candidate),
        "observed_logits":outputs,"new_function_span_established":false}),
    );
}

#[test]
fn f04_fixed_anchor_and_actual_active_head_are_padded_separately() {
    let _scope = TraceScope::begin("F04");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[1, -2]);
    let active = artifact(/*shape*/ (1, 1, 1), &[Q as i16, 0], &[5, 3]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[10 * Q],
            /*weight*/ 1,
        ),
    );
    let before = state.clone();
    let expanded = state
        .expand_features(
            &active,
            &request(&state, &active, &[-(Q as i16), 0], /*additional*/ 1),
        )
        .unwrap();
    let padded_anchor = MemoryCellArtifactV1::from_bytes(&expanded.padded_anchor_artifact).unwrap();
    let padded_active = MemoryCellArtifactV1::from_bytes(&expanded.padded_active_artifact).unwrap();
    assert_eq!(head(&padded_anchor), [1, 0, -2]);
    assert_eq!(head(&padded_active), [5, 0, 3]);
    assert_ne!(padded_anchor.digest(), padded_active.digest());
    assert_eq!(state.statistics.c, expanded.state.statistics.c);
    let old_j = state.statistics.objective(head(&active)).unwrap();
    let new_j = expanded
        .state
        .statistics
        .objective(head(&padded_active))
        .unwrap();
    assert_eq!(old_j, 45 * i128::from(Q * Q));
    assert_eq!(old_j, new_j);
    for input in [0, Q as i16, -(Q as i16)] {
        assert_eq!(
            active.predict_q12(&[input]).unwrap(),
            padded_active.predict_q12(&[input]).unwrap()
        );
    }
    unchanged(&state, &before);
    emit(
        "F04",
        serde_json::json!({"anchor_head":[1,0,-2],"active_head":[5,0,3],
        "active_objective_q2":45,"anchor_was_not_reset":true,"source_unchanged":true}),
    );
}

#[test]
fn f11_identical_observed_input_conflicts_survive_deterministic_feature_expansion() {
    let _scope = TraceScope::begin("F11");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[0, 0], &[0, 0]);
    let mut state = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut state,
        row(
            /*identity*/ 1,
            &[Q as i16],
            &[4 * Q],
            /*weight*/ 1,
        ),
    );
    observe(
        &mut state,
        row(
            /*identity*/ 2,
            &[Q as i16],
            &[8 * Q],
            /*weight*/ 1,
        ),
    );
    let expanded = state
        .expand_features(
            &anchor,
            &request(&state, &anchor, &[Q as i16, 0], /*additional*/ 1),
        )
        .unwrap();
    let active = MemoryCellArtifactV1::from_bytes(&expanded.padded_active_artifact).unwrap();
    let proposal = expanded
        .state
        .propose(
            &active,
            &proposal_request(
                &expanded.state,
                &active,
                MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![2 * Q]),
            ),
        )
        .unwrap();
    let MemoryCellRidgeProposalV1::Candidate {
        artifact: bytes,
        receipt,
    } = proposal
    else {
        panic!("actual rounded proposal");
    };
    let candidate = MemoryCellArtifactV1::from_bytes(&bytes).unwrap();
    assert_eq!(head(&candidate), [0, 2, 2]);
    let one = candidate.predict_q12(&[Q as i16]).unwrap();
    let two = candidate.predict_q12(&[Q as i16]).unwrap();
    assert_eq!(one, two);
    assert_eq!(one.logits_q24, [4 * Q]);
    let prediction = i128::from(one.logits_q24[0]);
    let q = i128::from(Q);
    let data = (prediction - 4 * q).pow(2) + (prediction - 8 * q).pow(2);
    assert_eq!(data, 2 * (prediction - 6 * q).pow(2) + 8 * q * q);
    assert_eq!(receipt.candidate_objective.data, data);
    assert_eq!(receipt.candidate_objective.total, 24 * q * q);
    // A separately labelled representable head attains the data-only floor;
    // it is not the regularized proposal returned by the actual solver.
    let data_floor = artifact(/*shape*/ (1, 2, 1), &[0, Q as i16, 0, 0], &[0, 3, 3]);
    let floor_one = data_floor.predict_q12(&[Q as i16]).unwrap();
    let floor_two = data_floor.predict_q12(&[Q as i16]).unwrap();
    assert_eq!(floor_one, floor_two);
    assert_eq!(floor_one.logits_q24, [6 * Q]);
    assert_eq!(
        (i128::from(floor_one.logits_q24[0]) - 4 * q).pow(2)
            + (i128::from(floor_two.logits_q24[0]) - 8 * q).pow(2),
        8 * q * q
    );
    emit(
        "F11",
        serde_json::json!({"targets_q12_multiple":[4,8],"actual_prediction_q24":one.logits_q24[0],
        "actual_regularized_total_raw":receipt.candidate_objective.total.to_string(),
        "actual_data_raw":data.to_string(),"attained_data_only_floor_raw":(8*q*q).to_string(),
        "weights":[1,1],"deterministic_features_resolve_conflict":false}),
    );
}

#[test]
fn f12_equal_old_aggregates_do_not_determine_new_feature_cross_moments() {
    let _scope = TraceScope::begin("F12");
    let anchor = artifact(/*shape*/ (1, 1, 1), &[0, 0], &[0, 0]);
    let mut positive = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    let mut negative = MemoryCellRidgeStateV1::new(&anchor, epoch(/*capacity*/ 8)).unwrap();
    observe(
        &mut positive,
        row(/*identity*/ 1, &[Q as i16], &[Q], /*weight*/ 1),
    );
    observe(
        &mut negative,
        row(/*identity*/ 1, &[-(Q as i16)], &[Q], /*weight*/ 1),
    );
    assert_eq!(positive.statistics, negative.statistics);
    let positive_expanded = positive
        .expand_features(
            &anchor,
            &request(&positive, &anchor, &[Q as i16, 0], /*additional*/ 1),
        )
        .unwrap()
        .state;
    let negative_expanded = negative
        .expand_features(
            &anchor,
            &request(&negative, &anchor, &[Q as i16, 0], /*additional*/ 1),
        )
        .unwrap()
        .state;
    let q2 = i128::from(Q * Q);
    assert_eq!(positive_expanded.statistics.at(1, 2), q2);
    assert_eq!(negative_expanded.statistics.at(1, 2), -q2);
    assert_eq!(positive_expanded.statistics.b[1], q2);
    assert_eq!(negative_expanded.statistics.b[1], -q2);
    assert_eq!(positive_expanded.statistics.at(1, 1), 2 * q2);
    assert_eq!(negative_expanded.statistics.at(1, 1), 2 * q2);
    assert_eq!(
        positive_expanded.statistics.c,
        negative_expanded.statistics.c
    );
    emit(
        "F12",
        serde_json::json!({"old_exact_statistics_equal":true,
        "new_cross_moments_raw":[positive_expanded.statistics.at(1,2).to_string(),
            negative_expanded.statistics.at(1,2).to_string()],
        "new_target_moments_raw":[positive_expanded.statistics.b[1].to_string(),
            negative_expanded.statistics.b[1].to_string()],
        "same_appended_first_layer_columns":[4096,0],"old_aggregates_sufficient":false}),
    );
}
