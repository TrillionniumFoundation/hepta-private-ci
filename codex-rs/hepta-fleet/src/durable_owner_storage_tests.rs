use super::index_tests::FixedObserver;
use super::index_tests::ManualClock;
use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;

fn clock() -> Arc<ManualClock> {
    Arc::new(ManualClock::new(2_000))
}

#[test]
fn owner_head_generation_and_index_reject_extra_links_or_public_mode() {
    for target in ["owner", "head", "generation", "index"] {
        for change in ["link", "mode"] {
            let directory = tempfile::tempdir().expect("private root");
            let root = directory.path();
            let mut owner =
                DurableFleetOwner::create_supervisor_state_root(root, clock()).expect("initialize");
            owner
                .refresh_capacity("capacity", &FixedObserver)
                .expect("committed capacity");
            let path = match target {
                "owner" => root.join(CORE_STATE_DIRECTORY).join("owner.lock"),
                "head" => root.join(CORE_STATE_DIRECTORY).join("head-v2.json"),
                "generation" => root
                    .join(CORE_STATE_DIRECTORY)
                    .join("generation-00000000000000000001.json"),
                "index" => index_path(&root.join(OPERATION_INDEX_DIRECTORY), "capacity"),
                _ => unreachable!(),
            };
            let before = std::fs::read(&path).expect("original bytes");
            drop(owner);
            if change == "link" {
                std::fs::hard_link(&path, root.join("unrelated-link"))
                    .expect("fixture extra hardlink");
            } else {
                std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o644))
                    .expect("fixture public mode");
            }
            assert!(
                DurableFleetOwner::open_supervisor_state_root(root, clock()).is_err(),
                "{target}/{change}"
            );
            assert_eq!(
                std::fs::read(&path).expect("rejected object unchanged"),
                before
            );
        }
    }
}

#[test]
fn retained_directory_binding_rejects_an_owner_directory_replacement() {
    let directory = tempfile::tempdir().expect("private root");
    let root = directory.path();
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(root, clock()).expect("initialize");
    let original = root.join(CORE_STATE_DIRECTORY);
    let displaced = root.join("displaced-core");
    std::fs::rename(&original, &displaced).expect("fixture replaces directory entry");
    crate::registry::create_private_directory(&original).expect("replacement private directory");
    let before = std::fs::read(displaced.join("head-v2.json")).expect("original head");
    assert!(
        owner
            .refresh_capacity("must-not-commit", &FixedObserver)
            .is_err()
    );
    assert_eq!(
        std::fs::read(displaced.join("head-v2.json")).expect("old head unchanged"),
        before
    );
    assert_eq!(
        std::fs::read_dir(&original)
            .expect("replacement directory")
            .count(),
        0
    );
}

#[test]
fn retained_file_descriptor_detects_replacement_before_using_it() {
    let directory = tempfile::tempdir().expect("private root");
    let bound = PrivateDirectory::open(directory.path()).expect("bound directory");
    let file = bound.create_file("owner.lock").expect("original inode");
    file.sync().expect("original durable inode");
    std::fs::rename(
        directory.path().join("owner.lock"),
        directory.path().join("displaced-owner"),
    )
    .expect("displace owner name");
    let replacement = bound
        .create_file("owner.lock")
        .expect("new inode at same name");
    replacement.sync().expect("replacement");
    file.file.lock().expect("lock old inode only");
    assert!(file.check().is_err());
    assert!(replacement.check().is_ok());
    file.file.unlock().expect("release only old fixture inode");
}

#[test]
fn symlinked_head_is_rejected_without_reading_or_mutating_its_target() {
    let directory = tempfile::tempdir().expect("private root");
    let root = directory.path();
    let owner = DurableFleetOwner::create_supervisor_state_root(root, clock()).expect("initialize");
    drop(owner);
    let head = root.join(CORE_STATE_DIRECTORY).join("head-v2.json");
    let target = root.join("unrelated-data");
    std::fs::write(&target, b"unchanged").expect("unrelated fixture bytes");
    std::fs::remove_file(&head).expect("remove fixture head");
    std::os::unix::fs::symlink(&target, &head).expect("fixture symlink");
    assert!(DurableFleetOwner::open_supervisor_state_root(root, clock()).is_err());
    assert_eq!(
        std::fs::read(&target).expect("unrelated bytes"),
        b"unchanged"
    );
    assert_eq!(
        std::fs::read_link(&head).expect("rejected link retained"),
        target
    );
}
