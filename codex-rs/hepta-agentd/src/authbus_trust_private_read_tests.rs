use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use tempfile::TempDir;

use super::read_validated_private_owner_file;
use super::validate_private_owner_file;

const MAXIMUM_BYTES: u64 = 16_384;

const ORIGINAL_BYTES: &[u8] = b"retained owner-controlled bytes";

fn private_fixture() -> (TempDir, PathBuf, PathBuf) {
    let directory = TempDir::new().expect("private fixture root");
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private root mode");
    let home = directory
        .path()
        .canonicalize()
        .expect("canonical fixture root");
    let path = home.join("owner.json");
    std::fs::write(&path, ORIGINAL_BYTES).expect("original owner file");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("private file mode");
    (directory, home, path)
}

// rustix exposes mkfifoat on Linux. The other reader regressions exercise the
// same production implementation on every Unix target.
#[cfg(target_os = "linux")]
#[test]
fn fifo_replacement_after_validation_is_rejected_without_a_writer() {
    use std::os::unix::fs::FileTypeExt;

    let (_directory, home, path) = private_fixture();
    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("validate the original regular file");
    assert_eq!(
        read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).expect("read original"),
        ORIGINAL_BYTES
    );
    let retained = home.join("retained-original.json");
    std::fs::rename(&path, &retained).expect("retain the validated inode");
    rustix::fs::mkfifoat(
        rustix::fs::CWD,
        &path,
        rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
    )
    .expect("replace the validated dentry with a real FIFO");
    assert!(
        std::fs::symlink_metadata(&path)
            .expect("FIFO metadata")
            .file_type()
            .is_fifo()
    );

    // No writer is opened. A blocking open would stall this unchanged test
    // budget; the production open must return before checking the descriptor.
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());
    assert!(validate_private_owner_file(&path, &home, MAXIMUM_BYTES).is_err());
    assert!(
        std::fs::symlink_metadata(&path)
            .expect("FIFO remains")
            .file_type()
            .is_fifo()
    );
    assert_eq!(
        std::fs::read(&retained).expect("original remains"),
        ORIGINAL_BYTES
    );
}

#[test]
fn same_bytes_new_inode_and_symlink_replacements_are_rejected() {
    let (_directory, home, path) = private_fixture();
    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("validate the original regular file");
    assert_eq!(
        read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).expect("read original"),
        ORIGINAL_BYTES
    );
    let retained = home.join("retained-original.json");
    std::fs::rename(&path, &retained).expect("retain the original inode");
    std::fs::write(&path, ORIGINAL_BYTES).expect("same-byte replacement");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("same private mode");
    let replacement = std::fs::symlink_metadata(&path).expect("replacement inode");
    assert_ne!(
        (before.dev(), before.ino()),
        (replacement.dev(), replacement.ino())
    );
    assert_eq!(
        std::fs::read(&path).expect("replacement bytes"),
        ORIGINAL_BYTES
    );
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());

    std::fs::remove_file(&path).expect("remove replacement only");
    std::os::unix::fs::symlink(&retained, &path).expect("symlink at the validated dentry");
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());
    assert!(validate_private_owner_file(&path, &home, MAXIMUM_BYTES).is_err());
    assert_eq!(
        std::fs::read(&retained).expect("original is untouched"),
        ORIGINAL_BYTES
    );

    std::fs::remove_file(&path).expect("remove fixture symlink");
    std::fs::rename(&retained, &path).expect("restore the original file");
    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("freshly validate restored inode");
    assert_eq!(
        read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES)
            .expect("read restored file"),
        ORIGINAL_BYTES
    );
}

#[test]
fn hardlinks_mode_and_size_drift_are_rejected() {
    let (_directory, home, path) = private_fixture();
    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("validate the original regular file");
    let alias = home.join("linked-owner.json");
    std::fs::hard_link(&path, &alias).expect("add a hardlink after validation");
    assert_eq!(
        std::fs::symlink_metadata(&path)
            .expect("linked file")
            .nlink(),
        2
    );
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());
    assert!(validate_private_owner_file(&path, &home, MAXIMUM_BYTES).is_err());
    assert_eq!(
        std::fs::read(&alias).expect("hardlink target is untouched"),
        ORIGINAL_BYTES
    );
    std::fs::remove_file(&alias).expect("remove fixture hardlink");

    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("fresh private inode validation");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o644))
        .expect("make the validated file public");
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());
    assert!(validate_private_owner_file(&path, &home, MAXIMUM_BYTES).is_err());
    assert_eq!(
        std::fs::read(&path).expect("mode rejection does not write"),
        ORIGINAL_BYTES
    );
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("restore private mode");

    let before = validate_private_owner_file(&path, &home, MAXIMUM_BYTES)
        .expect("fresh bounded file validation");
    let oversized = vec![b'x'; usize::try_from(MAXIMUM_BYTES + 1).expect("bounded fixture size")];
    std::fs::write(&path, &oversized).expect("grow after validation");
    assert!(read_validated_private_owner_file(&path, &before, MAXIMUM_BYTES).is_err());
    assert!(validate_private_owner_file(&path, &home, MAXIMUM_BYTES).is_err());
    assert_eq!(
        std::fs::read(&path).expect("size rejection does not write"),
        oversized
    );
}
