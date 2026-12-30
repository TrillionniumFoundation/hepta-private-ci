//! Create-only restoration under the real owner lock, with no startup authority.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use super::ArtifactOwnerBackupReceiptV1;
use super::ArtifactOwnerReconciliationError;
use super::MAX_BACKUP_FILE_BYTES;
use super::absolute_path;
use super::io::create_directory;
use super::io::ensure_parent_directories;
use super::io::file_stamp;
use super::io::inventory;
use super::io::read_bounded_file;
use super::reject_overlap;
use super::verify_backup;
use super::verify_record;
use crate::HostDurabilityError;
use crate::durable_write_new_v1;
use crate::sync_directory_v1;

/// Restore immutable evidence into a fresh, caller-controlled directory.
///
/// Existing targets, including empty directories, are never adopted. The
/// caller retains exclusive initial-setup authority and protects ancestors.
/// The normal service must subsequently verify its independently configured
/// signed CURRENT and withdrawal floors before this data can become usable.
pub fn restore_owner_root_v1(
    backup: impl AsRef<Path>,
    target_root: impl AsRef<Path>,
) -> Result<ArtifactOwnerBackupReceiptV1, ArtifactOwnerReconciliationError> {
    let backup = absolute_path(backup.as_ref())?;
    let target = absolute_path(target_root.as_ref())?;
    reject_overlap(&backup, &target)?;
    let verified = verify_backup(&backup)?;
    match fs::symlink_metadata(&target) {
        Ok(_) => return Err(HostDurabilityError::ExistingTarget.into()),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    // This create-only step and the following lock acquisition do not adopt an
    // existing owner's writer inode. Errors leave a partial, unaccepted target.
    create_directory(&target)?;
    let writer = target.join("writer");
    create_directory(&writer)?;
    let fence_path = writer.join("owner.lock");
    let mut options = OpenOptions::new();
    options
        .read(/*read*/ true)
        .write(/*write*/ true)
        .create_new(/*create_new*/ true);
    #[cfg(unix)]
    options.mode(/*mode*/ 0o600);
    let fence = options.open(&fence_path)?;
    match fence.try_lock() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => {
            return Err(std::io::Error::from(std::io::ErrorKind::WouldBlock).into());
        }
        Err(TryLockError::Error(error)) => return Err(error.into()),
    }
    verify_fence(&fence, &fence_path)?;
    fence
        .sync_all()
        .map_err(HostDurabilityError::Indeterminate)?;
    sync_directory_v1(&writer)?;
    for record in &verified.manifest.records {
        let bytes = read_bounded_file(&backup.join(&record.relative), MAX_BACKUP_FILE_BYTES)?;
        verify_record(record, &bytes)?;
        let destination = target.join(&record.relative);
        ensure_parent_directories(&target, &destination)?;
        durable_write_new_v1(destination, &bytes)?;
    }
    if verified.inventory != inventory(&backup, /*exclude_owner_controls*/ false)? {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    // Preserve any historical host/RESTORE.complete byte for byte. This
    // separate create-only observation never serves as startup authorization.
    let receipt_path = target
        .join("host/restore-receipts")
        .join(format!("{}.receipt", verified.receipt.manifest_digest));
    ensure_parent_directories(&target, &receipt_path)?;
    let receipt_bytes = format!(
        "HEPTA-LEARNING-ARTIFACTD-RESTORE-V1\n{}\n{}\n{}\n{}\n",
        verified.receipt.backup_id,
        verified.receipt.manifest_digest,
        verified.receipt.file_count,
        verified.receipt.total_bytes,
    );
    durable_write_new_v1(&receipt_path, receipt_bytes.as_bytes())?;
    verify_fence(&fence, &fence_path)?;
    sync_directory_v1(&target)?;
    File::unlock(&fence)?;
    Ok(verified.receipt)
}

fn verify_fence(file: &File, path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    let located = file_stamp(&fs::symlink_metadata(path)?, /*maximum*/ 0)?;
    let opened = file_stamp(&file.metadata()?, /*maximum*/ 0)?;
    if located != opened {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    Ok(())
}
