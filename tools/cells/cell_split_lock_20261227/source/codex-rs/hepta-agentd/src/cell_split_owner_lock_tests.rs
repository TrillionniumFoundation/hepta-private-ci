use super::*;

#[test]
fn split_alias_bootstrap_rejects_a_second_owner() {
    let file = NamedTempFile::new().expect("temp ledger");
    let handle = reopen(&file);
    let alias = handle.try_clone().expect("duplicate open-file description");
    let owner = CellSplitExecutionOwnerV1::bootstrap(handle, plan()).expect("bootstrap");

    assert!(matches!(
        CellSplitExecutionOwnerV1::bootstrap(alias, plan()),
        Err(CellSplitErrorV1::Busy)
    ));
    drop(owner);
}

#[test]
fn split_alias_public_recovery_rejects_a_second_owner() {
    let file = NamedTempFile::new().expect("temp ledger");
    let p = plan();
    let handle = reopen(&file);
    let alias = handle.try_clone().expect("duplicate open-file description");
    let owner = CellSplitExecutionOwnerV1::bootstrap(handle, p.clone()).expect("bootstrap");
    let mut observer = MockRecoveryObserver {
        binding: Some(p.binding_digest()),
        acknowledged: Some(owner.anchor()),
    };

    assert!(matches!(
        CellSplitExecutionOwnerV1::recover_from_observer(alias, p, &mut observer),
        Err(CellSplitErrorV1::Busy)
    ));
    drop(owner);
}

#[test]
fn split_alias_failed_bootstrap_does_not_unlock_the_live_owner() {
    let file = NamedTempFile::new().expect("temp ledger");
    let p = plan();
    let handle = reopen(&file);
    let alias = handle.try_clone().expect("duplicate open-file description");
    let owner = CellSplitExecutionOwnerV1::bootstrap(handle, p.clone()).expect("bootstrap");

    // In the old implementation this reaches AlreadyInitialized, whose
    // LockedFile destructor unlocks the first owner's shared description.
    drop(CellSplitExecutionOwnerV1::bootstrap(alias, p.clone()));
    let mut observer = MockRecoveryObserver {
        binding: Some(p.binding_digest()),
        acknowledged: Some(owner.anchor()),
    };
    assert!(matches!(
        CellSplitExecutionOwnerV1::recover_from_observer(reopen(&file), p, &mut observer),
        Err(CellSplitErrorV1::Busy)
    ));
    drop(owner);
}

#[test]
fn split_alias_failed_recovery_does_not_unlock_the_live_owner() {
    let file = NamedTempFile::new().expect("temp ledger");
    let p = plan();
    let handle = reopen(&file);
    let alias = handle.try_clone().expect("duplicate open-file description");
    let owner = CellSplitExecutionOwnerV1::bootstrap(handle, p.clone()).expect("bootstrap");
    let mut other = p.clone();
    other.child_artifact_digest = digest(b"mismatched artifact");
    let mut invalid_observer = MockRecoveryObserver {
        binding: Some(other.binding_digest()),
        acknowledged: Some(owner.anchor()),
    };

    // A scope failure after acquiring the old shared lock must not release
    // the first owner's exclusion. This is a qualification observer only.
    drop(CellSplitExecutionOwnerV1::recover_from_observer(
        alias,
        other,
        &mut invalid_observer,
    ));
    let mut observer = MockRecoveryObserver {
        binding: Some(p.binding_digest()),
        acknowledged: Some(owner.anchor()),
    };
    assert!(matches!(
        CellSplitExecutionOwnerV1::recover_from_observer(reopen(&file), p, &mut observer),
        Err(CellSplitErrorV1::Busy)
    ));
    drop(owner);
}

#[test]
fn split_alias_recovery_result_drop_does_not_unlock_the_live_owner() {
    let file = NamedTempFile::new().expect("temp ledger");
    let p = plan();
    let handle = reopen(&file);
    let alias = handle.try_clone().expect("duplicate open-file description");
    let retained = handle.try_clone().expect("retain caller alias");
    let owner = CellSplitExecutionOwnerV1::bootstrap(handle, p.clone()).expect("bootstrap");
    let anchor = owner.anchor();
    let mut observer = MockRecoveryObserver {
        binding: Some(p.binding_digest()),
        acknowledged: Some(anchor),
    };

    // Old recovery incorrectly returns a second owner; dropping that result
    // unlocks the original. Correct recovery returns Busy and changes no lock.
    drop(CellSplitExecutionOwnerV1::recover_from_observer(
        alias,
        p.clone(),
        &mut observer,
    ));
    assert!(matches!(
        CellSplitExecutionOwnerV1::recover_from_observer(reopen(&file), p.clone(), &mut observer,),
        Err(CellSplitErrorV1::Busy)
    ));

    // Only dropping the real owner permits recovery, even while a caller's
    // original try_clone handle remains alive.
    drop(owner);
    let recovered = CellSplitExecutionOwnerV1::recover_from_observer(retained, p, &mut observer)
        .expect("recover after the live owner has dropped");
    assert_eq!(recovered.anchor(), anchor);
}

#[test]
fn split_private_ledger_rejects_shared_permissions() {
    use std::os::unix::fs::PermissionsExt;

    let file = NamedTempFile::new().expect("temp ledger");
    file.as_file()
        .set_permissions(std::fs::Permissions::from_mode(0o640))
        .expect("make group-readable fixture");
    assert!(matches!(
        CellSplitExecutionOwnerV1::bootstrap(reopen(&file), plan()),
        Err(CellSplitErrorV1::Io(std::io::ErrorKind::PermissionDenied))
    ));
    assert_eq!(file.as_file().metadata().expect("metadata").len(), 0);
}

#[test]
fn split_private_ledger_rejects_hard_link_aliases() {
    let dir = tempfile::tempdir().expect("private directory");
    let file = NamedTempFile::new_in(dir.path()).expect("temp ledger");
    std::fs::hard_link(file.path(), dir.path().join("alias")).expect("create second hard link");
    assert!(matches!(
        CellSplitExecutionOwnerV1::bootstrap(reopen(&file), plan()),
        Err(CellSplitErrorV1::Io(std::io::ErrorKind::PermissionDenied))
    ));
    assert_eq!(file.as_file().metadata().expect("metadata").len(), 0);
}

#[test]
fn split_private_ledger_does_not_upgrade_a_read_only_handle() {
    let file = NamedTempFile::new().expect("temp ledger");
    let read_only = File::open(file.path()).expect("open read-only fixture");
    assert!(matches!(
        CellSplitExecutionOwnerV1::bootstrap(read_only, plan()),
        Err(CellSplitErrorV1::Io(std::io::ErrorKind::PermissionDenied))
    ));
    assert_eq!(file.as_file().metadata().expect("metadata").len(), 0);
}
