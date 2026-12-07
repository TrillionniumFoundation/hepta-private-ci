use super::*;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::symlink;
use std::process::Command;

#[test]
fn relative_open_is_private_identity_checked_and_directory_durable() {
    let temp = tempfile::tempdir().expect("tempdir");
    let canonical = temp.path().canonicalize().expect("canonical temp");
    let opened =
        open_or_create_private_mutable_file_v1(&canonical, "owner.journal").expect("secure create");
    assert!(opened.created);
    let metadata = opened.file.metadata().expect("private file metadata");
    assert_eq!(metadata.mode() & 0o077, 0);
    assert_eq!(metadata.nlink(), 1);
    assert_ne!(opened.identity.inode, 0);
    assert!(!opened.identity.path_binding_digest.is_zero());
    let reopened =
        open_or_create_private_mutable_file_v1(&canonical, "owner.journal").expect("secure reopen");
    assert!(!reopened.created);
    assert_eq!(opened.identity, reopened.identity);
}

#[test]
fn final_component_symlink_is_rejected() {
    let temp = tempfile::tempdir().expect("tempdir");
    let canonical = temp.path().canonicalize().expect("canonical temp");
    std::fs::write(canonical.join("target"), b"target").expect("target");
    symlink("target", canonical.join("owner.journal")).expect("symlink");
    assert!(open_or_create_private_mutable_file_v1(&canonical, "owner.journal").is_err());
}

#[test]
fn noncanonical_parent_and_path_names_are_rejected() {
    let temp = tempfile::tempdir().expect("tempdir");
    let canonical = temp.path().canonicalize().expect("canonical temp");
    assert!(open_or_create_private_mutable_file_v1(&canonical, "../escape").is_err());
    assert!(open_or_create_private_mutable_file_v1(&canonical, "a/b").is_err());
    assert!(open_or_create_private_mutable_file_v1(&canonical.join("."), "owner").is_err());
}

#[test]
fn hard_link_is_rejected_before_mutable_owner_writes() -> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let canonical = temp.path().canonicalize()?;
    let target = canonical.join("target");
    let sentinel = b"original journal bytes and incomplete tail";
    std::fs::write(&target, sentinel)?;
    std::fs::hard_link(&target, canonical.join("owner.journal"))?;
    assert!(matches!(
        open_or_create_private_mutable_file_v1(&canonical, "owner.journal"),
        Err(SecureMutableFileErrorV1::NotRegular)
    ));
    assert_eq!(std::fs::read(&target)?, sentinel);
    assert_eq!(std::fs::read(canonical.join("owner.journal"))?, sentinel);
    Ok(())
}

#[test]
fn fifo_is_rejected_without_waiting_for_a_peer() -> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let canonical = temp.path().canonicalize()?;
    let fifo = canonical.join("owner.journal");
    // Rustix's *at FIFO APIs exclude Darwin; the POSIX utility creates the
    // same real filesystem object on every Unix qualification host.
    let status = Command::new("mkfifo")
        .arg("-m")
        .arg("600")
        .arg(&fifo)
        .status()?;
    assert!(status.success(), "mkfifo must create the real FIFO fixture");
    assert!(std::fs::symlink_metadata(&fifo)?.file_type().is_fifo());
    assert!(matches!(
        open_or_create_private_mutable_file_v1(&canonical, "owner.journal"),
        Err(SecureMutableFileErrorV1::NotRegular)
    ));
    Ok(())
}
