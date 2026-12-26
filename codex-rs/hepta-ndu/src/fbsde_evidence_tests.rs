use pretty_assertions::assert_eq;

use super::*;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn rollback_trigger_is_deterministic_and_fail_closed() -> Result<(), Box<dyn StdError>> {
    let policy = NduFbsdeRollbackPolicyV1::new(100, 50, 20, 1, 100)?;
    let observation =
        NduFbsdeRuntimeObservationV1::new(digest("candidate"), 101, 40, 21, 0, 10, 100, 1, 2)?;
    let receipt = evaluate_fbsde_rollback_v1(&policy, &observation)?;
    assert!(receipt.triggered());
    assert_eq!(receipt.reason_mask(), ROLLBACK_HOLDOUT_RMSE);
    assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    Ok(())
}
