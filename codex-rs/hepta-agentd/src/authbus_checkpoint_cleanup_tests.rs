use std::fs;
use std::io::ErrorKind;
use std::os::unix::fs::symlink;
use std::path::Path;
use std::path::PathBuf;

use pretty_assertions::assert_eq;

use super::CheckpointDocument;
use super::ReplayCheckpoint;
use super::write_private_atomic;
use crate::AgentdError;
use codex_hepta_types::Digest32;

fn temporary_path(path: &Path, generation: u64) -> PathBuf {
    let name = path.file_name().unwrap().to_str().unwrap();
    path.parent()
        .unwrap()
        .join(format!(".{name}.{}.{generation}.tmp", std::process::id(),))
}

#[test]
fn checkpoint_create_collision_preserves_existing_regular_temporary()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("checkpoint.json");
    let original = ReplayCheckpoint {
        generation: 1,
        digest: Digest32::of_bytes(b"original checkpoint"),
    };
    write_private_atomic(&path, "checkpoint-cleanup-owner", original)?;
    let before = fs::read(&path)?;
    let next = ReplayCheckpoint {
        generation: 2,
        digest: Digest32::of_bytes(b"next checkpoint"),
    };
    let temporary = temporary_path(&path, next.generation);
    let retained = b"pre-existing temporary belongs to a different attempt".to_vec();
    fs::write(&temporary, &retained)?;

    let result = write_private_atomic(&path, "checkpoint-cleanup-owner", next);

    assert!(
        matches!(result, Err(AgentdError::Io(error)) if error.kind() == ErrorKind::AlreadyExists)
    );
    assert_eq!(fs::read(&path)?, before);
    assert_eq!(fs::read(&temporary).ok(), Some(retained));
    Ok(())
}

#[test]
fn checkpoint_create_collision_preserves_existing_symlink_temporary()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("checkpoint.json");
    let original = ReplayCheckpoint {
        generation: 1,
        digest: Digest32::of_bytes(b"original checkpoint"),
    };
    write_private_atomic(&path, "checkpoint-cleanup-owner", original)?;
    let before = fs::read(&path)?;
    let next = ReplayCheckpoint {
        generation: 2,
        digest: Digest32::of_bytes(b"next checkpoint"),
    };
    let temporary = temporary_path(&path, next.generation);
    let other = directory.path().join("other-attempt-material.bin");
    let retained = b"unrelated retained material".to_vec();
    fs::write(&other, &retained)?;
    symlink(&other, &temporary)?;

    let result = write_private_atomic(&path, "checkpoint-cleanup-owner", next);

    assert!(
        matches!(result, Err(AgentdError::Io(error)) if error.kind() == ErrorKind::AlreadyExists)
    );
    assert_eq!(fs::read(&path)?, before);
    assert_eq!(fs::read_link(&temporary).ok(), Some(other.clone()));
    assert_eq!(fs::read(&other)?, retained);
    Ok(())
}

#[test]
fn checkpoint_created_temporary_keeps_success_and_post_create_error_cleanup()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("checkpoint.json");
    let next = ReplayCheckpoint {
        generation: 2,
        digest: Digest32::of_bytes(b"next checkpoint"),
    };
    let temporary = temporary_path(&path, next.generation);
    write_private_atomic(&path, "checkpoint-cleanup-owner", next)?;
    let expected = CheckpointDocument {
        schema_version: super::CHECKPOINT_SCHEMA_VERSION,
        agent_id: "checkpoint-cleanup-owner".to_owned(),
        generation: next.generation,
        digest: next.digest.to_string(),
    };
    assert_eq!(fs::read(&path)?, serde_json::to_vec(&expected)?);
    assert!(!temporary.try_exists()?);

    // This helper-level I/O failure occurs after create_new succeeds. It is
    // not an admitted checkpoint or an authorization fixture.
    let blocked = directory.path().join("blocked.json");
    fs::create_dir(&blocked)?;
    let owned_temporary = temporary_path(&blocked, next.generation);
    let result = write_private_atomic(&blocked, "checkpoint-cleanup-owner", next);
    assert!(matches!(result, Err(AgentdError::Io(_))));
    assert!(!owned_temporary.try_exists()?);
    assert!(blocked.is_dir());
    assert_eq!(fs::read_dir(&blocked)?.count(), 0);
    Ok(())
}
