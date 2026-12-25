use super::super::*;
use super::*;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;

// The unchanged shared oracle contains public temporal wrappers in addition to
// the shared engine used here. Their bytes stay frozen even when not called here.
#[allow(dead_code)]
mod original {
    use super::*;
    include!("../../../../hia/tests/fixtures/neuron_temporal_credit/original_helpers.rs");
    include!("../../../../hia/tests/fixtures/neuron_temporal_credit/original_step.rs");
    include!("../../../../hia/tests/fixtures/neuron_real_time_credit/original_functions.rs");
}

pub(super) fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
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

pub(super) fn fixture(
    dimension: usize,
    modulators: usize,
    group_count: usize,
    count: usize,
) -> (
    RealTimeCreditContractV1,
    Vec<RealTimeActionV1>,
    Vec<RealTimeFeedbackV1>,
    Vec<ParameterGroupMapV1>,
) {
    let owner = Digest32::of_bytes(b"real-time-original-owner");
    let model = Digest32::of_bytes(b"real-time-original-model");
    let identity = RealTimeClockIdentityV1 {
        owner_scope_digest: owner,
        clock_domain_digest: Digest32::of_bytes(b"clock"),
        boot_digest: Digest32::of_bytes(b"boot"),
    };
    let groups: Vec<_> = (0..group_count)
        .map(|index| ParameterGroupMapV1 {
            group_id: checked(StableId::new(format!("group:{index:03}"))),
            eligibility_projection_q24: row(dimension, index, Q),
            modulator_projection_q24: row(modulators, index, if index % 2 == 0 { Q } else { -Q }),
        })
        .collect();
    let map = group_map_digest(&groups.iter().collect::<Vec<_>>());
    let actions: Vec<_> = (0..count)
        .map(|index| RealTimeActionV1 {
            clock: identity,
            action_us: index as u64 * 3,
            group_map_digest: map,
            action: TemporalEligibilityActionV1 {
                action_id: checked(StableId::new(format!("action:{index:04}"))),
                owner_scope_digest: owner,
                model_digest: model,
                source_receipt_digest: Digest32::of_bytes(format!("source:{index}").as_bytes()),
                action_checkpoint_digest: Digest32::of_bytes(
                    format!("checkpoint:{index}").as_bytes(),
                ),
                generation: 9,
                sequence: index as u64 + 1,
                split: TemporalSplitV1::Training,
                eligibility_q24: row(
                    dimension,
                    index,
                    if index % 2 == 0 { 4 * Q } else { -4 * Q + 1 },
                ),
            },
        })
        .collect();
    let feedback = actions
        .iter()
        .enumerate()
        .map(|(index, action)| RealTimeFeedbackV1 {
            clock: identity,
            action_us: action.action_us,
            outcome_us: action.action_us,
            available_us: action.action_us + (index % 7) as u64,
            group_map_digest: map,
            feedback: TemporalFeedbackV1 {
                action_id: action.action.action_id.clone(),
                owner_scope_digest: owner,
                model_digest: model,
                source_receipt_digest: action.action.source_receipt_digest,
                action_checkpoint_digest: action.action.action_checkpoint_digest,
                feedback_receipt_digest: Digest32::of_bytes(format!("feedback:{index}").as_bytes()),
                generation: 9,
                available_sequence: action.action.sequence + 3,
                split: TemporalSplitV1::Training,
                modulator_q24: (0..modulators)
                    .map(|column| [Q, -Q, Q / 2, -Q / 2, 1, -1, 0, Q - 1][(index + column) % 8])
                    .collect(),
            },
        })
        .collect();
    let contract = RealTimeCreditContractV1 {
        clocks: RealTimeClocksV1 {
            identity,
            reward_discount_tau_us: 100,
            state_response_tau_us: 200,
            parameter_update_interval_us: 3,
            eligibility_tau_us: 400,
        },
        model_digest: model,
        generation: 9,
        cutoff_us: count as u64 * 3 + 16,
        maximum_feedback_lag_us: 3,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q,
            maximum_group_delta_q24: Q,
            maximum_global_l1_q24: Q,
        },
    };
    (contract, actions, feedback, groups)
}

fn compare(
    contract: RealTimeCreditContractV1,
    actions: &[RealTimeActionV1],
    feedback: &[RealTimeFeedbackV1],
    groups: &[ParameterGroupMapV1],
    arm: TemporalCreditArmV1,
) -> Result<FrozenRealTimeCreditV1, Error> {
    let before = (actions.to_vec(), feedback.to_vec(), groups.to_vec());
    let expected =
        original::accumulate_frozen_real_time_credit_q24(actions, feedback, groups, contract, arm);
    let actual = accumulate_frozen_real_time_credit_q24(actions, feedback, groups, contract, arm);
    assert_eq!(actual, expected);
    assert_eq!(
        before,
        (actions.to_vec(), feedback.to_vec(), groups.to_vec())
    );
    if let Ok(value) = &actual {
        assert_eq!(value.authority, AuthorityPosture::DENY_ALL);
    }
    actual
}

#[test]
fn full_integer_clock_reward_and_response_match_frozen_original() {
    let (contract, _, _, _) = fixture(1, 1, 2, 1);
    let mut clocks = contract.clocks;
    let values = [
        i64::MIN,
        i64::MIN + 1,
        i64::MIN + 2,
        -Q - 1,
        -3,
        -1,
        0,
        1,
        3,
        Q + 1,
        i64::MAX - 2,
        i64::MAX - 1,
        i64::MAX,
    ];
    let mut durations = vec![
        1,
        2,
        3,
        100,
        1_000_000,
        u64::MAX / 2,
        u64::MAX - 1,
        u64::MAX,
    ];
    for bit in 1..64 {
        durations.extend([(1_u64 << bit) - 1, 1_u64 << bit, (1_u64 << bit) + 1]);
    }
    for tau in durations {
        clocks.reward_discount_tau_us = tau;
        clocks.state_response_tau_us = tau;
        clocks.parameter_update_interval_us = tau;
        for elapsed in [0, 1, tau / 2, tau - 1, tau, tau.saturating_add(1), u64::MAX] {
            assert_eq!(
                real_time_decay_q24(elapsed, tau),
                original::real_time_decay_q24(elapsed, tau)
            );
            assert_eq!(
                update_time_due(clocks, 0, elapsed),
                original::update_time_due(clocks, 0, elapsed)
            );
            for (index, reward) in values.into_iter().enumerate() {
                assert_eq!(
                    discount_reward_q24(clocks, reward, 0, elapsed),
                    original::discount_reward_q24(clocks, reward, 0, elapsed)
                );
                let observed = values[(index * 7 + 3) % values.len()];
                assert_eq!(
                    respond_state_q24(clocks, reward, observed, elapsed),
                    original::respond_state_q24(clocks, reward, observed, elapsed)
                );
            }
        }
    }
}

#[test]
fn original_clock_validation_precedes_backwards_time_and_all_scalar_work() {
    let (contract, _, _, _) = fixture(1, 1, 2, 1);
    for index in 0..7 {
        let mut clocks = contract.clocks;
        match index {
            0 => clocks.identity.owner_scope_digest = Digest32::ZERO,
            1 => clocks.identity.clock_domain_digest = Digest32::ZERO,
            2 => clocks.identity.boot_digest = Digest32::ZERO,
            3 => clocks.reward_discount_tau_us = 0,
            4 => clocks.state_response_tau_us = 0,
            5 => clocks.parameter_update_interval_us = 0,
            6 => clocks.eligibility_tau_us = 0,
            _ => unreachable!(),
        }
        assert_eq!(
            discount_reward_q24(clocks, i64::MIN, u64::MAX, 0),
            original::discount_reward_q24(clocks, i64::MIN, u64::MAX, 0)
        );
        assert_eq!(
            discount_reward_q24(clocks, i64::MIN, u64::MAX, 0),
            Err(Error::InvalidContract)
        );
        assert_eq!(
            respond_state_q24(clocks, i64::MIN, i64::MAX, u64::MAX),
            Err(Error::InvalidContract)
        );
        assert_eq!(
            update_time_due(clocks, u64::MAX, 0),
            Err(Error::InvalidContract)
        );
    }
    assert_eq!(
        real_time_decay_q24(u64::MAX, 0),
        original::real_time_decay_q24(u64::MAX, 0)
    );
    assert_eq!(
        discount_reward_q24(contract.clocks, i64::MIN, u64::MAX, 0),
        Err(Error::FeedbackBeforeAction)
    );
    assert_eq!(
        update_time_due(contract.clocks, u64::MAX, 0),
        Err(Error::FeedbackBeforeAction)
    );
}

#[test]
fn real_time_four_arms_order_and_each_projection_match_original() {
    for (dimension, modulators, count, groups) in [(1, 1, 1, 2), (3, 2, 17, 3), (8, 8, 41, 9)] {
        let (mut contract, mut actions, mut feedback, mut map) =
            fixture(dimension, modulators, groups, count);
        for tau in [1, 2, 400, u64::MAX] {
            contract.clocks.eligibility_tau_us = tau;
            for arm in [
                TemporalCreditArmV1::Routed,
                TemporalCreditArmV1::Shuffled,
                TemporalCreditArmV1::Scalar,
                TemporalCreditArmV1::NoEligibility,
            ] {
                let baseline = checked(compare(contract, &actions, &feedback, &map, arm));
                actions.reverse();
                feedback.reverse();
                map.reverse();
                let reordered = checked(compare(contract, &actions, &feedback, &map, arm));
                assert_eq!(reordered, baseline);
            }
        }
        contract.trust_region.maximum_group_delta_q24 = 1;
        contract.trust_region.maximum_global_l1_q24 = 1;
        contract.maximum_feedback_lag_us = u64::MAX;
        checked(compare(
            contract,
            &actions,
            &feedback,
            &map,
            TemporalCreditArmV1::Routed,
        ));
    }
}

#[test]
fn full_original_bounded_history_and_dimensions_route_through_shared_engine() {
    let (mut contract, actions, feedback, groups) = fixture(256, 8, 256, 1024);
    contract.maximum_feedback_lag_us = u64::MAX;
    contract.clocks.eligibility_tau_us = u64::MAX;
    for arm in [
        TemporalCreditArmV1::Routed,
        TemporalCreditArmV1::Shuffled,
        TemporalCreditArmV1::Scalar,
        TemporalCreditArmV1::NoEligibility,
    ] {
        let value = checked(compare(contract, &actions, &feedback, &groups, arm));
        assert_eq!(value.matched_feedback_count, 1024);
        assert_eq!(value.group_deltas.len(), 256);
    }
}

#[test]
fn zero_microseconds_full_u64_clock_and_original_sequence_binding_survive() {
    let (mut contract, mut actions, mut feedback, groups) = fixture(1, 1, 2, 1);
    assert_eq!(actions[0].action_us, 0);
    checked(compare(
        contract,
        &actions,
        &feedback,
        &groups,
        TemporalCreditArmV1::Routed,
    ));
    actions[0].action_us = u64::MAX - 3;
    feedback[0].action_us = actions[0].action_us;
    feedback[0].outcome_us = u64::MAX - 2;
    feedback[0].available_us = u64::MAX - 1;
    contract.cutoff_us = u64::MAX;
    contract.clocks.eligibility_tau_us = u64::MAX;
    checked(compare(
        contract,
        &actions,
        &feedback,
        &groups,
        TemporalCreditArmV1::Routed,
    ));
    feedback[0].feedback.available_sequence = 0;
    assert_eq!(
        compare(
            contract,
            &actions,
            &feedback,
            &groups,
            TemporalCreditArmV1::Routed
        ),
        Err(Error::InvalidFeedback)
    );
}

#[test]
fn original_future_filter_does_not_hide_foreign_clock_and_preserves_digest_fields() {
    let (contract, actions, mut feedback, groups) = fixture(2, 2, 2, 3);
    let baseline = checked(compare(
        contract,
        &actions,
        &feedback,
        &groups,
        TemporalCreditArmV1::Routed,
    ));
    let mut future = feedback[0].clone();
    future.available_us = contract.cutoff_us + 1;
    future.feedback.action_id = checked(StableId::new("unknown"));
    future.feedback.modulator_q24 = vec![i64::MIN; MAX_MODULATORS + 1];
    future.feedback.feedback_receipt_digest = Digest32::ZERO;
    future.group_map_digest = Digest32::ZERO;
    feedback.push(future.clone());
    assert_eq!(
        checked(compare(
            contract,
            &actions,
            &feedback,
            &groups,
            TemporalCreditArmV1::Routed
        )),
        baseline
    );
    future.clock.boot_digest = Digest32::of_bytes(b"foreign boot");
    feedback.push(future);
    assert_eq!(
        compare(
            contract,
            &actions,
            &feedback,
            &groups,
            TemporalCreditArmV1::Routed
        ),
        Err(Error::InvalidFeedback)
    );
    feedback.truncate(3);
    feedback[1].outcome_us += 1;
    let changed = checked(compare(
        contract,
        &actions,
        &feedback,
        &groups,
        TemporalCreditArmV1::Routed,
    ));
    assert_eq!(changed.group_deltas, baseline.group_deltas);
    assert_ne!(
        changed.causal_training_digest,
        baseline.causal_training_digest
    );
    feedback[1].feedback.available_sequence += 1;
    let changed_again = checked(compare(
        contract,
        &actions,
        &feedback,
        &groups,
        TemporalCreditArmV1::Routed,
    ));
    assert_eq!(changed_again.group_deltas, changed.group_deltas);
    assert_ne!(
        changed_again.causal_training_digest,
        changed.causal_training_digest
    );
}

#[test]
fn mixed_invalid_inputs_keep_frozen_original_error_priority() {
    for case in 0..46 {
        let (mut contract, mut actions, mut feedback, mut groups) = fixture(2, 2, 2, 3);
        match case {
            0 => {
                contract.clocks.identity.boot_digest = Digest32::ZERO;
                actions.clear();
            }
            1 => {
                contract.clocks.eligibility_tau_us = 0;
                groups.clear();
            }
            2 => actions.clear(),
            3 => actions = vec![actions[0].clone(); MAX_HISTORY + 1],
            4 => feedback = vec![feedback[0].clone(); MAX_HISTORY + 1],
            5 => groups.clear(),
            6 => groups = vec![groups[0].clone(); MAX_GROUPS + 1],
            7 => groups[0].eligibility_projection_q24 = vec![0; MAX_ELIGIBILITY_DIMENSION + 1],
            8 => groups[0].modulator_projection_q24 = vec![0; MAX_MODULATORS + 1],
            9 => {
                actions[0].clock.boot_digest = Digest32::ZERO;
                actions[0].action.sequence = 0;
            }
            10 => actions[0].group_map_digest = Digest32::ZERO,
            11 => {
                actions[0].action.sequence = 0;
                actions[0].action.split = TemporalSplitV1::FrozenEvaluation;
            }
            12 => actions[0].action.eligibility_q24 = vec![0; MAX_ELIGIBILITY_DIMENSION + 1],
            13 => {
                actions[1] = actions[0].clone();
                feedback[0].clock.boot_digest = Digest32::ZERO;
            }
            14 => {
                feedback[0].clock.boot_digest = Digest32::ZERO;
                feedback[0].available_us = contract.cutoff_us + 1;
            }
            15 => {
                feedback[0].feedback.action_id = checked(StableId::new("unknown"));
                feedback[0].group_map_digest = Digest32::ZERO;
            }
            16 => feedback[0].group_map_digest = Digest32::ZERO,
            17 => feedback[0].action_us = 1,
            18 => feedback[1].outcome_us = feedback[1].action_us - 1,
            19 => feedback[0].outcome_us = feedback[0].available_us + 1,
            20 => feedback[0].feedback.available_sequence = 0,
            21 => feedback[0].feedback.modulator_q24 = vec![0; MAX_MODULATORS + 1],
            22 => {
                feedback[1] = feedback[0].clone();
                contract.model_digest = Digest32::ZERO;
            }
            23 => {
                contract.model_digest = Digest32::ZERO;
                contract.trust_region.learning_rate_q24 = -1;
            }
            24 => contract.generation = 0,
            25 => contract.trust_region.learning_rate_q24 = -1,
            26 => contract.trust_region.maximum_group_delta_q24 = 0,
            27 => contract.trust_region.maximum_global_l1_q24 = 0,
            28 => actions[0].action.eligibility_q24.clear(),
            29 => actions[0].action.eligibility_q24[0] = i64::MIN,
            30 => {
                actions[0].action.source_receipt_digest = Digest32::ZERO;
                actions[0].action.model_digest = Digest32::ZERO;
            }
            31 => actions[0].action.action_checkpoint_digest = Digest32::ZERO,
            32 => {
                actions[0].action.owner_scope_digest = Digest32::ZERO;
                actions[0].action.split = TemporalSplitV1::FrozenEvaluation;
            }
            33 => actions[0].action.split = TemporalSplitV1::FrozenEvaluation,
            34 => contract.cutoff_us = 0,
            35 => {
                groups[1] = groups[0].clone();
                rebind_groups(&mut actions, &mut feedback, &groups);
            }
            36 => {
                groups[0].eligibility_projection_q24[0] = Q + 1;
                rebind_groups(&mut actions, &mut feedback, &groups);
            }
            37 => feedback[0].feedback.feedback_receipt_digest = Digest32::ZERO,
            38 => {
                feedback[0].feedback.modulator_q24[0] = i64::MIN;
                feedback[0].feedback.owner_scope_digest = Digest32::ZERO;
            }
            39 => {
                feedback[0].feedback.owner_scope_digest = Digest32::ZERO;
                feedback[0].feedback.source_receipt_digest = Digest32::ZERO;
            }
            40 => feedback[0].feedback.source_receipt_digest = Digest32::ZERO,
            41 => feedback[0].feedback.action_checkpoint_digest = Digest32::ZERO,
            42 => feedback[0].feedback.split = TemporalSplitV1::FrozenEvaluation,
            43 => feedback[0].feedback.modulator_q24.clear(),
            44 => {
                feedback[1].feedback.action_id = feedback[0].feedback.action_id.clone();
                feedback[1].action_us = feedback[0].action_us;
            }
            45 => {
                groups[0].modulator_projection_q24.clear();
                rebind_groups(&mut actions, &mut feedback, &groups);
            }
            _ => unreachable!(),
        }
        assert!(
            compare(
                contract,
                &actions,
                &feedback,
                &groups,
                TemporalCreditArmV1::Routed
            )
            .is_err(),
            "case {case} must be rejected"
        );
    }
}

fn rebind_groups(
    actions: &mut [RealTimeActionV1],
    feedback: &mut [RealTimeFeedbackV1],
    groups: &[ParameterGroupMapV1],
) {
    let mut ordered: Vec<_> = groups.iter().collect();
    ordered.sort_by(|a, b| a.group_id.cmp(&b.group_id));
    let digest = group_map_digest(&ordered);
    for action in actions {
        action.group_map_digest = digest;
    }
    for item in feedback {
        item.group_map_digest = digest;
    }
}
