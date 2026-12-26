use super::lock_existing_sidecar;
use super::lock_sidecar;

fn private_root() -> tempfile::TempDir {
    let root = tempfile::tempdir().expect("private sidecar test directory");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .expect("make sidecar root private");
    }
    root
}

#[test]
fn sidecar_guard_excludes_new_and_existing_owners_until_drop() {
    let root = private_root();
    let writer = lock_sidecar(root.path()).expect("first writer owns the sidecar");

    assert!(lock_sidecar(root.path()).is_err());
    assert!(lock_existing_sidecar(root.path()).is_err());
    writer
        .verify_current(root.path())
        .expect("failed contenders leave the original lock current");

    drop(writer);
    let reader = lock_existing_sidecar(root.path()).expect("reopen after writer drops");
    assert!(lock_sidecar(root.path()).is_err());
    assert!(lock_existing_sidecar(root.path()).is_err());
    reader
        .verify_current(root.path())
        .expect("existing-only owner retains the same sidecar");

    drop(reader);
    lock_sidecar(root.path()).expect("the final guard releases its OS lock");
}

#[test]
fn sidecar_guards_for_distinct_directories_do_not_share_a_process_lock() {
    let left = private_root();
    let right = private_root();
    let left_owner = lock_sidecar(left.path()).expect("left owner");
    let right_owner = lock_sidecar(right.path()).expect("independent right owner");

    assert!(lock_existing_sidecar(left.path()).is_err());
    assert!(lock_existing_sidecar(right.path()).is_err());
    drop(left_owner);

    let left_reopened = lock_existing_sidecar(left.path()).expect("released left owner");
    assert!(lock_sidecar(right.path()).is_err());
    right_owner
        .verify_current(right.path())
        .expect("reopening another directory leaves right owner current");
    left_reopened
        .verify_current(left.path())
        .expect("the independent reopened owner is current");
}
