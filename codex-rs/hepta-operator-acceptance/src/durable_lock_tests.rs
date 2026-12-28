use crate::AcceptanceError;
use crate::test_support::private_tempdir;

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
