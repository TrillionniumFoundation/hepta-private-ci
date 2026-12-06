use super::*;

use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::symlink;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use crate::test_support::FixtureValue;

static NEXT_SCHEMA_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct SchemaDirectory(PathBuf);

impl SchemaDirectory {
    fn new() -> Self {
        let serial = NEXT_SCHEMA_DIRECTORY.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-bootstrap-schema-boundary-{}-{serial}",
            std::process::id()
        ));
        fs::DirBuilder::new()
            .mode(0o700)
            .create(&path)
            .fixture("exclusive private schema fixture");
        Self(path)
    }
}

impl Drop for SchemaDirectory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn schema_initialization_preserves_exact_regular_marker_and_version_check() {
    let directory = SchemaDirectory::new();
    // The writer fence alone has never required legacy-state migration.
    fs::create_dir(directory.0.join("writer")).fixture("writer-only namespace");
    ensure_owner_schema(&directory.0).fixture("initialize fresh owner schema");
    let host = directory.0.join("host");
    let marker = host.join("schema-v1");
    assert!(
        fs::symlink_metadata(&host)
            .fixture("host directory")
            .is_dir()
    );
    assert!(
        fs::symlink_metadata(&marker)
            .fixture("regular marker")
            .is_file()
    );
    pretty_assertions::assert_eq!(
        fs::read(&marker).fixture("exact marker bytes"),
        OWNER_SCHEMA_MAGIC
    );
    ensure_owner_schema(&directory.0).fixture("reuse exact regular marker");
    let unsupported = b"HEPTA-LEARNING-ARTIFACTD-SCHEMA-V1\nversion=2\n";
    fs::write(&marker, unsupported).fixture("unsupported schema fixture");
    assert!(matches!(
        ensure_owner_schema(&directory.0),
        Err(ArtifactOwnerConfigError::UnsupportedSchema)
    ));
    pretty_assertions::assert_eq!(
        fs::read(&marker).fixture("unchanged unsupported marker"),
        unsupported
    );
}

#[test]
fn schema_initialization_preserves_migration_requirement_for_existing_state() {
    for name in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let directory = SchemaDirectory::new();
        fs::create_dir(directory.0.join(name)).fixture("existing real namespace");
        assert!(matches!(
            ensure_owner_schema(&directory.0),
            Err(ArtifactOwnerConfigError::MigrationRequired)
        ));
        assert!(!directory.0.join("host/schema-v1").exists());
        assert!(
            fs::symlink_metadata(directory.0.join(name))
                .fixture("retained namespace")
                .is_dir()
        );
    }
}

#[test]
fn schema_initialization_rejects_symlinked_host_before_marker_adoption() {
    let mut unexpected = Vec::new();
    for existing_target in [true, false] {
        let directory = SchemaDirectory::new();
        let root = directory.0.join("owner");
        fs::create_dir(&root).fixture("owner root");
        let target = directory.0.join("outside-host");
        if existing_target {
            fs::create_dir(&target).fixture("outside host fixture");
            fs::write(target.join("schema-v1"), OWNER_SCHEMA_MAGIC)
                .fixture("outside marker fixture");
        }
        let host = root.join("host");
        symlink(&target, &host).fixture("host symlink fixture");
        let result = ensure_owner_schema(&root);
        if !matches!(result, Err(ArtifactOwnerConfigError::InvalidPath)) {
            unexpected.push(format!("existing_target={existing_target}: {result:?}"));
        }
        pretty_assertions::assert_eq!(fs::read_link(&host).fixture("retained host link"), target);
        if existing_target {
            pretty_assertions::assert_eq!(
                fs::read(target.join("schema-v1")).fixture("unchanged outside marker"),
                OWNER_SCHEMA_MAGIC
            );
        } else {
            assert!(
                !target.exists(),
                "refused host must not create the link target"
            );
        }
    }
    assert!(
        unexpected.is_empty(),
        "host symlink accepted or misclassified: {unexpected:?}"
    );
}

#[test]
fn schema_initialization_rejects_symlinked_marker_before_adoption() {
    let mut unexpected = Vec::new();
    for existing_target in [true, false] {
        let directory = SchemaDirectory::new();
        let host = directory.0.join("host");
        fs::create_dir(&host).fixture("real host directory");
        let target = directory.0.join("outside-marker");
        if existing_target {
            fs::write(&target, OWNER_SCHEMA_MAGIC).fixture("outside marker fixture");
        }
        let marker = host.join("schema-v1");
        symlink(&target, &marker).fixture("marker symlink fixture");
        let result = ensure_owner_schema(&directory.0);
        if !matches!(result, Err(ArtifactOwnerConfigError::InvalidPath)) {
            unexpected.push(format!("existing_target={existing_target}: {result:?}"));
        }
        pretty_assertions::assert_eq!(
            fs::read_link(&marker).fixture("retained marker link"),
            target
        );
        if existing_target {
            pretty_assertions::assert_eq!(
                fs::read(&target).fixture("unchanged outside marker"),
                OWNER_SCHEMA_MAGIC
            );
        } else {
            assert!(
                !target.exists(),
                "refused marker must not create the link target"
            );
        }
    }
    assert!(
        unexpected.is_empty(),
        "marker symlink accepted or misclassified: {unexpected:?}"
    );
}

#[test]
fn schema_initialization_rejects_all_dangling_required_directory_symlinks() {
    let mut unexpected = Vec::new();
    for name in [
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let directory = SchemaDirectory::new();
        let target = directory.0.join("absent-target");
        let path = directory.0.join(name);
        symlink(&target, &path).fixture("dangling required namespace");
        assert!(!path.exists());
        let result = ensure_owner_schema(&directory.0);
        let host_exists = directory.0.join("host").exists();
        if !matches!(result, Err(ArtifactOwnerConfigError::InvalidPath)) || host_exists {
            unexpected.push(format!("{name}: {result:?}; host_exists={host_exists}"));
        }
        pretty_assertions::assert_eq!(
            fs::read_link(&path).fixture("retained namespace link"),
            target
        );
        assert!(
            !target.exists(),
            "refused namespace must not create its target"
        );
    }
    assert!(
        unexpected.is_empty(),
        "dangling namespaces were not rejected before mutation: {unexpected:?}"
    );
}
