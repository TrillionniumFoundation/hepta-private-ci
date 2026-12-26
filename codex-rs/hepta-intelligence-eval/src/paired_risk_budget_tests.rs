//! Paired and cross-fold plans spend the same durable campaign budget.
use super::*;
use crate::paired_owner_tests::paired;
use pretty_assertions::assert_eq;

#[test]
fn paired_and_cross_fold_share_budget_after_file_recovery() -> TestResult {
    let policy = policy()?;
    let (path, mut owner) = file_owner(&policy)?;
    let first = paired("paired-first");
    owner.consume_paired(&first)?;
    let first_anchor = owner.anchor();
    let first_bytes = owner
        .store_for_test()
        .inner_for_test()
        .snapshot_bytes_for_test()?;
    assert_eq!(
        owner.consume_paired(&first),
        Err(FencedHoldoutError::Rejected)
    );
    assert_eq!(
        (
            owner.anchor(),
            owner
                .store_for_test()
                .inner_for_test()
                .snapshot_bytes_for_test()?
        ),
        (first_anchor, first_bytes)
    );
    let mut store = owner.into_store();
    assert_eq!(
        store.risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 50_000,
            remaining_alpha_ppm: 50_000,
            holdout: first_anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    drop(store);
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    let raw =
        LockedFileFinalHoldoutCasStoreV1::recover(file, policy.binding(), Some(first_anchor))?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(
        BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 2),
    )?;
    assert_eq!(
        owner.consume_paired(&first),
        Err(FencedHoldoutError::Rejected)
    );
    owner.consume(&named_plan("cross-fold-second", /*alpha_ppm*/ 50_000)?)?;
    let full_anchor = owner.anchor();
    let full_bytes = owner
        .store_for_test()
        .inner_for_test()
        .snapshot_bytes_for_test()?;
    assert_eq!(
        owner.consume_paired(&paired("paired-excess")),
        Err(FencedHoldoutError::Rejected)
    );
    assert_eq!(
        (
            owner.anchor(),
            owner
                .store_for_test()
                .inner_for_test()
                .snapshot_bytes_for_test()?
        ),
        (full_anchor, full_bytes)
    );
    assert_eq!(
        owner.into_store().risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 100_000,
            remaining_alpha_ppm: 0,
            holdout: full_anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    Ok(())
}
