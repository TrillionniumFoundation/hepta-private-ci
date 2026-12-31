use super::super::PlasticityError;
use super::super::temporal_credit::with_native_test_fault;
use super::original_tests::checked;
use super::original_tests::fixture;
use super::*;
use pretty_assertions::assert_eq;

fn is_boundary<T>(result: Result<T, Error>) -> bool {
    matches!(
        result,
        Err(Error::Projection(PlasticityError::NativeBoundary(_)))
    )
}

#[test]
fn real_public_clock_apis_refuse_actual_abi_rejection_and_retry_without_mutation() {
    let (contract, _, _, _) = fixture(1, 1, 2, 1);
    let clocks = contract.clocks;
    let decay = checked(real_time_decay_q24(100, 200));
    let reward = checked(discount_reward_q24(clocks, i64::MIN, 0, 100));
    let response = checked(respond_state_q24(clocks, i64::MIN, i64::MAX, 100));
    for after in [0, 1] {
        if after == 0 {
            assert!(native::with_fault(after, 1, || is_boundary(
                real_time_decay_q24(100, 200)
            )));
            assert!(native::with_fault(after, 1, || is_boundary(
                update_time_due(clocks, 0, 3)
            )));
        }
        assert!(native::with_fault(after, 1, || is_boundary(
            discount_reward_q24(clocks, i64::MIN, 0, 100)
        )));
        assert!(native::with_fault(after, 1, || is_boundary(
            respond_state_q24(clocks, i64::MIN, i64::MAX, 100)
        )));
        assert_eq!(clocks, contract.clocks);
        assert_eq!(checked(real_time_decay_q24(100, 200)), decay);
        assert_eq!(
            checked(discount_reward_q24(clocks, i64::MIN, 0, 100)),
            reward
        );
        assert_eq!(
            checked(respond_state_q24(clocks, i64::MIN, i64::MAX, 100)),
            response
        );
        assert!(checked(update_time_due(clocks, 0, 3)));
    }
}

#[test]
fn actual_scalar_reply_echo_reserved_words_and_full_domain_bounds_fail_closed() {
    let (contract, _, _, _) = fixture(1, 1, 2, 1);
    let clocks = contract.clocks;
    for mode in [2, 3, 4, 5] {
        assert!(native::with_fault(0, mode, || is_boundary(
            real_time_decay_q24(100, 200)
        )));
        assert!(native::with_fault(0, mode, || is_boundary(
            update_time_due(clocks, 0, 3)
        )));
        assert!(native::with_fault(1, mode, || is_boundary(
            discount_reward_q24(clocks, 7, 0, 100)
        )));
        assert!(native::with_fault(1, mode, || is_boundary(
            respond_state_q24(clocks, -7, 13, 100)
        )));
    }
    assert_eq!(
        checked(discount_reward_q24(clocks, i64::MIN, 0, 0)),
        i64::MIN
    );
    assert_eq!(
        checked(respond_state_q24(clocks, i64::MIN, i64::MAX, 0)),
        i64::MIN
    );
}

#[test]
fn real_time_shared_accumulator_rejection_and_corrupt_reply_return_no_partial_proposal() {
    let (mut contract, actions, feedback, groups) = fixture(3, 2, 3, 5);
    contract.maximum_feedback_lag_us = u64::MAX;
    let before = (actions.clone(), feedback.clone(), groups.clone());
    let expected = checked(accumulate_frozen_real_time_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    ));
    for after in [0, 1, 4, 5] {
        for mode in [1, 2, 3] {
            assert!(with_native_test_fault(after, mode, || is_boundary(
                accumulate_frozen_real_time_credit_q24(
                    &actions,
                    &feedback,
                    &groups,
                    contract,
                    TemporalCreditArmV1::Routed,
                )
            )));
            assert_eq!(before, (actions.clone(), feedback.clone(), groups.clone()));
            let retry = checked(accumulate_frozen_real_time_credit_q24(
                &actions,
                &feedback,
                &groups,
                contract,
                TemporalCreditArmV1::Routed,
            ));
            assert_eq!(retry, expected);
            assert_eq!(retry.authority, AuthorityPosture::DENY_ALL);
        }
    }
}

#[test]
fn decay_failure_after_successful_prefix_discards_the_local_proposal_and_exact_retry_recovers() {
    let (mut contract, actions, feedback, groups) = fixture(3, 2, 3, 5);
    contract.maximum_feedback_lag_us = u64::MAX;
    let before = (actions.clone(), feedback.clone(), groups.clone());
    let expected = checked(accumulate_frozen_real_time_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Scalar,
    ));
    for after in [0, 1, 4] {
        for mode in [1, 2, 3] {
            assert!(native::with_fault(after, mode, || is_boundary(
                accumulate_frozen_real_time_credit_q24(
                    &actions,
                    &feedback,
                    &groups,
                    contract,
                    TemporalCreditArmV1::Scalar,
                )
            )));
            assert_eq!(before, (actions.clone(), feedback.clone(), groups.clone()));
            let retry = checked(accumulate_frozen_real_time_credit_q24(
                &actions,
                &feedback,
                &groups,
                contract,
                TemporalCreditArmV1::Scalar,
            ));
            assert_eq!(retry, expected);
            assert_eq!(retry.authority, AuthorityPosture::DENY_ALL);
        }
    }
}

#[test]
fn original_envelope_errors_still_precede_any_native_rejection() {
    let (mut contract, actions, feedback, groups) = fixture(1, 1, 2, 1);
    contract.clocks.state_response_tau_us = 0;
    assert_eq!(
        native::with_fault(0, 1, || discount_reward_q24(contract.clocks, 7, 1, 0)),
        Err(Error::InvalidContract)
    );
    assert_eq!(
        with_native_test_fault(0, 1, || accumulate_frozen_real_time_credit_q24(
            &actions,
            &feedback,
            &groups,
            contract,
            TemporalCreditArmV1::Routed,
        )),
        Err(Error::InvalidContract)
    );
    contract.clocks.state_response_tau_us = 1;
    assert_eq!(
        native::with_fault(0, 1, || discount_reward_q24(contract.clocks, 7, 1, 0)),
        Err(Error::FeedbackBeforeAction)
    );
    assert_eq!(
        native::with_fault(0, 1, || update_time_due(contract.clocks, 1, 0)),
        Err(Error::FeedbackBeforeAction)
    );
}
