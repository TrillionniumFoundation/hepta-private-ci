use super::*;
use pretty_assertions::assert_eq;

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

struct Fault;
impl Fault {
    fn new(after: usize, mode: u8) -> Self {
        TEST_FAULT.with(|state| state.set((after, mode)));
        Self
    }
}
impl Drop for Fault {
    fn drop(&mut self) {
        TEST_FAULT.with(|state| state.set((0, 0)));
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

fn rejected_then_retry(after: usize, mode: u8) {
    let (actions, feedback, groups, contract) = fixture();
    let before = (actions.clone(), feedback.clone(), groups.clone());
    let expected = checked(accumulate_frozen_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    {
        let _fault = Fault::new(after, mode);
        let result = accumulate_frozen_temporal_credit_q24(
            &actions,
            &feedback,
            &groups,
            contract,
            TemporalCreditArmV1::Routed,
        );
        assert!(matches!(
            result,
            Err(TemporalCreditError::Projection(
                PlasticityError::NativeBoundary(_)
            ))
        ));
    }
    assert_eq!(before, (actions.clone(), feedback.clone(), groups.clone()));
    let retry = checked(accumulate_frozen_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    assert_eq!(retry, expected);
    assert_eq!(retry.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn actual_native_abi_refusal_before_and_after_first_feedback_returns_no_proposal() {
    for after in [0, 1] {
        rejected_then_retry(after, /*mode: malformed reserved word*/ 1);
    }
}

#[test]
fn actual_native_final_projection_refusal_returns_no_partial_proposal() {
    rejected_then_retry(
        /*after two feedback calls*/ 2, /*mode: malformed reserved word*/ 1,
    );
}

#[test]
fn corrupt_real_reply_binding_and_values_fail_closed_at_each_stage() {
    for after in [0, 1, 2] {
        for mode in [2, 3] {
            rejected_then_retry(after, mode);
        }
    }
}

#[test]
fn successor_sums_commit_only_after_validating_the_actual_reply() {
    let (actions, feedback, groups, contract) = fixture();
    let refs: Vec<_> = groups.iter().collect();
    let mut accumulator = checked(Accumulator::new(
        &refs,
        /*dimension*/ 1,
        /*modulator_dimension*/ 1,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    {
        let _fault = Fault::new(/*after*/ 0, /*mode: corrupt count*/ 2);
        assert!(
            accumulator
                .step(&actions[0], &feedback[0], /*lag*/ 0)
                .is_err()
        );
    }
    assert_eq!(accumulator.processed, 0);
    let previous = accumulator.source.len() - 8 * groups.len();
    assert_eq!(&accumulator.source[previous..], &[0; 16]);
    checked(accumulator.step(&actions[0], &feedback[0], /*lag*/ 0));
    assert_eq!(accumulator.processed, 1);
    assert_eq!(word(&accumulator.source[previous..], 0), Q as u64);
}
