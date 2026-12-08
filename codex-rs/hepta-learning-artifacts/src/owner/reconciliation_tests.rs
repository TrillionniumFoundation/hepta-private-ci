use super::*;
use crate::test_support::FixtureValue;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(1);
struct Directory(PathBuf);
impl Directory {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "learning-backup-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        let path = provision_private_root_v1(path).fixture("private backup fixture");
        Self(path)
    }
}
impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).fixture("fixture id")
}

#[test]
fn restore_retains_verified_manifest_membership_across_replacement() {
    let directory = Directory::new();
    let backup = directory.0.join("backup");
    create_directory(&backup).fixture("backup root");
    let original = b"original owner bytes";
    let original_record = BackupRecordV1 {
        relative: PathBuf::from("payload.bin"),
        bytes: original.len() as u64,
        digest: Digest32::of_bytes(original),
    };
    durable_write_new_v1(backup.join("payload.bin"), original).fixture("original payload");
    let manifest = encode_manifest(
        &id("backup"),
        Digest32::of_bytes(b"owner"),
        &[original_record],
        original.len() as u64,
    )
    .fixture("original manifest");
    let manifest_digest = Digest32::of_bytes(&manifest);
    let owner_identity = Digest32::of_bytes(b"owner");
    durable_write_new_v1(backup.join("BACKUP.manifest"), &manifest).fixture("manifest");
    durable_write_new_v1(
        backup.join("BACKUP.complete"),
        format!(
            "{BACKUP_COMPLETE_MAGIC}\nbackup\n{owner_identity}\n{manifest_digest}\n1\n{}\n",
            original.len()
        )
        .as_bytes(),
    )
    .fixture("completion");
    let (receipt, verified) =
        verify_backup(&backup, &id("backup")).fixture("actual complete verification");
    let other = b"different bytes";
    durable_write_new_v1(backup.join("different.bin"), other).fixture("replacement payload");
    let altered = encode_manifest(
        &id("backup"),
        owner_identity,
        &[BackupRecordV1 {
            relative: PathBuf::from("different.bin"),
            bytes: other.len() as u64,
            digest: Digest32::of_bytes(other),
        }],
        other.len() as u64,
    )
    .fixture("different manifest");
    fs::write(backup.join("BACKUP.manifest"), altered)
        .fixture("replace manifest after exact verification");
    let target = directory.0.join("restored");
    let restored = restore_verified_backup(&backup, &target, receipt.clone(), verified)
        .fixture("restore exact retained records");
    assert_eq!(restored, receipt);
    assert_eq!(
        fs::read(target.join("payload.bin")).fixture("original membership restored"),
        original
    );
    assert!(!target.join("different.bin").exists());
    assert!(restore_owner_root_v1(&backup, directory.0.join("fresh-verify")).is_err());
}

#[test]
fn manifest_lengths_are_individually_bounded_and_never_wrap_total() {
    let digest = Digest32::of_bytes(b"fixture");
    let encoded = format!(
        "{BACKUP_MANIFEST_MAGIC}\nbackup\n{digest}\n2\n1\na|{}|{digest}\nb|2|{digest}\n",
        u64::MAX
    );
    assert!(matches!(
        decode_manifest(encoded.as_bytes()),
        Err(ArtifactOwnerReconciliationError::Capacity)
    ));
    let valid = format!("{BACKUP_MANIFEST_MAGIC}\nbackup\n{digest}\n1\n1\na|1|{digest}\n");
    assert!(decode_manifest(valid.as_bytes()).is_ok());
    let above_file = format!(
        "{BACKUP_MANIFEST_MAGIC}\nbackup\n{digest}\n1\n{}\na|{}|{digest}\n",
        MAX_BACKUP_FILE_BYTES + 1,
        MAX_BACKUP_FILE_BYTES + 1
    );
    assert!(matches!(
        decode_manifest(above_file.as_bytes()),
        Err(ArtifactOwnerReconciliationError::Capacity)
    ));
}

#[test]
fn copied_files_must_validate_before_a_completion_record_can_be_published() {
    let directory = Directory::new();
    let manifest = BackupManifestV1 {
        backup_id: id("backup"),
        owner_identity_digest: Digest32::of_bytes(b"owner"),
        total_bytes: 4,
        records: vec![BackupRecordV1 {
            relative: PathBuf::from("payload"),
            bytes: 4,
            digest: Digest32::of_bytes(b"good"),
        }],
    };
    durable_write_new_v1(directory.0.join("payload"), b"bad!").fixture("corrupt copy fixture");
    assert!(verify_manifest_files(&directory.0, &manifest).is_err());
    assert!(!directory.0.join("BACKUP.complete").exists());
}

#[test]
fn schema_migration_creates_and_reuses_only_the_exact_regular_marker() {
    let directory = Directory::new();
    migrate_owner_root_v1(&directory.0).fixture("create schema marker");
    let host = directory.0.join("host");
    let marker = host.join("schema-v1");
    assert!(
        fs::symlink_metadata(&host)
            .fixture("host metadata")
            .is_dir()
    );
    assert!(
        fs::symlink_metadata(&marker)
            .fixture("marker metadata")
            .is_file()
    );
    pretty_assertions::assert_eq!(
        fs::read(&marker).fixture("read created marker"),
        OWNER_SCHEMA_MAGIC
    );
    migrate_owner_root_v1(&directory.0).fixture("reuse exact marker");
    pretty_assertions::assert_eq!(
        fs::read(&marker).fixture("read reused marker"),
        OWNER_SCHEMA_MAGIC
    );
    let unknown = b"HEPTA-LEARNING-ARTIFACTD-SCHEMA-V1\nversion=2\n";
    fs::write(&marker, unknown).fixture("unknown schema fixture");
    assert!(matches!(
        migrate_owner_root_v1(&directory.0),
        Err(ArtifactOwnerReconciliationError::UnsupportedSchema)
    ));
    pretty_assertions::assert_eq!(
        fs::read(&marker).fixture("unknown schema remains unchanged"),
        unknown
    );
}

#[test]
fn schema_migration_rejects_existing_symlinked_host() {
    let directory = Directory::new();
    let outside = Directory::new();
    let outside_marker = outside.0.join("schema-v1");
    durable_write_new_v1(&outside_marker, OWNER_SCHEMA_MAGIC).fixture("outside marker");
    let host = directory.0.join("host");
    std::os::unix::fs::symlink(&outside.0, &host).fixture("symlinked host fixture");
    assert!(matches!(
        migrate_owner_root_v1(&directory.0),
        Err(ArtifactOwnerReconciliationError::PathBoundary)
    ));
    pretty_assertions::assert_eq!(
        fs::read_link(&host).fixture("host link remains unchanged"),
        outside.0
    );
    pretty_assertions::assert_eq!(
        fs::read(&outside_marker).fixture("outside marker remains unchanged"),
        OWNER_SCHEMA_MAGIC
    );
}

#[test]
fn schema_migration_rejects_existing_symlinked_schema_marker() {
    let directory = Directory::new();
    let outside = Directory::new();
    let host = directory.0.join("host");
    create_directory(&host).fixture("real host directory");
    let outside_marker = outside.0.join("schema-v1");
    durable_write_new_v1(&outside_marker, OWNER_SCHEMA_MAGIC).fixture("outside marker");
    let marker = host.join("schema-v1");
    std::os::unix::fs::symlink(&outside_marker, &marker).fixture("symlinked marker fixture");
    assert!(matches!(
        migrate_owner_root_v1(&directory.0),
        Err(ArtifactOwnerReconciliationError::PathBoundary)
    ));
    pretty_assertions::assert_eq!(
        fs::read_link(&marker).fixture("marker link remains unchanged"),
        outside_marker
    );
    pretty_assertions::assert_eq!(
        fs::read(&outside_marker).fixture("outside marker remains unchanged"),
        OWNER_SCHEMA_MAGIC
    );
}

#[test]
fn schema_migration_rejects_all_dangling_required_directory_symlinks() {
    let mut unexpected = Vec::new();
    for name in [
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let directory = Directory::new();
        let path = directory.0.join(name);
        let missing_target = directory.0.join("absent-target");
        std::os::unix::fs::symlink(&missing_target, &path)
            .fixture("dangling required directory fixture");
        assert!(!path.exists());
        let result = migrate_owner_root_v1(&directory.0);
        let host_exists = directory.0.join("host").exists();
        if !matches!(result, Err(ArtifactOwnerReconciliationError::PathBoundary)) || host_exists {
            unexpected.push(format!("{name}: {result:?}; host_exists={host_exists}"));
        }
        pretty_assertions::assert_eq!(
            fs::read_link(&path).fixture("dangling link remains unchanged"),
            missing_target
        );
    }
    assert!(
        unexpected.is_empty(),
        "required directory symlinks were not rejected before marker publication: {unexpected:?}"
    );
}
