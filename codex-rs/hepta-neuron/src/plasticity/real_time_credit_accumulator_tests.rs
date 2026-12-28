use super::*;
use pretty_assertions::assert_eq;

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn fixture() -> (
    Vec<TemporalEligibilityActionV1>,
    Vec<TemporalFeedbackV1>,
    Vec<ParameterGroupMapV1>,
    TemporalCreditContractV1,
) {
    let scope = Digest32::of_bytes(b"native-temporal-scope");
    let model = Digest32::of_bytes(b"native-temporal-model");
    let actions: Vec<_> = (0..2)
        .map(|index| TemporalEligibilityActionV1 {
            action_id: checked(StableId::new(format!("action:{index}"))),
            owner_scope_digest: scope,
            model_digest: model,
            source_receipt_digest: Digest32::of_bytes(format!("source:{index}").as_bytes()),
            action_checkpoint_digest: Digest32::of_bytes(format!("checkpoint:{index}").as_bytes()),
            generation: 1,
            sequence: index + 1,
            split: TemporalSplitV1::Training,
            eligibility_q24: vec![Q],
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
            generation: 1,
            available_sequence: action.sequence,
            split: TemporalSplitV1::Training,
            modulator_q24: vec![Q],
        })
        .collect();
    let groups = ["group:a", "group:b"]
        .into_iter()
        .map(|name| ParameterGroupMapV1 {
            group_id: checked(StableId::new(name)),
            eligibility_projection_q24: vec![Q],
            modulator_projection_q24: vec![Q],
        })
        .collect();
    let contract = TemporalCreditContractV1 {
        owner_scope_digest: scope,
        model_digest: model,
        generation: 1,
        cutoff_sequence: 4,
        maximum_feedback_lag: 4,
        decay_q24: Q,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q,
            maximum_group_delta_q24: 4 * Q,
            maximum_global_l1_q24: 4 * Q,
        },
    };
    (actions, feedback, groups, contract)
}

#[test]
fn real_time_decay_override_restores_base_and_commits_only_a_valid_successor() {
    let (actions, feedback, groups, contract) = fixture();
    let refs: Vec<_> = groups.iter().collect();
    let mut actual = checked(Accumulator::new(
        &refs,
        1,
        1,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    checked(actual.step_with_decay(&actions[0], &feedback[0], Q / 2));
    let before_count = actual.processed;
    let prior_offset = actual.source.len() - 8 * groups.len();
    let before_sums = actual.source[prior_offset..].to_vec();
    let original_base = word(&actual.source, 7);
    for mode in [1, 2, 3] {
        assert!(
            with_test_fault(0, mode, || actual.step_with_decay(
                &actions[1],
                &feedback[1],
                Q / 3,
            ))
            .is_err()
        );
        assert_eq!(actual.processed, before_count);
        assert_eq!(word(&actual.source, 5), before_count as u64);
        assert_eq!(word(&actual.source, 7), original_base);
        assert_eq!(&actual.source[prior_offset..], before_sums.as_slice());
    }
    checked(actual.step_with_decay(&actions[1], &feedback[1], Q / 3));
    let result = checked(actual.finish(&refs));
    let mut expected = checked(Accumulator::new(
        &refs,
        1,
        1,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    checked(expected.step_with_decay(&actions[0], &feedback[0], Q / 2));
    checked(expected.step_with_decay(&actions[1], &feedback[1], Q / 3));
    assert_eq!(result, checked(expected.finish(&refs)));
}

#[test]
fn invalid_precomputed_decay_does_not_change_any_accumulator_request_byte() {
    let (actions, feedback, groups, contract) = fixture();
    let refs: Vec<_> = groups.iter().collect();
    let mut accumulator = checked(Accumulator::new(
        &refs,
        1,
        1,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    let before = accumulator.source.clone();
    for decay in [-1, Q + 1, i64::MIN, i64::MAX] {
        assert!(
            accumulator
                .step_with_decay(&actions[0], &feedback[0], decay)
                .is_err()
        );
        assert_eq!(accumulator.source, before);
        assert_eq!(accumulator.processed, 0);
    }
}
