use super::*;
use crate::intelligence_authority_test_support::authority_test_directory;
use pretty_assertions::assert_eq;

#[test]
fn guard_rejects_rollback_and_same_epoch_drift_and_survives_reopen() {
    let temp = authority_test_directory().expect("private directory");
    let path = temp.path().join("rollback.json");
    let first = Digest32::of_bytes(b"manifest:first");
    let second = Digest32::of_bytes(b"manifest:second");
    {
        let guard = IntelligenceAuthorityRollbackGuardV1::provision(
            &path, /*initial_authority_epoch*/ 7, first,
        )
        .expect("open guard");
        guard
            .admit(/*authority_epoch*/ 7, first)
            .expect("idempotent current");
        assert!(matches!(
            guard.admit(/*authority_epoch*/ 6, first),
            Err(IntelligenceAuthorityRollbackErrorV1::Rollback { .. })
        ));
        assert!(matches!(
            guard.admit(/*authority_epoch*/ 7, second),
            Err(IntelligenceAuthorityRollbackErrorV1::SameEpochConflict { .. })
        ));
        guard
            .admit(/*authority_epoch*/ 8, second)
            .expect("advance epoch");
    }
    let reopened = IntelligenceAuthorityRollbackGuardV1::open(
        &path, /*initial_authority_epoch*/ 7, first,
    )
    .expect("reopen newer guard");
    assert_eq!(reopened.current().expect("current"), (8, second));
    assert!(matches!(
        reopened.admit(/*authority_epoch*/ 7, first),
        Err(IntelligenceAuthorityRollbackErrorV1::Rollback { .. })
    ));
}

#[test]
fn second_owner_and_corrupt_durable_floor_are_refused() {
    let temp = authority_test_directory().expect("private directory");
    let path = temp.path().join("floor.json");
    let digest = Digest32::of_bytes(b"host checkpoint");
    let guard = IntelligenceAuthorityRollbackGuardV1::provision(
        &path, /*initial_authority_epoch*/ 9, digest,
    )
    .expect("first owner");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &path, /*initial_authority_epoch*/ 9, digest,
        )
        .is_err()
    );
    assert_eq!(guard.current().expect("unchanged"), (9, digest));
    drop(guard);
    std::fs::write(&path, b"{not a valid floor").expect("corrupt fixture");
    let before = std::fs::read(&path).expect("before");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &path, /*initial_authority_epoch*/ 9, digest,
        )
        .is_err()
    );
    assert_eq!(std::fs::read(&path).expect("after"), before);
}

#[test]
fn failed_durable_replacement_fences_later_admission() {
    let temp = authority_test_directory().expect("private directory");
    let path = temp.path().join("floor.json");
    let first = Digest32::of_bytes(b"first");
    let second = Digest32::of_bytes(b"second");
    let guard = IntelligenceAuthorityRollbackGuardV1::provision(
        &path, /*initial_authority_epoch*/ 1, first,
    )
    .expect("owner");
    // The fixture makes the final atomic replacement fail after temporary-file
    // synchronization. No production write path is substituted or mocked.
    std::fs::remove_file(&path).expect("remove fixture record");
    std::fs::create_dir(&path).expect("incompatible destination");
    assert!(guard.admit(/*authority_epoch*/ 2, second).is_err());
    assert!(matches!(
        guard.current(),
        Err(IntelligenceAuthorityRollbackErrorV1::Poisoned)
    ));
    assert!(matches!(
        guard.admit(/*authority_epoch*/ 1, first),
        Err(IntelligenceAuthorityRollbackErrorV1::Poisoned)
    ));
}

#[test]
fn invalid_trusted_checkpoint_does_not_create_a_lock_or_record() {
    let temp = authority_test_directory().expect("private directory");
    let path = temp.path().join("floor.json");
    for (epoch, digest) in [(0, Digest32::of_bytes(b"checkpoint")), (1, Digest32::ZERO)] {
        assert!(IntelligenceAuthorityRollbackGuardV1::provision(&path, epoch, digest).is_err());
        assert!(!path.exists());
        assert!(!temp.path().join("floor.json.lock").exists());
    }
}

#[cfg(unix)]
#[test]
fn rollback_lock_and_parent_links_fail_without_mutating_target() {
    use std::os::unix::fs::symlink;
    let temporary = authority_test_directory().expect("root");
    let root = temporary.path();
    let record = root.join("floor.json");
    let target = root.join("unrelated");
    std::fs::write(&target, b"must not change").expect("target");
    symlink(&target, root.join("floor.json.lock")).expect("lock link");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &record,
            /*initial_authority_epoch*/ 1,
            Digest32::of_bytes(b"manifest"),
        )
        .is_err()
    );
    assert_eq!(
        std::fs::read(&target).expect("target bytes"),
        b"must not change"
    );
    std::fs::remove_file(root.join("floor.json.lock")).expect("remove test link");
    let alias = root.join("alias");
    symlink(root, &alias).expect("parent link");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &alias.join("floor.json"),
            /*initial_authority_epoch*/ 1,
            Digest32::of_bytes(b"manifest"),
        )
        .is_err()
    );
    assert!(!record.exists());
}

#[test]
fn missing_witness_on_restart_is_not_bootstrapped_from_an_old_checkpoint() {
    let temp = authority_test_directory().expect("private directory");
    let path = temp.path().join("floor.json");
    let first = Digest32::of_bytes(b"first trusted minimum");
    let second = Digest32::of_bytes(b"later signed manifest");
    let guard = IntelligenceAuthorityRollbackGuardV1::provision(
        &path, /*initial_authority_epoch*/ 1, first,
    )
    .expect("explicit provisioning");
    guard.admit(/*authority_epoch*/ 2, second).expect("advance");
    drop(guard);
    std::fs::remove_file(&path).expect("lost record fixture");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &path, /*initial_authority_epoch*/ 1, first,
        )
        .is_err()
    );
    assert!(!path.exists());
    assert!(
        IntelligenceAuthorityRollbackGuardV1::provision(
            &path, /*initial_authority_epoch*/ 1, first,
        )
        .is_err()
    );
    std::fs::remove_file(temp.path().join("floor.json.lock")).expect("lost lock fixture");
    assert!(
        IntelligenceAuthorityRollbackGuardV1::open(
            &path, /*initial_authority_epoch*/ 1, first,
        )
        .is_err()
    );
    assert!(!path.exists());
}
