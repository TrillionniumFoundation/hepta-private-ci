//! Bounded owner backups and additive schema observations.
//!
//! Backup and migration retain the actual owner writer fence. Callers must
//! serialize every owner and journal mutation, and protect roots and ancestors.
//! A backup receipt has DENY_ALL authority. It is not an authenticated CURRENT
//! head, a withdrawal floor, permission to publish, or a restart authorization.

use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::FsOwnerDurableStoreV1;
use crate::LearningArtifactOwnerService;
use crate::OwnerDurableStoreV1;
use crate::durable_write_new_v1;
use crate::provision_private_root_v1;
use crate::sync_directory_v1;

#[path = "owner_reference_backup_codec.rs"]
mod codec;
#[path = "owner_reference_backup_error.rs"]
mod error;
#[path = "owner_reference_backup_io.rs"]
mod io;
#[path = "owner_reference_backup_restore.rs"]
mod restore;

pub use error::ArtifactOwnerReconciliationError;
pub use restore::restore_owner_root_v1;

use codec::BackupCompleteV1;
use codec::BackupManifestV1;
use codec::BackupRecordV1;
use codec::decode_complete;
use codec::decode_manifest;
use codec::encode_complete;
use codec::encode_manifest;
use codec::validate_backup_id;
use io::FileStamp;
use io::create_directory;
use io::ensure_parent_directories;
use io::inventory;
use io::private_directory;
use io::read_bounded_file;
use io::validate_ancestors;

const BACKUP_MANIFEST_MAGIC: &str = "HEPTA-LEARNING-ARTIFACTD-BACKUP-V1";
const BACKUP_COMPLETE_MAGIC: &str = "HEPTA-LEARNING-ARTIFACTD-BACKUP-COMPLETE-V1";
const OWNER_SCHEMA_MAGIC: &[u8] = b"HEPTA-LEARNING-ARTIFACTD-SCHEMA-V1\nversion=1\n";
const MAX_BACKUP_FILES: usize = 16_384;
const MAX_BACKUP_FILE_BYTES: u64 = 64 * 1024 * 1024;
const MAX_BACKUP_TOTAL_BYTES: u64 = 16 * 1024 * 1024 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerBackupReceiptV1 {
    pub backup_id: StableId,
    pub manifest_digest: Digest32,
    pub file_count: usize,
    pub total_bytes: u64,
    pub authority: AuthorityPosture,
}

/// Snapshot an existing validated owner under its retained writer fence.
///
/// The caller serializes other journal handles and protects both directory
/// trees. Existing backup IDs are verified against the entire current source;
/// an unrelated or stale snapshot is not adopted. A failed copy is incomplete
/// and requires explicit reconciliation, never an automatic overwrite.
pub fn backup_owner_root_v1(
    owner: &mut LearningArtifactOwnerService,
    backup_root: impl AsRef<Path>,
    backup_id: StableId,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    validate_backup_id(&backup_id)?;
    let store = FsOwnerDurableStoreV1::from_owner(owner)?;
    let owner_root = store.root();
    private_directory(owner_root)?;
    let backup_root = absolute_path(backup_root.as_ref())?;
    reject_overlap(owner_root, &backup_root)?;
    let backup_root = provision_private_root_v1(&backup_root)?;
    reject_overlap(owner_root, &backup_root)?;
    let destination = backup_root.join(backup_id.as_str());
    let before = inventory(owner_root, /*exclude_owner_controls*/ true)?;
    if before.len() > MAX_BACKUP_FILES {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    match fs::symlink_metadata(&destination) {
        Ok(_) => {
            let verified = verify_backup(&destination)?;
            if verified.receipt.backup_id != backup_id {
                return Err(ArtifactOwnerReconciliationError::CorruptBackup);
            }
            verify_source_matches(owner_root, &before, &verified.manifest.records)?;
            return Ok(verified.receipt);
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    create_directory(&destination)?;
    let mut records = Vec::with_capacity(before.len());
    let mut total_bytes = 0u64;
    for relative in before.keys() {
        let bytes = read_bounded_file(&owner_root.join(relative), MAX_BACKUP_FILE_BYTES)?;
        total_bytes = total_bytes
            .checked_add(bytes.len() as u64)
            .ok_or(ArtifactOwnerReconciliationError::Capacity)?;
        if total_bytes > MAX_BACKUP_TOTAL_BYTES {
            return Err(ArtifactOwnerReconciliationError::Capacity);
        }
        let target = destination.join(relative);
        ensure_parent_directories(&destination, &target)?;
        durable_write_new_v1(&target, &bytes)?;
        records.push(BackupRecordV1 {
            relative: relative.clone(),
            bytes: bytes.len() as u64,
            digest: Digest32::of_bytes(&bytes),
        });
    }
    if before != inventory(owner_root, /*exclude_owner_controls*/ true)? {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    let manifest = encode_manifest(&BackupManifestV1 {
        backup_id: backup_id.clone(),
        total_bytes,
        records,
    })?;
    let manifest_digest = Digest32::of_bytes(&manifest);
    durable_write_new_v1(destination.join("BACKUP.manifest"), &manifest)?;
    let complete = encode_complete(&BackupCompleteV1 {
        backup_id,
        manifest_digest,
        file_count: before.len(),
        total_bytes,
    });
    durable_write_new_v1(destination.join("BACKUP.complete"), &complete)?;
    sync_directory_v1(&destination)?;
    let verified = verify_backup(&destination)?;
    if before != inventory(owner_root, /*exclude_owner_controls*/ true)? {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    Ok(verified.receipt)
}

/// Record the legacy schema annotation only after the current service has
/// validated and opened its actual durable formats. This marker cannot admit an
/// unknown root or bypass the independent current-head and withdrawal floors.
pub fn migrate_owner_root_v1(
    owner: &mut LearningArtifactOwnerService,
) -> Result<(), ArtifactOwnerReconciliationError> {
    let store = FsOwnerDurableStoreV1::from_owner(owner)?;
    let marker = Path::new("host/schema-v1");
    match store.read_optional(marker, OWNER_SCHEMA_MAGIC.len())? {
        Some(bytes) if bytes == OWNER_SCHEMA_MAGIC => Ok(()),
        Some(_) => Err(ArtifactOwnerReconciliationError::UnsupportedSchema),
        None => {
            store.write_new(marker, OWNER_SCHEMA_MAGIC)?;
            Ok(())
        }
    }
}

struct VerifiedBackup {
    receipt: ArtifactOwnerBackupReceiptV1,
    manifest: BackupManifestV1,
    inventory: BTreeMap<PathBuf, FileStamp>,
}

fn verify_backup(destination: &Path) -> Result<VerifiedBackup, ArtifactOwnerReconciliationError> {
    let before = inventory(destination, /*exclude_owner_controls*/ false)?;
    let complete = decode_complete(&read_bounded_file(
        &destination.join("BACKUP.complete"),
        16 * 1024,
    )?)?;
    let manifest_bytes = read_bounded_file(&destination.join("BACKUP.manifest"), 8 * 1024 * 1024)?;
    if Digest32::of_bytes(&manifest_bytes) != complete.manifest_digest {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    let manifest = decode_manifest(&manifest_bytes)?;
    if manifest.backup_id != complete.backup_id
        || manifest.records.len() != complete.file_count
        || manifest.total_bytes != complete.total_bytes
        || before.len() != manifest.records.len() + 2
        || !before.contains_key(Path::new("BACKUP.manifest"))
        || !before.contains_key(Path::new("BACKUP.complete"))
    {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    for record in &manifest.records {
        if !before.contains_key(&record.relative) {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
        let bytes = read_bounded_file(&destination.join(&record.relative), MAX_BACKUP_FILE_BYTES)?;
        verify_record(record, &bytes)?;
    }
    if before != inventory(destination, /*exclude_owner_controls*/ false)? {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    Ok(VerifiedBackup {
        receipt: ArtifactOwnerBackupReceiptV1 {
            backup_id: complete.backup_id,
            manifest_digest: complete.manifest_digest,
            file_count: complete.file_count,
            total_bytes: complete.total_bytes,
            authority: AuthorityPosture::DENY_ALL,
        },
        manifest,
        inventory: before,
    })
}

fn verify_record(
    record: &BackupRecordV1,
    bytes: &[u8],
) -> Result<(), ArtifactOwnerReconciliationError> {
    if bytes.len() as u64 != record.bytes || Digest32::of_bytes(bytes) != record.digest {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    Ok(())
}

fn verify_source_matches(
    root: &Path,
    before: &BTreeMap<PathBuf, FileStamp>,
    records: &[BackupRecordV1],
) -> Result<(), ArtifactOwnerReconciliationError> {
    if before.len() != records.len() {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    for record in records {
        if !before.contains_key(&record.relative) {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
        verify_record(
            record,
            &read_bounded_file(&root.join(&record.relative), MAX_BACKUP_FILE_BYTES)?,
        )?;
    }
    if *before != inventory(root, /*exclude_owner_controls*/ true)? {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    Ok(())
}

fn absolute_path(path: &Path) -> Result<PathBuf, ArtifactOwnerReconciliationError> {
    let path = if path.is_absolute() {
        path.to_owned()
    } else {
        std::env::current_dir()?.join(path)
    };
    validate_ancestors(&path)?;
    Ok(path)
}

fn reject_overlap(first: &Path, second: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    if first.starts_with(second) || second.starts_with(first) {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(())
}

#[cfg(all(test, unix))]
#[path = "owner_reference_backup_tests.rs"]
mod tests;
