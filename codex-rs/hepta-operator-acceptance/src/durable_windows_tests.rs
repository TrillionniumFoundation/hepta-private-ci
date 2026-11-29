use super::DirectoryHandle;
use super::FileSnapshot;
use super::open_without_following;
use super::verify_unchanged;
use crate::durable::lock_existing_sidecar;
use crate::durable::lock_sidecar;
use crate::durable::secure_hash;
use crate::durable::secure_read;
use crate::durable::write_private_atomic_replace;
use crate::durable::write_private_new;

use pretty_assertions::assert_eq;

#[test]
fn hardlinked_artifacts_are_rejected_before_reading_or_hashing() {
    let temporary = tempfile::tempdir().expect("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    std::fs::write(&artifact, b"sealed").expect("write artifact");
    std::fs::hard_link(&artifact, temporary.path().join("alias")).expect("create hardlink");

    assert!(secure_read(&artifact, /*max_bytes*/ 64).is_err());
    assert!(secure_hash(&artifact).is_err());
}

#[test]
fn hardlinks_added_after_open_are_rejected() {
    let temporary = tempfile::tempdir().expect("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    std::fs::write(&artifact, b"sealed").expect("write artifact");
    let file = open_without_following(&artifact).expect("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").expect("capture original handle");
    std::fs::hard_link(&artifact, temporary.path().join("alias")).expect("create hardlink");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}

#[test]
fn path_replacement_after_open_is_rejected() {
    let temporary = tempfile::tempdir().expect("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    std::fs::write(&artifact, b"sealed").expect("write artifact");
    let file = open_without_following(&artifact).expect("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").expect("capture original handle");
    std::fs::rename(&artifact, temporary.path().join("original")).expect("move original artifact");
    std::fs::write(&artifact, b"sealed").expect("replace artifact with the same bytes");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}

#[test]
fn durable_creation_and_replacement_preserve_exact_bytes() {
    let temporary = tempfile::tempdir().expect("temporary durable directory");
    let artifact = temporary.path().join("artifact");
    let pending = temporary.path().join("pending");
    let original = b"original\x00\xff";
    let replacement = b"replacement\x00\x80";
    write_private_new(&artifact, original).expect("durable create");
    assert_eq!(secure_read(&artifact, /*max_bytes*/ 64).unwrap(), original);
    assert!(write_private_new(&artifact, replacement).is_err());
    assert_eq!(secure_read(&artifact, /*max_bytes*/ 64).unwrap(), original);
    write_private_atomic_replace(&artifact, &pending, replacement).expect("durable replace");
    assert_eq!(
        secure_read(&artifact, /*max_bytes*/ 64).unwrap(),
        replacement
    );
    assert!(!pending.exists());
    let missing = temporary.path().join("missing");
    assert!(write_private_new(&missing.join("artifact"), original).is_err());
    assert!(!missing.exists());
}

#[test]
fn directory_sync_rejects_missing_regular_and_replaced_roots() {
    let temporary = tempfile::tempdir().expect("temporary directory identities");
    let root = temporary.path().join("owner");
    let moved = temporary.path().join("retained-owner");
    assert!(DirectoryHandle::open(&root).is_err());
    assert!(!root.exists());
    std::fs::write(&root, b"regular file").expect("write non-directory");
    assert!(DirectoryHandle::open(&root).is_err());
    std::fs::remove_file(&root).expect("remove non-directory");
    std::fs::create_dir(&root).expect("create original directory");
    let retained = DirectoryHandle::open(&root).expect("retain original directory");
    retained
        .sync_unchanged(&root)
        .expect("sync original directory");
    std::fs::rename(&root, &moved).expect("move original directory");
    std::fs::create_dir(&root).expect("create replacement directory");
    assert!(retained.sync_unchanged(&root).is_err());
    retained
        .sync_unchanged(&moved)
        .expect("sync retained directory identity");
}

#[test]
fn sidecar_lock_excludes_independent_owners_until_drop() {
    let temporary = tempfile::tempdir().expect("temporary sidecar lock");
    assert!(lock_existing_sidecar(temporary.path()).is_err());
    let owner = lock_sidecar(temporary.path()).expect("acquire owner lock");
    assert!(lock_sidecar(temporary.path()).is_err());
    assert!(lock_existing_sidecar(temporary.path()).is_err());
    drop(owner);
    let successor = lock_existing_sidecar(temporary.path()).expect("reacquire released lock");
    assert!(lock_sidecar(temporary.path()).is_err());
    drop(successor);
    drop(lock_sidecar(temporary.path()).expect("acquire next owner lock"));
}
