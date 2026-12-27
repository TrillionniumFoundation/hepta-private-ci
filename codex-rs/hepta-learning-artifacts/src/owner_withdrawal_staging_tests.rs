//! Real private staging files: prefix recovery never reopens with truncation.

use super::*;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;

use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

#[test]
fn complete_staging_preserves_the_private_inode_and_appends_only_the_missing_suffix() {
    let directory = artifact_test_dir();
    let path = directory.path().join(NEXT);
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(&path)
        .fixture("create the real original private staging inode");
    file.write_all(b"original-")
        .fixture("persist an interrupted prefix");
    file.sync_all().fixture("sync the original prefix");
    let before = file.metadata().fixture("original inode");
    drop(file);

    complete_staging(&path, b"original-complete").fixture("complete the same owned prefix");
    let after = fs::metadata(&path).fixture("completed inode");
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
    assert_eq!(after.nlink(), 1);
    assert_eq!(after.mode() & 0o777, 0o600);
    assert_eq!(
        fs::read(&path).fixture("complete original bytes"),
        b"original-complete"
    );

    complete_staging(&path, b"original-complete").fixture("exact complete retry");
    assert_eq!(
        (
            fs::metadata(&path).fixture("retry inode").dev(),
            fs::metadata(&path).fixture("retry inode").ino()
        ),
        (before.dev(), before.ino())
    );
    assert_eq!(fs::read(&path).fixture("retry bytes"), b"original-complete");
}

#[test]
fn complete_staging_refuses_a_held_file_lock_and_a_foreign_prefix_without_writing() {
    let directory = artifact_test_dir();
    let path = directory.path().join(PENDING);
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(&path)
        .fixture("create private pending intent");
    file.write_all(b"prefix").fixture("write pending bytes");
    file.sync_all().fixture("sync pending bytes");
    file.try_lock().fixture("hold the actual staging lock");
    assert!(matches!(
        complete_staging(&path, b"prefix-complete"),
        Err(ArtifactOwnerHostError::WriterFenceBusy)
    ));
    assert_eq!(fs::read(&path).fixture("locked bytes unchanged"), b"prefix");
    file.unlock().fixture("release only this test's lock");
    drop(file);
    assert!(matches!(
        complete_staging(&path, b"foreign-complete"),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(
        fs::read(&path).fixture("foreign prefix not repaired"),
        b"prefix"
    );
    complete_staging(&path, b"prefix-complete").fixture("exact prefix may resume");
    assert_eq!(fs::read(&path).fixture("resumed bytes"), b"prefix-complete");
}

#[test]
fn complete_staging_refuses_aliases_and_insecure_files_without_touching_their_bytes() {
    for attack in ["symlink", "hardlink", "permissions"] {
        let directory = artifact_test_dir();
        let target = directory.path().join("retained-original");
        let path = directory.path().join(NEXT);
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o600)
            .open(&target)
            .fixture("create private original bytes");
        file.write_all(b"prefix").fixture("write original prefix");
        file.sync_all().fixture("sync original prefix");
        drop(file);
        match attack {
            "symlink" => {
                std::os::unix::fs::symlink(&target, &path).fixture("actual symbolic alias")
            }
            "hardlink" => fs::hard_link(&target, &path).fixture("actual second hard link"),
            "permissions" => {
                fs::rename(&target, &path).fixture("move the original file");
                fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o644))
                    .fixture("make the original file non-private");
            }
            _ => unreachable!("listed physical boundary"),
        }
        assert!(matches!(
            complete_staging(&path, b"prefix-complete"),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
        assert_eq!(
            fs::read(&path).fixture("rejected path bytes remain"),
            b"prefix"
        );
        if attack != "permissions" {
            assert_eq!(
                fs::read(&target).fixture("original target remains"),
                b"prefix"
            );
        }
    }
}

#[test]
fn complete_staging_rejects_both_byte_bounds_before_creation_or_truncation() {
    let directory = artifact_test_dir();
    let path = directory.path().join(NEXT);
    assert!(matches!(
        complete_staging(&path, &vec![b'x'; LIMIT + 1]),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    assert!(!path.exists());

    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(&path)
        .fixture("create real oversized staging file");
    file.set_len((LIMIT + 1) as u64)
        .fixture("exceed the actual old 8 MiB bound");
    file.sync_all().fixture("sync oversized physical length");
    drop(file);
    let before = fs::metadata(&path).fixture("oversized inode");
    assert!(matches!(
        complete_staging(&path, b"replacement"),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    let after = fs::metadata(&path).fixture("retained oversized inode");
    assert_eq!(after.len(), (LIMIT + 1) as u64);
    assert_eq!((after.dev(), after.ino()), (before.dev(), before.ino()));
}
