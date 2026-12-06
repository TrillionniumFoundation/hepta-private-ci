//! Restore is a durable, writer-fenced transition, never a partially usable root.
use super::*;
use std::fs::OpenOptions;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

const RESTORE_INTENT: &str = "RESTORE.intent";
const RESTORE_MANIFEST: &str = "RESTORE.manifest";
const RESTORE_COMPLETE: &str = "RESTORE.complete";

pub fn restore_owner_root_v1(
    backup: impl AsRef<Path>,
    target_root: impl AsRef<Path>,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    restore_owner_root_with_boundary(backup.as_ref(), target_root.as_ref(), |_, _| Ok(()))
}

fn restore_owner_root_with_boundary(
    backup: &Path,
    target: &Path,
    boundary: impl FnMut(&'static str, usize) -> Result<(), ArtifactOwnerReconciliationError>,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    let backup = fs::canonicalize(backup)?;
    let complete = decode_complete(&read_bounded_file(
        &backup.join("BACKUP.complete"),
        16 * 1024,
    )?)?;
    let (receipt, manifest) = verify_backup(&backup, &complete.backup_id)?;
    restore_verified_backup_with_boundary(&backup, target, receipt, manifest, boundary)
}

#[cfg(test)]
pub(crate) fn restore_owner_root_with_test_boundary(
    backup: &Path,
    target: &Path,
    boundary: impl FnMut(&'static str, usize) -> Result<(), ArtifactOwnerReconciliationError>,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    restore_owner_root_with_boundary(backup, target, boundary)
}

#[cfg(test)]
pub(super) fn restore_verified_backup(
    backup: &Path,
    target: &Path,
    receipt: ArtifactOwnerBackupReceiptV1,
    manifest: BackupManifestV1,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    restore_verified_backup_with_boundary(backup, target, receipt, manifest, |_, _| Ok(()))
}

fn restore_verified_backup_with_boundary(
    backup: &Path,
    target: &Path,
    receipt: ArtifactOwnerBackupReceiptV1,
    manifest: BackupManifestV1,
    mut boundary: impl FnMut(&'static str, usize) -> Result<(), ArtifactOwnerReconciliationError>,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    let manifest_bytes = encode_manifest(
        &manifest.backup_id,
        manifest.owner_identity_digest,
        &manifest.records,
        manifest.total_bytes,
    )?;
    if receipt.backup_id != manifest.backup_id
        || receipt.owner_identity_digest != manifest.owner_identity_digest
        || receipt.file_count != manifest.records.len()
        || receipt.total_bytes != manifest.total_bytes
        || receipt.manifest_digest != Digest32::of_bytes(&manifest_bytes)
        || receipt.authority.grants_any()
    {
        return Err(ArtifactOwnerReconciliationError::CorruptBackup);
    }
    validate_restore_membership(&manifest)?;
    match fs::symlink_metadata(target) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() || !metadata.is_dir() {
                return Err(ArtifactOwnerReconciliationError::PathBoundary);
            }
            if fs::read_dir(target)?.next().is_some() {
                return Err(ArtifactOwnerReconciliationError::RestoreTargetNotEmpty);
            }
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let target =
        provision_private_root_v1(target).map_err(ArtifactOwnerReconciliationError::Durability)?;
    if target.starts_with(backup) || backup.starts_with(&target) {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    // Even a truncated/uncertain intent closes both legacy and durable opens.
    // No member of the snapshot is visible before this file and root are synced.
    durable_write_new_v1(
        target.join(RESTORE_INTENT),
        &restore_control(&receipt, false),
    )
    .map_err(ArtifactOwnerReconciliationError::Durability)?;
    boundary("intent", 0)?;
    durable_write_new_v1(target.join(RESTORE_MANIFEST), &manifest_bytes)
        .map_err(ArtifactOwnerReconciliationError::Durability)?;
    boundary("manifest", 0)?;

    // Use the same OS fence as every ordinary owner. Opens check the intent
    // again after taking this lock, closing the precheck -> lock interleaving.
    let writer = target.join("writer");
    create_directory(&writer)?;
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    let writer_fence = options.open(writer.join("owner.lock"))?;
    writer_fence
        .try_lock()
        .map_err(|_| ArtifactOwnerReconciliationError::RestoreInProgress)?;
    writer_fence.sync_all()?;
    sync_directory_v1(&writer).map_err(ArtifactOwnerReconciliationError::Durability)?;
    for (index, record) in manifest.records.iter().enumerate() {
        let bytes = read_bounded_file(&backup.join(&record.relative), MAX_BACKUP_FILE_BYTES)?;
        if bytes.len() as u64 != record.bytes || Digest32::of_bytes(&bytes) != record.digest {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
        let destination = target.join(&record.relative);
        ensure_parent_directories(&target, &destination)?;
        durable_write_new_v1(destination, &bytes)
            .map_err(ArtifactOwnerReconciliationError::Durability)?;
        boundary("file", index + 1)?;
    }
    // Re-read the complete copied membership, including every withdrawal floor
    // record, before publishing completion. Keep the fence through publication.
    verify_manifest_files(&target, &manifest)?;
    boundary("verified", manifest.records.len())?;
    durable_write_new_v1(
        target.join(RESTORE_COMPLETE),
        &restore_control(&receipt, true),
    )
    .map_err(ArtifactOwnerReconciliationError::Durability)?;
    boundary("complete", manifest.records.len())?;
    drop(writer_fence);
    Ok(receipt)
}

fn restore_control(receipt: &ArtifactOwnerBackupReceiptV1, complete: bool) -> Vec<u8> {
    let phase = if complete { "COMPLETE" } else { "INTENT" };
    format!(
        "HEPTA-LEARNING-ARTIFACTD-RESTORE-{phase}-V2\n{}\n{}\n{}\n{}\n{}\n",
        receipt.backup_id,
        receipt.owner_identity_digest,
        receipt.manifest_digest,
        receipt.file_count,
        receipt.total_bytes
    )
    .into_bytes()
}

pub(super) fn restore_metadata_path(relative: &Path) -> bool {
    [
        RESTORE_INTENT,
        RESTORE_MANIFEST,
        RESTORE_COMPLETE,
        "host/RESTORE.complete",
    ]
    .iter()
    .any(|name| relative == Path::new(name))
}

fn validate_restore_membership(
    manifest: &BackupManifestV1,
) -> Result<(), ArtifactOwnerReconciliationError> {
    let mut seen = BTreeSet::new();
    for record in &manifest.records {
        if !seen.insert(&record.relative)
            || restore_metadata_path(&record.relative)
            || record.relative == Path::new("writer/owner.lock")
        {
            return Err(ArtifactOwnerReconciliationError::CorruptBackup);
        }
    }
    Ok(())
}

fn exists_exact(path: &Path) -> Result<bool, ArtifactOwnerReconciliationError> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error.into()),
    }
}

/// The receipt is local restore evidence. Independent current-head and
/// withdrawal floors remain inputs to the normal authenticated owner.
pub(crate) fn require_restore_complete(
    root: &Path,
) -> Result<(), ArtifactOwnerReconciliationError> {
    let presence = [
        exists_exact(&root.join(RESTORE_INTENT))?,
        exists_exact(&root.join(RESTORE_MANIFEST))?,
        exists_exact(&root.join(RESTORE_COMPLETE))?,
    ];
    if exists_exact(&root.join("host/RESTORE.complete"))? {
        return Err(ArtifactOwnerReconciliationError::RestoreInProgress);
    }
    if !presence.iter().any(|present| *present) {
        return Ok(());
    }
    if !presence.iter().all(|present| *present) {
        return Err(ArtifactOwnerReconciliationError::RestoreInProgress);
    }
    let (manifest_file, manifest_bytes) =
        read_restore_control(&root.join(RESTORE_MANIFEST), 8 * 1024 * 1024)?;
    let manifest = decode_manifest(&manifest_bytes)?;
    validate_restore_membership(&manifest)?;
    let receipt = ArtifactOwnerBackupReceiptV1 {
        backup_id: manifest.backup_id.clone(),
        owner_identity_digest: manifest.owner_identity_digest,
        manifest_digest: Digest32::of_bytes(&manifest_bytes),
        file_count: manifest.records.len(),
        total_bytes: manifest.total_bytes,
        authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
    };
    let (intent_file, intent) = read_restore_control(&root.join(RESTORE_INTENT), 16 * 1024)?;
    let (complete_file, complete) = read_restore_control(&root.join(RESTORE_COMPLETE), 16 * 1024)?;
    if intent != restore_control(&receipt, false) || complete != restore_control(&receipt, true) {
        return Err(ArtifactOwnerReconciliationError::RestoreInProgress);
    }
    // Original floor records and a durable stop are append-only. Require them
    // on every cold open while allowing legitimate later floor extensions.
    // Publication checkpoints may advance after restore, so they are verified
    // as a complete snapshot before completion, not pinned forever afterward.
    for record in &manifest.records {
        if record.relative.starts_with("writer/withdrawal-floor-v1")
            || record.relative == Path::new("writer/DRAIN.v1")
        {
            let (file, bytes) =
                read_restore_control(&root.join(&record.relative), MAX_BACKUP_FILE_BYTES)?;
            if bytes.len() as u64 != record.bytes || Digest32::of_bytes(&bytes) != record.digest {
                return Err(ArtifactOwnerReconciliationError::RestoreInProgress);
            }
            file.sync_all()?;
        }
    }
    // A visible completion whose original sync failed is not blindly adopted.
    // Reconcile the same validated handles before allowing owner construction.
    manifest_file.sync_all()?;
    intent_file.sync_all()?;
    complete_file.sync_all()?;
    sync_directory_v1(root).map_err(ArtifactOwnerReconciliationError::Durability)
}

fn read_restore_control(
    path: &Path,
    maximum: u64,
) -> Result<(File, Vec<u8>), ArtifactOwnerReconciliationError> {
    let metadata = fs::symlink_metadata(path)?;
    if metadata.file_type().is_symlink() || !metadata.is_file() || metadata.len() > maximum {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    let mut file = File::open(path)?;
    let mut bytes = Vec::with_capacity(metadata.len() as usize);
    (&mut file).take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    Ok((file, bytes))
}
