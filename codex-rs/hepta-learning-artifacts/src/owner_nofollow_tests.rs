//! Ordinary no-follow reads retain the separate exact terminal-pair policy.
use super::*;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;

#[test]
fn immutable_record_reader_rejects_hard_links_and_symbolic_links() {
    use std::os::unix::fs::symlink;

    let directory = artifact_test_dir();
    let original = directory.path().join("record");
    let alias = directory.path().join("alias");
    write_create_only_or_exact(&original, b"immutable-record").fixture("write immutable record");
    read_small_record(&original, MAX_SMALL_RECORD_BYTES).fixture("regular record");
    fs::hard_link(&original, &alias).fixture("create hard link");
    assert!(matches!(
        read_small_record(&alias, MAX_SMALL_RECORD_BYTES),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
    fs::remove_file(&alias).fixture("remove hard link");
    symlink(&original, &alias).fixture("create symbolic link");
    assert!(read_small_record(&alias, MAX_SMALL_RECORD_BYTES).is_err());
    assert!(open_owner_file_read_only(&alias).is_err());
}

#[test]
fn the_reserved_two_link_terminal_remains_readable_only_at_its_boundary() {
    let directory = artifact_test_dir();
    let installed = directory.path().join("record.retired");
    let staging = installed.with_extension("retiring");
    write_create_only_or_exact(&installed, b"complete-terminal").fixture("write terminal");
    fs::hard_link(&installed, &staging).fixture("reserved complete terminal pair");
    let (_, bytes) = file_boundary::open_terminal_record(&installed, MAX_SMALL_RECORD_BYTES)
        .fixture("exact terminal pair remains readable");
    assert_eq!(bytes, b"complete-terminal");
    assert!(matches!(
        read_small_record(&installed, MAX_SMALL_RECORD_BYTES),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
}
