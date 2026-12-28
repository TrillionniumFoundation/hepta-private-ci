//! Windows recovery performs a real writable-handle file durability barrier.
use super::*;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;
use std::os::windows::fs::OpenOptionsExt;

#[test]
fn recovered_file_sync_reopens_the_read_only_owner_handle_for_flushing() {
    let directory = artifact_test_dir();
    let path = directory.path().join("record");
    write_create_only_or_exact(&path, b"durable-record").fixture("initial owner record");
    let held = open_owner_file(&path).fixture("ordinary read-only owner handle");
    assert!(held.sync_all().is_err());
    sync_recovered_owner_file(&held, &path).fixture("real recovered-file flush");
}

#[test]
fn recovered_file_sync_rejects_a_different_named_file() {
    let directory = artifact_test_dir();
    let first = directory.path().join("first");
    let second = directory.path().join("second");
    write_create_only_or_exact(&first, b"first").fixture("first owner file");
    write_create_only_or_exact(&second, b"second").fixture("second owner file");
    let held = open_owner_file(&first).fixture("retained first owner file");
    assert!(matches!(
        sync_recovered_owner_file(&held, &second),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
}

#[test]
fn recovered_file_sync_reports_indeterminate_when_write_sharing_is_denied() {
    const FILE_SHARE_READ: u32 = 0x0000_0001;
    let directory = artifact_test_dir();
    let path = directory.path().join("record");
    write_create_only_or_exact(&path, b"durable-record").fixture("initial owner record");
    let held = OpenOptions::new()
        .read(true)
        .share_mode(FILE_SHARE_READ)
        .open(&path)
        .fixture("owner read handle denies a second write open");
    assert!(matches!(
        sync_recovered_owner_file(&held, &path),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
}

#[test]
fn recovered_file_sync_rejects_same_bytes_under_a_replaced_name() {
    let directory = artifact_test_dir();
    let path = directory.path().join("record");
    let retained = directory.path().join("retained-record");
    let expected = b"same-record-bytes";
    write_create_only_or_exact(&path, expected).fixture("original owner record");
    let held = open_owner_file(&path).fixture("retain original read handle");
    fs::rename(&path, &retained).fixture("retain original object under another name");
    write_create_only_or_exact(&path, expected).fixture("different object with identical bytes");
    assert!(matches!(
        sync_recovered_owner_file(&held, &path),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
    assert_eq!(fs::read(&path).fixture("replacement bytes"), expected);
    assert_eq!(fs::read(retained).fixture("original bytes"), expected);
}

#[test]
fn recovered_file_sync_never_creates_a_missing_name() {
    let directory = artifact_test_dir();
    let path = directory.path().join("record");
    let missing = directory.path().join("missing-record");
    write_create_only_or_exact(&path, b"retained-record").fixture("original owner record");
    let held = open_owner_file(&path).fixture("retain original read handle");
    assert!(matches!(
        sync_recovered_owner_file(&held, &missing),
        Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound))
    ));
    assert!(!missing.try_exists().fixture("missing name remains absent"));
    assert_eq!(
        fs::read(path).fixture("original record remains exact"),
        b"retained-record"
    );
}
