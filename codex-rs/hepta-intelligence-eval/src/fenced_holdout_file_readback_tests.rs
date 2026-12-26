use super::*;
use pretty_assertions::assert_eq;

fn read_held_bytes(file: &mut std::fs::File) -> std::io::Result<Vec<u8>> {
    // A duplicate of the original file shares its cursor. Restore it even if the read fails.
    let original_cursor = file.stream_position()?;
    let mut bytes = Vec::new();
    let read_result = file
        .seek(SeekFrom::Start(0))
        .and_then(|_| file.read_to_end(&mut bytes));
    let restore_result = file.seek(SeekFrom::Start(original_cursor));
    read_result?;
    restore_result?;
    Ok(bytes)
}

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

    let file = temp.open();
    let mut observation = file
        .try_clone()
        .expect("retain original locked file handle");
    let store = LockedFileFinalHoldoutCasStoreV1::recover(file, digest("binding"), Some(minimum))
        .expect("recover exact anchored history");
    let mut recovered = owner(store, Some(minimum));
    let before = read_held_bytes(&mut observation).expect("before readback");
    let anchor = recovered.anchor();
    let actual = recovered
        .read_consumption(&original_plan)
        .expect("confirm current original owner")
        .1
        .expect("original plan exists");
    assert_eq!(actual, original);
    assert_eq!(recovered.anchor(), anchor);
    assert_eq!(
        read_held_bytes(&mut observation).expect("after readback"),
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
    let file = temp.create();
    let mut observation = file
        .try_clone()
        .expect("retain original locked file handle");
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, digest("binding"))
        .expect("create original store");
    let mut held = owner(store, /*minimum*/ None);
    let original = plan("readback-exact");
    held.consume(&original).expect("original consumption");
    let before = read_held_bytes(&mut observation).expect("before readback");
    let anchor = held.anchor();
    let mut changed = original.clone();
    changed.candidate_id = id("different-candidate");
    assert_eq!(
        held.read_consumption(&changed).err(),
        Some(crate::FencedHoldoutError::Binding)
    );
    assert!(
        held.read_consumption(&plan("unconsumed"))
            .expect("read absent plan")
            .1
            .is_none()
    );
    assert_eq!(held.anchor(), anchor);
    assert_eq!(
        read_held_bytes(&mut observation).expect("after rejected read"),
        before
    );
}
