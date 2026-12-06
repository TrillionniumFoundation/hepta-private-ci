use std::os::unix::fs::symlink;

use pretty_assertions::assert_eq;

use super::*;
use crate::owner::transaction::OwnerDurableStoreV1;
use crate::test_support::TestDir;

#[test]
fn retained_root_rejects_symlink_ancestors_and_duplicate_final_files() {
    let directory = TestDir::new();
    let store =
        CapabilityOwnerDurableStoreV1::open(directory.0.join("store")).expect("capability store");
    store
        .write_new(Path::new("host/requests/first.req"), b"first")
        .expect("first create-only write");
    assert!(
        store
            .write_new(Path::new("host/requests/first.req"), b"changed")
            .is_err()
    );

    let outside = directory.0.join("outside");
    std::fs::create_dir(&outside).expect("outside directory");
    symlink(&outside, directory.0.join("store/host/link")).expect("symlink");
    assert!(matches!(
        store.write_new(Path::new("host/link/escape.req"), b"escape"),
        Err(OwnerJournalError::InvalidPath)
    ));
    assert!(!outside.join("escape.req").exists());
}

#[test]
fn capability_profile_is_explicit() {
    #[cfg(target_os = "linux")]
    assert_eq!(
        owner_capability_store_profile_v1(),
        OwnerCapabilityStoreProfileV1::LinuxOpenat2
    );
    #[cfg(not(target_os = "linux"))]
    assert!(!owner_capability_store_profile_v1().production_qualified());
}

#[test]
fn retained_root_keeps_file_operations_on_the_opened_directory() {
    let directory = TestDir::new();
    let root = directory.0.join("store");
    let retained = directory.0.join("retained");
    let decoy = directory.0.join("decoy");
    let store = CapabilityOwnerDurableStoreV1::open(&root).expect("capability store");
    let root = store.root().to_path_buf();
    let relative = Path::new("host/requests/first.req");
    store
        .write_new(relative, b"original")
        .expect("retained file");

    std::fs::rename(&root, &retained).expect("move retained root");
    std::fs::create_dir_all(decoy.join("host/requests")).expect("owned decoy directory");
    std::fs::write(decoy.join(relative), b"ambient!").expect("owned decoy file");
    symlink(&decoy, &root).expect("replace ambient root with owned symlink");

    assert_eq!(
        store
            .read_optional(relative, 8)
            .expect("read through retained root"),
        Some(b"original".to_vec())
    );
    assert!(matches!(
        store.sync_exact(relative, b"modified"),
        Err(OwnerJournalError::ReplayConflict)
    ));
    store
        .sync_exact(relative, b"original")
        .expect("sync the verified retained file");
    assert_eq!(
        std::fs::read(retained.join(relative)).expect("retained bytes"),
        b"original"
    );
    assert_eq!(
        std::fs::read(decoy.join(relative)).expect("decoy bytes"),
        b"ambient!"
    );

    let second = Path::new("host/requests/second.req");
    store
        .write_new(second, b"second")
        .expect("create through retained root");
    assert_eq!(
        std::fs::read(retained.join(second)).expect("second retained file"),
        b"second"
    );
    assert!(!decoy.join(second).exists());
    assert!(
        std::fs::symlink_metadata(&root)
            .expect("ambient alias remains")
            .file_type()
            .is_symlink()
    );
}

#[test]
fn exact_replay_resynchronizes_after_indeterminate_namespace_sync() {
    let directory = TestDir::new();
    let root = directory.0.join("store");
    let store = CapabilityOwnerDurableStoreV1::open(&root).expect("capability store");
    let root = store.root().to_path_buf();
    let relative = Path::new("host/requests/retry.req");
    let marker = root.join(relative);
    let parent = root.join("host/requests");

    crate::durability::fail_directory_sync_once_after_file_exists(&parent, &marker);
    assert!(matches!(
        store.write_new(relative, b"correct!"),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::Indeterminate(_)
        ))
    ));
    assert_eq!(
        store
            .read_optional(relative, 8)
            .expect("read created file after indeterminate sync"),
        Some(b"correct!".to_vec())
    );
    assert!(matches!(
        store.write_new(relative, b"altered!"),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::ExistingTarget
        ))
    ));

    crate::durability::fail_directory_sync_once_after_file_exists(&parent, &marker);
    assert!(matches!(
        store.sync_exact(relative, b"altered!"),
        Err(OwnerJournalError::ReplayConflict)
    ));
    assert!(matches!(
        store.sync_exact(relative, b"correct!"),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::Indeterminate(_)
        ))
    ));
    store
        .sync_exact(relative, b"correct!")
        .expect("retry exact file and parent sync");
    assert_eq!(
        std::fs::read(&marker).expect("immutable created bytes"),
        b"correct!"
    );
}

#[test]
fn existing_directory_reuse_resynchronizes_its_retained_parent() {
    let directory = TestDir::new();
    let root = directory.0.join("store");
    let store = CapabilityOwnerDurableStoreV1::open(&root).expect("capability store");
    let root = store.root().to_path_buf();
    let relative = Path::new("host/requests/marker.req");
    store
        .write_new(relative, b"marker")
        .expect("real failure marker");
    let marker = root.join(relative);

    crate::durability::fail_directory_sync_once_after_file_exists(&root.join("host"), &marker);
    assert!(matches!(
        store.ensure_directory(Path::new("host/requests")),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::Indeterminate(_)
        ))
    ));
    assert!(root.join("host/requests").is_dir());
    store
        .ensure_directory(Path::new("host/requests"))
        .expect("retry retained parent sync");
    assert_eq!(
        store
            .read_optional(relative, 6)
            .expect("existing child remains"),
        Some(b"marker".to_vec())
    );
}
