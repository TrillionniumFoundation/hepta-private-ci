use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::AuthorityOwnerLock;
use super::validate_owner_path;
use crate::AuthBusAuthorityError;

#[test]
fn replacement_with_identical_bytes_is_not_the_locked_owner_file() {
    let root = TempDir::new().expect("private owner root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("private root mode");
    let root = root.path().canonicalize().expect("canonical owner root");
    let database = root.join("authority.sqlite");
    let lock = AuthorityOwnerLock::acquire(&database, "owner-test").expect("real held flock");
    let path = root.join(".authority.sqlite.authbus-owner.lock");
    let uid = std::fs::metadata(&root)
        .expect("private root metadata")
        .uid();
    validate_owner_path(&lock._file, &path, uid).expect("descriptor matches named owner");
    let original = std::fs::read(&path).expect("owner record");
    std::fs::rename(&path, root.join("retained-original.lock")).expect("retain locked inode");
    std::fs::write(&path, &original).expect("same-byte replacement inode");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("same private mode");
    let opened = lock._file.metadata().expect("held inode");
    let named = std::fs::symlink_metadata(&path).expect("replacement inode");
    assert_eq!(std::fs::read(&path).expect("same record bytes"), original);
    assert_eq!(
        (opened.nlink(), named.nlink(), opened.uid(), named.uid()),
        (1, 1, uid, uid)
    );
    assert_ne!((opened.dev(), opened.ino()), (named.dev(), named.ino()));
    assert!(matches!(
        validate_owner_path(&lock._file, &path, uid),
        Err(AuthBusAuthorityError::OwnerLockUnavailable)
    ));
    std::fs::remove_file(&path).expect("remove replacement only");
    std::fs::rename(root.join("retained-original.lock"), &path)
        .expect("restore original fixture dentry");
    validate_owner_path(&lock._file, &path, uid).expect("same held inode accepted again");
}

#[test]
fn symlink_owner_lock_is_rejected_without_touching_its_target() {
    let directory = TempDir::new().expect("private owner root");
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private root mode");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical owner root");
    let database = root.join("authority.sqlite");
    let lock_path = root.join(".authority.sqlite.authbus-owner.lock");
    let target = root.join("unrelated-private-file");
    let original: &[u8] = b"do not replace or truncate this target";
    std::fs::write(&target, original).expect("unrelated target");
    std::fs::set_permissions(&target, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("private target mode");
    let before = std::fs::symlink_metadata(&target).expect("target metadata");
    std::os::unix::fs::symlink(&target, &lock_path).expect("symlink in owner-lock position");

    assert!(AuthorityOwnerLock::acquire(&database, "symlink-owner-test").is_err());
    let after = std::fs::symlink_metadata(&target).expect("target remains");
    assert_eq!(std::fs::read(&target).expect("unmodified target"), original);
    assert_eq!(
        (after.dev(), after.ino(), after.nlink(), after.mode()),
        (before.dev(), before.ino(), 1, before.mode())
    );
    assert!(
        std::fs::symlink_metadata(&lock_path)
            .expect("symlink remains")
            .is_symlink()
    );
    assert!(!database.exists());
}

#[test]
fn hardlinked_owner_lock_is_rejected_without_touching_its_target() {
    let directory = TempDir::new().expect("private owner root");
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private root mode");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical owner root");
    let database = root.join("authority.sqlite");
    let lock_path = root.join(".authority.sqlite.authbus-owner.lock");
    let target = root.join("unrelated-private-file");
    let original: &[u8] = b"do not replace or truncate this target";
    std::fs::write(&target, original).expect("unrelated target");
    std::fs::set_permissions(&target, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("private target mode");
    std::fs::hard_link(&target, &lock_path).expect("hardlink in owner-lock position");
    let before = std::fs::symlink_metadata(&target).expect("linked target metadata");
    assert_eq!(before.nlink(), 2);

    assert!(matches!(
        AuthorityOwnerLock::acquire(&database, "hardlink-owner-test"),
        Err(AuthBusAuthorityError::OwnerLockUnavailable)
    ));
    let after = std::fs::symlink_metadata(&target).expect("target remains");
    let named = std::fs::symlink_metadata(&lock_path).expect("lock path remains");
    assert_eq!(std::fs::read(&target).expect("unmodified target"), original);
    assert_eq!(
        (after.dev(), after.ino(), after.nlink(), after.mode()),
        (before.dev(), before.ino(), 2, before.mode())
    );
    assert_eq!(
        (named.dev(), named.ino(), named.nlink()),
        (after.dev(), after.ino(), 2)
    );
    assert!(!database.exists());
}
