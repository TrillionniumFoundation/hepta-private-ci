use super::*;
use pretty_assertions::assert_eq;

mod original {
    use super::*;
    include!("../../../../hia/tests/fixtures/neuron_temporal_credit/original_helpers.rs");
    include!("../../../../hia/tests/fixtures/neuron_temporal_credit/original_step.rs");
}

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn row(size: usize, index: usize, value: i64) -> Vec<i64> {
    let mut values = vec![0; size];
    values[index % size] = value;
    values
}

fn fixture(
    dimension: usize,
    modulators: usize,
    group_count: usize,
    count: usize,
) -> (
    Vec<TemporalEligibilityActionV1>,
    Vec<TemporalFeedbackV1>,
    Vec<ParameterGroupMapV1>,
    TemporalCreditContractV1,
) {
    let scope = Digest32::of_bytes(b"temporal-original-scope");
    let model = Digest32::of_bytes(b"temporal-original-model");
    let actions: Vec<_> = (0..count)
        .map(|index| TemporalEligibilityActionV1 {
            action_id: checked(StableId::new(format!("action:{index:04}"))),
            owner_scope_digest: scope,
            model_digest: model,
            source_receipt_digest: Digest32::of_bytes(format!("source:{index}").as_bytes()),
            action_checkpoint_digest: Digest32::of_bytes(format!("checkpoint:{index}").as_bytes()),
            generation: 7,
            sequence: index as u64 + 1,
            split: TemporalSplitV1::Training,
            eligibility_q24: row(
                dimension,
                index,
                if index % 2 == 0 { 4 * Q } else { -4 * Q + 1 },
            ),
        })
        .collect();
    let feedback = actions
        .iter()
        .enumerate()
        .map(|(index, action)| TemporalFeedbackV1 {
            action_id: action.action_id.clone(),
            owner_scope_digest: scope,
            model_digest: model,
            source_receipt_digest: action.source_receipt_digest,
            action_checkpoint_digest: action.action_checkpoint_digest,
            feedback_receipt_digest: Digest32::of_bytes(format!("feedback:{index}").as_bytes()),
            generation: 7,
            available_sequence: action.sequence + (index % 4) as u64,
            split: TemporalSplitV1::Training,
            modulator_q24: (0..modulators)
                .map(|column| [Q, -Q, Q / 2, -Q / 2, 1, -1, 0, Q - 1][(index + column) % 8])
                .collect(),
        })
        .collect();
    let groups = (0..group_count)
        .map(|index| ParameterGroupMapV1 {
            group_id: checked(StableId::new(format!("group:{index:03}"))),
            eligibility_projection_q24: row(dimension, index, Q),
            modulator_projection_q24: row(modulators, index, if index % 2 == 0 { Q } else { -Q }),
        })
        .collect();
    let contract = TemporalCreditContractV1 {
        owner_scope_digest: scope,
        model_digest: model,
        generation: 7,
        cutoff_sequence: count as u64 + 16,
        maximum_feedback_lag: 2,
        decay_q24: Q - 1,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q,
            maximum_group_delta_q24: Q,
            maximum_global_l1_q24: Q,
        },
    };
    (actions, feedback, groups, contract)
}

fn compare(
    actions: &[TemporalEligibilityActionV1],
    feedback: &[TemporalFeedbackV1],
    groups: &[ParameterGroupMapV1],
    contract: TemporalCreditContractV1,
    arm: TemporalCreditArmV1,
) {
    let before = (actions.to_vec(), feedback.to_vec(), groups.to_vec());
    let expected =
        original::accumulate_temporal_credit_q24(actions, feedback, groups, contract, arm);
    let actual = accumulate_temporal_credit_q24(actions, feedback, groups, contract, arm);
    assert_eq!(actual, expected);
    if let Ok(receipt) = actual {
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    }
    assert_eq!(
        accumulate_frozen_temporal_credit_q24(actions, feedback, groups, contract, arm),
        original::accumulate_frozen_temporal_credit_q24(actions, feedback, groups, contract, arm)
    );
    assert_eq!(
        before,
        (actions.to_vec(), feedback.to_vec(), groups.to_vec())
    );
}

fn arms() -> [TemporalCreditArmV1; 4] {
    [
        TemporalCreditArmV1::Routed,
        TemporalCreditArmV1::Shuffled,
        TemporalCreditArmV1::Scalar,
        TemporalCreditArmV1::NoEligibility,
    ]
}

#[test]
fn original_complete_receipts_and_frozen_digests_match_all_four_arms() {
    for seed in 0..137 {
        let (mut actions, mut feedback, mut groups, mut contract) =
            fixture(1 + seed % 31, 1 + seed % 8, 2 + seed % 17, 1 + seed % 13);
        contract.decay_q24 = [0, 1, Q / 2, Q - 1, Q][seed % 5];
        contract.trust_region.learning_rate_q24 = [0, 1, Q / 2, Q - 1, Q][(seed + 2) % 5];
        contract.trust_region.maximum_group_delta_q24 = [1, Q / 2, Q, 4 * Q][seed % 4];
        contract.trust_region.maximum_global_l1_q24 = [1, Q / 4, Q, 4 * Q][seed % 4];
        if seed % 5 == 0 {
            feedback[0].available_sequence = contract.cutoff_sequence + 1;
        }
        actions.reverse();
        feedback.reverse();
        groups.reverse();
        for arm in arms() {
            compare(&actions, &feedback, &groups, contract, arm);
        }
    }
}

#[test]
fn original_independent_rounding_stages_and_signed_scalar_division_match() {
    for sign in [-1, 1] {
        for value in [1, 3, 5, Q - 1, Q + 1, 4 * Q - 1] {
            for learning in [1, Q / 2, Q - 1, Q] {
                let (mut actions, mut feedback, mut groups, mut contract) = fixture(1, 1, 3, 1);
                actions[0].eligibility_q24[0] = sign * value;
                feedback[0].modulator_q24[0] = Q / 2;
                feedback[0].available_sequence = 2;
                groups[0].eligibility_projection_q24[0] = Q / 2;
                groups[1].modulator_projection_q24[0] = Q - 1;
                contract.decay_q24 = Q / 2;
                contract.trust_region.learning_rate_q24 = learning;
                contract.trust_region.maximum_group_delta_q24 = 1;
                contract.trust_region.maximum_global_l1_q24 = 1;
                for arm in arms() {
                    compare(&actions, &feedback, &groups, contract, arm);
                }
            }
        }
    }
}

#[test]
fn original_binary_decay_order_matches_full_temporal_u64_lag_range() {
    for lag in [
        0,
        1,
        2,
        3,
        31,
        63,
        64,
        255,
        1023,
        1 << 31,
        1 << 32,
        1 << 63,
        u64::MAX - 1,
    ] {
        for decay in [0, 1, Q / 2, Q - 1, Q] {
            let (actions, mut feedback, groups, mut contract) = fixture(1, 2, 2, 1);
            feedback[0].available_sequence = lag + 1;
            contract.cutoff_sequence = u64::MAX;
            contract.maximum_feedback_lag = u64::MAX;
            contract.decay_q24 = decay;
            for arm in arms() {
                compare(&actions, &feedback, &groups, contract, arm);
            }
        }
    }
}

#[test]
fn original_maximum_history_dimensions_and_groups_remain_accepted_together() {
    let (actions, feedback, groups, mut contract) = fixture(
        MAX_ELIGIBILITY_DIMENSION,
        MAX_MODULATORS,
        MAX_GROUPS,
        MAX_HISTORY,
    );
    contract.maximum_feedback_lag = u64::MAX;
    let expected = checked(original::accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    let actual = checked(accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    assert_eq!(actual, expected);
    assert_eq!(actual.matched_feedback_count, MAX_HISTORY as u32);
    assert_eq!(actual.group_deltas.len(), MAX_GROUPS);
}

#[test]
fn original_invalid_inputs_keep_mixed_error_precedence() {
    for case in 0..43 {
        let (mut actions, mut feedback, mut groups, mut contract) = fixture(2, 2, 2, 3);
        match case {
            0 => {
                contract.owner_scope_digest = Digest32::ZERO;
                actions.clear();
            }
            1 => {
                contract.model_digest = Digest32::ZERO;
                contract.trust_region.learning_rate_q24 = -1;
            }
            2 => {
                contract.generation = 0;
                groups.clear();
            }
            3 => {
                contract.cutoff_sequence = 0;
                actions[0].sequence = 0;
            }
            4 => {
                contract.decay_q24 = -1;
                actions[0].eligibility_q24.clear();
            }
            5 => {
                actions.clear();
                contract.trust_region.maximum_group_delta_q24 = 0;
            }
            6 => {
                actions = vec![actions[0].clone(); MAX_HISTORY + 1];
            }
            7 => {
                feedback = vec![feedback[0].clone(); MAX_HISTORY + 1];
            }
            8 => {
                groups.clear();
            }
            9 => {
                groups = vec![groups[0].clone(); MAX_GROUPS + 1];
            }
            10 => {
                contract.trust_region.learning_rate_q24 = -1;
                actions[0].eligibility_q24.clear();
            }
            11 => {
                actions[0].eligibility_q24.clear();
                groups[0].modulator_projection_q24.clear();
            }
            12 => {
                groups[0].modulator_projection_q24 = vec![0; MAX_MODULATORS + 1];
                actions[0].sequence = 0;
            }
            13 => {
                actions[0].sequence = 0;
                actions[0].model_digest = Digest32::ZERO;
            }
            14 => {
                actions[0].eligibility_q24[0] = i64::MIN;
                actions[0].split = TemporalSplitV1::FrozenEvaluation;
            }
            15 => {
                actions[0].eligibility_q24 = vec![4 * Q, 1];
            }
            16 => {
                actions[1].eligibility_q24 = vec![0];
                actions[1].generation = 0;
            }
            17 => {
                actions[0].source_receipt_digest = Digest32::ZERO;
                actions[0].sequence = u64::MAX;
            }
            18 => {
                actions[0].action_checkpoint_digest = Digest32::ZERO;
            }
            19 => {
                actions[0].model_digest = Digest32::ZERO;
                actions[0].split = TemporalSplitV1::FrozenEvaluation;
            }
            20 => {
                actions[0].split = TemporalSplitV1::FrozenEvaluation;
                actions[0].sequence = u64::MAX;
            }
            21 => {
                actions[1].action_id = actions[0].action_id.clone();
                actions[1].sequence = u64::MAX;
            }
            22 => {
                actions[1].action_id = actions[0].action_id.clone();
            }
            23 => {
                groups[1].group_id = groups[0].group_id.clone();
                groups[1].eligibility_projection_q24.clear();
            }
            24 => {
                groups[0].eligibility_projection_q24.clear();
                groups[1].group_id = groups[0].group_id.clone();
            }
            25 => {
                groups[0].eligibility_projection_q24 = vec![Q, 1];
                groups[0].modulator_projection_q24.clear();
            }
            26 => {
                groups[0].modulator_projection_q24[0] = i64::MIN;
            }
            27 => {
                feedback[0].feedback_receipt_digest = Digest32::ZERO;
                feedback[0].action_id = checked(StableId::new("unknown"));
            }
            28 => {
                feedback[0].modulator_q24[0] = i64::MIN;
                feedback[0].owner_scope_digest = Digest32::ZERO;
            }
            29 => {
                feedback[0].modulator_q24.clear();
            }
            30 => {
                feedback[1].feedback_receipt_digest = feedback[0].feedback_receipt_digest;
                feedback[1].model_digest = Digest32::ZERO;
            }
            31 => {
                feedback[1].action_id = feedback[0].action_id.clone();
            }
            32 => {
                feedback[0].action_id = checked(StableId::new("unknown"));
                feedback[0].model_digest = Digest32::ZERO;
            }
            33 => {
                feedback[0].owner_scope_digest = Digest32::ZERO;
                feedback[0].source_receipt_digest = Digest32::ZERO;
            }
            34 => {
                feedback[0].generation = u64::MAX;
            }
            35 => {
                feedback[0].source_receipt_digest = Digest32::ZERO;
                feedback[0].split = TemporalSplitV1::FrozenEvaluation;
            }
            36 => {
                feedback[0].action_checkpoint_digest = Digest32::ZERO;
            }
            37 => {
                feedback[0].split = TemporalSplitV1::FrozenEvaluation;
                feedback[0].available_sequence = 0;
            }
            38 => {
                feedback[0].available_sequence = 0;
            }
            39 => {
                feedback[0].available_sequence = contract.cutoff_sequence + 1;
                actions.clear();
            }
            40 => {
                feedback[0].available_sequence = contract.cutoff_sequence + 1;
                feedback[0].modulator_q24.clear();
            }
            41 => {
                groups.truncate(1);
            }
            42 => {
                contract.trust_region.maximum_global_l1_q24 = 4 * Q + 1;
            }
            _ => unreachable!(),
        }
        for arm in arms() {
            compare(&actions, &feedback, &groups, contract, arm);
        }
    }
}

#[test]
fn frozen_future_feedback_precheck_still_precedes_invalid_contract_and_payload() {
    let (mut actions, mut feedback, groups, contract) = fixture(1, 1, 2, 1);
    feedback[0].available_sequence = contract.cutoff_sequence + 1;
    feedback[0].modulator_q24.clear();
    actions.clear();
    assert_eq!(
        accumulate_frozen_temporal_credit_q24(
            &actions,
            &feedback,
            &groups,
            contract,
            TemporalCreditArmV1::Routed
        ),
        Err(TemporalCreditError::FutureFeedback)
    );
    compare(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    );
}

#[test]
fn original_empty_expired_and_future_feedback_keep_visibility_counts_and_causal_cut() {
    let (actions, mut feedback, groups, mut contract) = fixture(2, 2, 3, 3);
    for arm in arms() {
        compare(&actions, &[], &groups, contract, arm);
    }
    contract.maximum_feedback_lag = 0;
    feedback[0].available_sequence = actions[0].sequence + 1;
    feedback[1].available_sequence = contract.cutoff_sequence + 1;
    let first = checked(accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    compare(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    );
    feedback[1].modulator_q24.reverse();
    feedback[1].feedback_receipt_digest = Digest32::of_bytes(b"other-future-receipt");
    let second = checked(accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    compare(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    );
    assert_eq!(first.causal_training_digest, second.causal_training_digest);
    assert_ne!(first.transcript_digest, second.transcript_digest);
    assert_eq!(first.unobserved_action_count, 1);
    assert_eq!(first.expired_feedback_count, 2);
}

#[test]
fn original_canonical_action_feedback_and_group_order_is_unchanged() {
    let (mut actions, mut feedback, mut groups, contract) = fixture(3, 3, 5, 7);
    let before = checked(accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Shuffled,
    ));
    actions.reverse();
    feedback.rotate_left(3);
    groups.reverse();
    let after = checked(accumulate_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Shuffled,
    ));
    assert_eq!(before, after);
    compare(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Shuffled,
    );
}
