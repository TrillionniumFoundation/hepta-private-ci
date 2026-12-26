use super::*;
use pretty_assertions::assert_eq;

#[test]
fn confirmation_cannot_use_a_stale_fence_after_real_cas_takeover() {
    let store = MemoryCas::default();
    let binding = digest("readback-fence-binding");
    let mut old = FencedFinalHoldoutOwnerV1::initialize(
        store.clone(),
        binding,
        fence("old", /*generation*/ 1, "old-lease"),
    )
    .expect("original owner");
    let frozen = plan("readback-fence-plan");
    old.consume(&frozen).expect("consume once");
    let current = FencedFinalHoldoutOwnerV1::recover(
        store,
        binding,
        fence("new", /*generation*/ 2, "new-lease"),
    )
    .expect("existing CAS takeover");
    let anchor = current.anchor();
    assert_eq!(
        old.confirm_consumption(&frozen).err(),
        Some(FencedHoldoutError::StaleFence)
    );
    assert!(old.is_poisoned());
    assert_eq!(current.anchor(), anchor);
}
