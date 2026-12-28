use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_consumption_readback_survives_takeover_without_appending() {
    let temp = TempFile::new();
    let store = LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding"))
        .expect("create original store");
    let mut first = owner(store, /*minimum*/ None);
    let original_plan = plan("readback-original");
    let original = first.consume(&original_plan).expect("original consumption");
    first
        .consume(&plan("readback-later"))
        .expect("later independent plan");
    let minimum = first.anchor();
    drop(first.into_store());

    let store =
        LockedFileFinalHoldoutCasStoreV1::recover(temp.open(), digest("binding"), Some(minimum))
            .expect("recover exact anchored history");
    let mut recovered = owner(store, Some(minimum));
    let before = recovered
        .store_for_test()
        .snapshot_bytes_for_test()
        .expect("before readback");
    let anchor = recovered.anchor();
    let actual = recovered
        .confirm_consumption(&original_plan)
        .expect("confirm current original owner")
        .expect("original plan exists")
        .into_receipt_for(&original_plan)
        .expect("same plan");
    assert_eq!(actual, original);
    assert_eq!(recovered.anchor(), anchor);
    assert_eq!(
        recovered
            .store_for_test()
            .snapshot_bytes_for_test()
            .expect("after readback"),
        before
    );
    assert_eq!(
        recovered
            .consume(&original_plan)
            .expect("ordinary retry")
            .disposition,
        crate::HoldoutUseDispositionV1::IdempotentReplay
    );
}

#[test]
fn readback_refuses_a_different_plan_and_missing_plan_does_not_append() {
    let temp = TempFile::new();
    let store = LockedFileFinalHoldoutCasStoreV1::create(temp.create(), digest("binding"))
        .expect("create original store");
    let mut held = owner(store, /*minimum*/ None);
    let original = plan("readback-exact");
    held.consume(&original).expect("original consumption");
    let before = held
        .store_for_test()
        .snapshot_bytes_for_test()
        .expect("before readback");
    let anchor = held.anchor();
    let mut changed = original.clone();
    changed.candidate_id = id("different-candidate");
    assert_eq!(
        held.confirm_consumption(&changed).err(),
        Some(crate::FencedHoldoutError::Binding)
    );
    assert!(
        held.confirm_consumption(&plan("unconsumed"))
            .expect("read absent plan")
            .is_none()
    );
    assert_eq!(held.anchor(), anchor);
    assert_eq!(
        held.store_for_test()
            .snapshot_bytes_for_test()
            .expect("after rejected read"),
        before
    );
}
