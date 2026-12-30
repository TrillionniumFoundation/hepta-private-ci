use pretty_assertions::assert_eq;

use super::*;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn rollback_trigger_is_deterministic_and_fail_closed() -> Result<(), Box<dyn StdError>> {
    let policy = NduFbsdeRollbackPolicyV1::new(
        /*maximum_holdout_rmse_q24*/ 100, /*maximum_calibration_error_q24*/ 50,
        /*minimum_utility_improvement_q24*/ 20, /*maximum_failures*/ 1,
        /*minimum_runtime_decisions*/ 100,
    )?;
    let observation = NduFbsdeRuntimeObservationV1::new(
        digest("candidate"),
        /*holdout_rmse_q24*/ 101,
        /*calibration_error_q24*/ 40,
        /*utility_improvement_q24*/ 21,
        /*observed_failure_count*/ 0,
        /*observed_episode_count*/ 10,
        /*observed_decision_count*/ 100,
        /*window_start_ms*/ 1,
        /*window_end_ms*/ 2,
    )?;
    let receipt = evaluate_fbsde_rollback_v1(&policy, &observation)?;
    assert!(receipt.triggered());
    assert_eq!(receipt.reason_mask(), ROLLBACK_HOLDOUT_RMSE);
    assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    Ok(())
}
