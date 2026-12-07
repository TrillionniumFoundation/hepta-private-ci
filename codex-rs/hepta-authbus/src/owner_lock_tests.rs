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
