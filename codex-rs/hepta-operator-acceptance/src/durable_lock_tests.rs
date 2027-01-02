use crate::AcceptanceError;
use crate::test_support::TestMust;
use crate::test_support::private_tempdir;
use pretty_assertions::assert_eq;

use super::SIDECAR_LOCK_FILE;
use super::lock_existing_sidecar;
use super::lock_sidecar;
use super::write_private_new;

#[test]
fn sidecar_writer_lock_rejects_second_writer_and_releases_on_drop()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = private_tempdir("durable sidecar lock fixture");
    let first = lock_sidecar(directory.path())?;
    first.verify_current(directory.path())?;
    assert!(matches!(
        lock_sidecar(directory.path()),
        Err(AcceptanceError::Invalid(message))
            if message.contains("holds the sidecar lock")
    ));
    assert!(matches!(
        lock_existing_sidecar(directory.path()),
        Err(AcceptanceError::Invalid(message))
            if message.contains("holds the sidecar lock")
    ));
    drop(first);
    let next = lock_existing_sidecar(directory.path())?;
    next.verify_current(directory.path())?;
    Ok(())
}

#[test]
fn existing_sidecar_verification_never_creates_a_missing_lock()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = private_tempdir("durable sidecar lock fixture");
    assert!(matches!(
        lock_existing_sidecar(directory.path()),
        Err(AcceptanceError::Invalid(message))
            if message.contains("requires the existing sidecar lock")
    ));
    assert!(!directory.path().join(SIDECAR_LOCK_FILE).exists());
    assert_eq!(std::fs::read_dir(directory.path())?.count(), 0);
    Ok(())
}

#[test]
fn distinct_owner_directories_have_independent_writer_locks()
-> Result<(), Box<dyn std::error::Error>> {
    let first_directory = private_tempdir("durable sidecar lock fixture");
    let second_directory = private_tempdir("durable sidecar lock fixture");
    let first = lock_sidecar(first_directory.path())?;
    let second = lock_sidecar(second_directory.path())?;
    first.verify_current(first_directory.path())?;
    second.verify_current(second_directory.path())?;
    assert!(first.verify_current(second_directory.path()).is_err());
    Ok(())
}

#[test]
fn held_sidecar_verification_allows_durable_owner_artifact_creation()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = private_tempdir("durable sidecar lock fixture");
    let lock = lock_sidecar(directory.path())?;
    write_private_new(
        &directory.path().join("owner-state.json"),
        b"{\"generation\":1}",
    )?;
    lock.verify_current(directory.path())?;
    Ok(())
}

#[cfg(unix)]
#[test]
fn held_sidecar_verification_rejects_a_replaced_live_lock_path()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = private_tempdir("durable sidecar lock fixture");
    let lock = lock_sidecar(directory.path())?;
    let path = directory.path().join(SIDECAR_LOCK_FILE);
    std::fs::rename(&path, directory.path().join("detached-writer-lock"))?;
    write_private_new(&path, b"")?;
    assert!(lock.verify_current(directory.path()).is_err());
    Ok(())
}

#[cfg(unix)]
#[test]
fn held_sidecar_verification_rejects_an_additional_hard_link()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = private_tempdir("durable sidecar lock fixture");
    let lock = lock_sidecar(directory.path())?;
    std::fs::hard_link(
        directory.path().join(SIDECAR_LOCK_FILE),
        directory.path().join("aliased-writer-lock"),
    )?;
    assert!(lock.verify_current(directory.path()).is_err());
    Ok(())
}

fn private_root() -> tempfile::TempDir {
    private_tempdir("private sidecar test directory")
}

#[test]
fn sidecar_guard_excludes_new_and_existing_owners_until_drop() {
    let root = private_root();
    let writer = lock_sidecar(root.path()).must("first writer owns the sidecar");

    assert!(lock_sidecar(root.path()).is_err());
    assert!(lock_existing_sidecar(root.path()).is_err());
    writer
        .verify_current(root.path())
        .must("failed contenders leave the original lock current");

    drop(writer);
    let reader = lock_existing_sidecar(root.path()).must("reopen after writer drops");
    assert!(lock_sidecar(root.path()).is_err());
    assert!(lock_existing_sidecar(root.path()).is_err());
    reader
        .verify_current(root.path())
        .must("existing-only owner retains the same sidecar");

    drop(reader);
    lock_sidecar(root.path()).must("the final guard releases its OS lock");
}

#[test]
fn sidecar_guards_for_distinct_directories_do_not_share_a_process_lock() {
    let left = private_root();
    let right = private_root();
    let left_owner = lock_sidecar(left.path()).must("left owner");
    let right_owner = lock_sidecar(right.path()).must("independent right owner");

    assert!(lock_existing_sidecar(left.path()).is_err());
    assert!(lock_existing_sidecar(right.path()).is_err());
    drop(left_owner);

    let left_reopened = lock_existing_sidecar(left.path()).must("released left owner");
    assert!(lock_sidecar(right.path()).is_err());
    right_owner
        .verify_current(right.path())
        .must("reopening another directory leaves right owner current");
    left_reopened
        .verify_current(left.path())
        .must("the independent reopened owner is current");
}
