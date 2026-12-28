//! Windows recovery performs a real writable-handle file durability barrier.
use super::*;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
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
