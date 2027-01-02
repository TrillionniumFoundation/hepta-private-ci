use super::*;
use crate::test_support::FixtureValue;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(1);

fn test_root() -> PathBuf {
    let id = NEXT_DIRECTORY.fetch_add(1, Ordering::Relaxed);
    fs::canonicalize(std::env::temp_dir())
        .expect("canonical temporary parent")
        .join(format!(
            "hepta-artifact-durability-{}-{id}",
            std::process::id()
        ))
}

#[test]
fn create_replace_remove_is_directory_synchronized_or_explicitly_unsupported() {
    let root = test_root();
    let provisioned = match provision_private_root_v1(&root) {
        Ok(root) => root,
        Err(HostDurabilityError::DirectorySyncUnsupported) => {
            assert_eq!(
                directory_durability_profile_v1(),
                DirectoryDurabilityProfileV1::Unsupported
            );
            assert!(matches!(
                durable_write_new_v1(root.join("control"), b"one"),
                Err(HostDurabilityError::DirectorySyncUnsupported)
            ));
            assert!(!root.exists());
            return;
        }
        Err(error) => panic!("provision root: {error}"),
    };
    let path = provisioned.join("control");
    match directory_durability_profile_v1() {
        DirectoryDurabilityProfileV1::UnixDirectorySync => {
            durable_write_new_v1(&path, b"one").fixture("durable create");
            assert_eq!(fs::read(&path).fixture("read create"), b"one");
            durable_replace_control_file_v1(&path, b"two").fixture("durable replace");
            assert_eq!(fs::read(&path).fixture("read replace"), b"two");
            durable_remove_file_v1(&path).fixture("durable remove");
            assert!(!path.exists());
        }
        DirectoryDurabilityProfileV1::Unsupported => {
            assert!(matches!(
                durable_write_new_v1(&path, b"one"),
                Err(HostDurabilityError::DirectorySyncUnsupported)
            ));
        }
    }
    let _ = fs::remove_dir_all(root);
}

#[test]
fn existing_targets_and_symlinks_are_never_adopted() {
    let root = test_root();
    let provisioned = match provision_private_root_v1(&root) {
        Ok(root) => root,
        Err(HostDurabilityError::DirectorySyncUnsupported) => {
            assert_eq!(
                directory_durability_profile_v1(),
                DirectoryDurabilityProfileV1::Unsupported
            );
            assert!(matches!(
                durable_write_new_v1(root.join("control"), b"one"),
                Err(HostDurabilityError::DirectorySyncUnsupported)
            ));
            assert!(!root.exists());
            return;
        }
        Err(error) => panic!("provision root: {error}"),
    };
    let path = provisioned.join("control");
    if directory_durability_profile_v1() == DirectoryDurabilityProfileV1::UnixDirectorySync {
        durable_write_new_v1(&path, b"one").fixture("durable create");
        assert!(matches!(
            durable_write_new_v1(&path, b"two"),
            Err(HostDurabilityError::ExistingTarget)
        ));
    }
    let _ = fs::remove_dir_all(root);
}

struct OwnedDirectory(PathBuf);

impl OwnedDirectory {
    fn new() -> Self {
        let root = test_root();
        let mut builder = fs::DirBuilder::new();
        builder.recursive(/*recursive*/ false);
        #[cfg(unix)]
        builder.mode(0o700);
        builder.create(&root).fixture("fresh owned fixture");
        Self(root)
    }
}

impl Drop for OwnedDirectory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[cfg(unix)]
#[test]
fn temporary_collision_preserves_both_existing_files() {
    let directory = OwnedDirectory::new();
    let path = directory.0.join("control");
    let temporary = directory.0.join("reserved-temporary");
    fs::write(&path, b"existing control").fixture("original control");
    fs::write(&temporary, b"another owner").fixture("collision fixture");
    assert!(matches!(
        replace_control_with_temporary(&path, b"new control", &temporary),
        Err(HostDurabilityError::Io(error)) if error.kind() == io::ErrorKind::AlreadyExists
    ));
    assert_eq!(
        fs::read(&path).fixture("control retained"),
        b"existing control"
    );
    assert_eq!(
        fs::read(temporary).fixture("collision retained"),
        b"another owner"
    );
}

#[cfg(unix)]
#[test]
fn symlink_and_directory_controls_are_rejected_before_writes() {
    let directory = OwnedDirectory::new();
    let path = directory.0.join("control");
    fs::write(&path, b"preserve").fixture("owned target");
    let link = directory.0.join("link");
    std::os::unix::fs::symlink(&path, &link).fixture("owned symlink fixture");
    assert!(matches!(
        durable_write_new_v1(&link, b"replacement"),
        Err(HostDurabilityError::ExistingTarget)
    ));
    assert!(matches!(
        durable_replace_control_file_v1(&link, b"replacement"),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert!(matches!(
        durable_remove_file_v1(&link),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert!(
        fs::symlink_metadata(&link)
            .fixture("link retained")
            .is_symlink()
    );
    assert_eq!(fs::read(&path).fixture("target retained"), b"preserve");
    let target = directory.0.join("directory");
    fs::create_dir(&target).fixture("directory fixture");
    let parent_link = directory.0.join("parent-link");
    std::os::unix::fs::symlink(&target, &parent_link).fixture("parent-link fixture");
    assert!(matches!(
        durable_write_new_v1(parent_link.join("uncreated"), b"bytes"),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert!(matches!(
        durable_replace_control_file_v1(&target, b"bytes"),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert!(matches!(
        durable_remove_file_v1(&target),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert_eq!(fs::read_dir(&target).fixture("no file created").count(), 0);
}

#[cfg(unix)]
#[test]
fn nested_private_roots_are_created_and_reopened_without_permission_changes() {
    let directory = OwnedDirectory::new();
    let first = directory.0.join("first");
    let second = first.join("second");
    let root = second.join("owner");
    let canonical = provision_private_root_v1(&root).fixture("create nested root");
    assert_eq!(canonical, fs::canonicalize(&root).fixture("canonical root"));
    for path in [&first, &second, &root] {
        let metadata = fs::symlink_metadata(path).fixture("created directory");
        assert!(metadata.is_dir());
        assert_eq!(metadata.permissions().mode() & 0o777, 0o700);
    }
    assert_eq!(
        provision_private_root_v1(&root).fixture("resynchronize root"),
        canonical
    );
    assert_eq!(fs::read_dir(&root).fixture("empty owner root").count(), 0);
}

#[cfg(unix)]
#[test]
fn private_root_rejects_insecure_and_symlink_roots_without_repair() {
    let directory = OwnedDirectory::new();
    let root = directory.0.join("insecure");
    fs::create_dir(&root).fixture("existing root");
    fs::set_permissions(&root, fs::Permissions::from_mode(0o770)).fixture("insecure fixture mode");
    assert!(matches!(
        provision_private_root_v1(&root),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert_eq!(
        fs::metadata(&root)
            .fixture("unmodified mode")
            .permissions()
            .mode()
            & 0o777,
        0o770
    );
    let target = directory.0.join("target");
    provision_private_root_v1(&target).fixture("private target");
    let link = directory.0.join("link");
    std::os::unix::fs::symlink(&target, &link).fixture("owned symlink fixture");
    assert!(matches!(
        provision_private_root_v1(&link),
        Err(HostDurabilityError::InvalidPath)
    ));
    assert!(
        fs::symlink_metadata(link)
            .fixture("link remains")
            .is_symlink()
    );
    assert_eq!(
        fs::read_dir(target).fixture("target remains empty").count(),
        0
    );
}

#[cfg(not(unix))]
#[test]
fn unsupported_mutations_leave_existing_and_absent_files_unchanged() {
    let directory = OwnedDirectory::new();
    let existing = directory.0.join("existing");
    fs::write(&existing, b"preserve").fixture("ordinary fixture");
    let absent = directory.0.join("absent");
    assert!(matches!(
        durable_write_new_v1(&absent, b"bytes"),
        Err(HostDurabilityError::DirectorySyncUnsupported)
    ));
    assert!(matches!(
        durable_replace_control_file_v1(&existing, b"bytes"),
        Err(HostDurabilityError::DirectorySyncUnsupported)
    ));
    assert!(matches!(
        durable_remove_file_v1(&existing),
        Err(HostDurabilityError::DirectorySyncUnsupported)
    ));
    assert!(matches!(
        provision_private_root_v1(&absent),
        Err(HostDurabilityError::DirectorySyncUnsupported)
    ));
    assert!(matches!(
        sync_directory_v1(&directory.0),
        Err(HostDurabilityError::DirectorySyncUnsupported)
    ));
    assert!(!absent.exists());
    assert_eq!(
        fs::read(existing).fixture("existing bytes retained"),
        b"preserve"
    );
}

#[cfg(unix)]
#[test]
fn retry_reconciles_the_last_created_ancestor_before_creating_deeper_directories() {
    let directory = OwnedDirectory::new();
    let first = directory.0.join("first");
    let second = first.join("second");
    let root = second.join("owner");
    let failed = provision_private_root_with_sync(&root, |path| {
        if path == directory.0 && first.is_dir() {
            return Err(HostDurabilityError::Io(io::Error::other(
                "injected parent synchronization failure",
            )));
        }
        sync_directory_v1(path)
    });
    assert!(matches!(failed, Err(HostDurabilityError::Indeterminate(_))));
    assert!(first.is_dir());
    assert!(!second.exists());
    let mut observed = Vec::new();
    let restored = provision_private_root_with_sync(&root, |path| {
        observed.push((path.to_path_buf(), !second.exists()));
        sync_directory_v1(path)
    })
    .fixture("reconcile the retained ancestor and create the remaining path");
    assert!(observed.len() >= 2);
    assert_eq!(
        &observed[..2],
        &[(first, true), (directory.0.clone(), true)]
    );
    assert_eq!(restored, fs::canonicalize(&root).fixture("canonical root"));
    assert!(second.is_dir());
    assert!(root.is_dir());
}
