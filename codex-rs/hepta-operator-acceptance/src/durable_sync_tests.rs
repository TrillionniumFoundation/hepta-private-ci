use super::secure_read;
use super::write_private_atomic_replace;
use super::write_private_new;
use crate::AcceptanceError;
use crate::test_support::private_tempdir;
use pretty_assertions::assert_eq;

#[test]
fn new_and_replaced_artifacts_are_readable_after_directory_sync() -> Result<(), AcceptanceError> {
    let temporary = private_tempdir("directory synchronization");
    let path = temporary.path().join("artifact.json");
    let staging = temporary.path().join("artifact.pending");
    write_private_new(&path, b"original")?;
    assert_eq!(secure_read(&path, /*max_bytes*/ 64)?, b"original");
    write_private_atomic_replace(&path, &staging, b"replacement")?;
    assert_eq!(secure_read(&path, /*max_bytes*/ 64)?, b"replacement");
    assert!(!staging.exists());
    assert!(write_private_new(&path, b"must not overwrite").is_err());
    assert_eq!(secure_read(&path, /*max_bytes*/ 64)?, b"replacement");
    Ok(())
}

#[test]
fn missing_parent_rejects_publication_without_creating_paths() -> Result<(), AcceptanceError> {
    let temporary = private_tempdir("missing directory synchronization");
    let missing = temporary.path().join("absent");
    let path = missing.join("artifact.json");
    let error = write_private_new(&path, b"must not be published")
        .expect_err("missing parent must not be acknowledged");
    assert!(
        matches!(error, AcceptanceError::Io(error) if error.kind() == std::io::ErrorKind::NotFound)
    );
    assert!(!missing.exists());
    assert!(!path.exists());
    assert_eq!(std::fs::read_dir(temporary.path())?.count(), 0);
    Ok(())
}

#[cfg(windows)]
#[test]
fn directory_sharing_failure_prevents_publication_without_side_effects()
-> Result<(), AcceptanceError> {
    use std::os::windows::fs::OpenOptionsExt;
    let temporary = private_tempdir("exclusive directory handle");
    let path = temporary.path().join("artifact.json");
    let sentinel = temporary.path().join("sentinel");
    write_private_new(&sentinel, b"existing owner data")?;
    let blocker = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .custom_flags(0x0200_0000)
        .open(temporary.path())?;
    assert!(matches!(
        write_private_new(&path, b"new artifact"),
        Err(AcceptanceError::Io(_))
    ));
    drop(blocker);
    assert!(!path.exists());
    assert_eq!(
        secure_read(&sentinel, /*max_bytes*/ 64)?,
        b"existing owner data"
    );
    assert_eq!(std::fs::read_dir(temporary.path())?.count(), 1);
    write_private_new(&path, b"new artifact")?;
    assert_eq!(secure_read(&path, /*max_bytes*/ 64)?, b"new artifact");
    Ok(())
}
