use super::read_private_state_child;
use crate::create_private_state_child;
use crate::create_private_state_directory;
use crate::same_file_handles;
use pretty_assertions::assert_eq;
use std::io::Write;

#[test]
fn bounded_private_read_retains_exact_identity_and_rejects_oversize() -> std::io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = create_private_state_directory(&root)?;
    let mut written = create_private_state_child(&directory, "checkpoint")?;
    written.write_all(b"retained")?;
    written.sync_all()?;
    let (read, bytes) =
        read_private_state_child(&directory, "checkpoint", /*maximum_bytes*/ 8)?;
    assert_eq!(bytes, b"retained");
    assert!(same_file_handles(&written, &read)?);
    assert!(read_private_state_child(&directory, "checkpoint", /*maximum_bytes*/ 7).is_err());
    assert_eq!(std::fs::read(root.join("checkpoint"))?, b"retained");
    Ok(())
}

#[test]
fn bounded_private_read_does_not_create_missing_state() -> std::io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = create_private_state_directory(&root)?;
    assert!(read_private_state_child(&directory, "missing", /*maximum_bytes*/ 4096).is_err());
    assert!(std::fs::read_dir(root)?.next().is_none());
    Ok(())
}

#[test]
fn bounded_private_read_rejects_a_hard_link_without_changing_bytes() -> std::io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = create_private_state_directory(&root)?;
    let mut written = create_private_state_child(&directory, "checkpoint")?;
    written.write_all(b"retained")?;
    written.sync_all()?;
    std::fs::hard_link(root.join("checkpoint"), root.join("alias"))?;
    assert!(read_private_state_child(&directory, "checkpoint", /*maximum_bytes*/ 4096).is_err());
    assert_eq!(std::fs::read(root.join("checkpoint"))?, b"retained");
    Ok(())
}
