//! Local crash-recovery floor for authenticated withdrawal prefixes.
//!
//! The owner supplies a fresh authenticated registry at startup. Disk can only
//! reject a rollback or fork; it cannot authenticate actors or replace that
//! supplied registry. Restoring the whole store needs an independent floor.

use std::io::ErrorKind;
use std::io::Write;

use codex_hepta_types::Digest32;

use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
use super::read_small_record;
use super::sync_owner_directory;
use crate::DatasetWithdrawalRegistry;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;

pub(super) const WITHDRAWAL_FLOOR_NAME: &str = "withdrawal-floor-v1";
const MAX_FLOOR_BYTES: usize = 512;

impl LearningArtifactOwnerHost {
    /// Only the live host can update this file: it holds the writer fence.
    pub(crate) fn persist_withdrawal_floor(
        &self,
        registry: &DatasetWithdrawalRegistry,
        binding: Digest32,
    ) -> Result<(), ArtifactOwnerHostError> {
        persist_withdrawal_floor_at(
            &self.root,
            &self.verifier.trust.registry_id,
            self.verifier.trust.withdrawal_scope_digest,
            registry,
            binding,
        )
    }
}

/// Callers already hold the same store's lifetime writer fence.
pub(crate) fn persist_withdrawal_floor_at(
    root: &std::path::Path,
    registry_id: &codex_hepta_types::StableId,
    withdrawal_scope_digest: Digest32,
    registry: &DatasetWithdrawalRegistry,
    binding: Digest32,
) -> Result<(), ArtifactOwnerHostError> {
    let snapshot = registry.snapshot();
    let scope = snapshot
        .scope()
        .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?;
    let records = snapshot.records();
    if scope.digest() != withdrawal_scope_digest
        || binding.is_zero()
        || records.len() > MAX_DURABLE_ARTIFACT_RECORDS
    {
        return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
    }

    let writer = root.join("writer");
    if !std::fs::symlink_metadata(&writer)?.is_dir() {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let path = writer.join(WITHDRAWAL_FLOOR_NAME);
    match std::fs::symlink_metadata(&path) {
        Ok(metadata) if metadata.is_dir() => {
            // Retain the authenticated legacy append-only format in place.
            return crate::owner_service::DurableWithdrawalFloor::new(
                root,
                registry_id,
                withdrawal_scope_digest,
                binding,
            )
            .persist(registry)
            .map_err(ArtifactOwnerHostError::from);
        }
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let registry_id = Digest32::of_bytes(registry_id.as_str().as_bytes());
    let scope_digest = scope.digest();
    let record = |count, head| {
        format!(
            "HEPTA-WITHDRAWAL-FLOOR-V1\n{registry_id}\n{scope_digest}\n{binding}\n{count}\n{head}\n"
        )
    };
    match read_small_record(&path, MAX_FLOOR_BYTES) {
        Ok(prior) => {
            let count = std::str::from_utf8(&prior)
                .ok()
                .and_then(|text| text.lines().nth(4))
                .and_then(|count| count.parse::<usize>().ok())
                .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?;
            let prefix = if count == 0 {
                DatasetWithdrawalRegistry::new_scoped(scope.clone()).head_digest()
            } else {
                records
                    .get(count - 1)
                    .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?
                    .chain_digest
            };
            if prior != record(count, prefix).as_bytes() {
                return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
            }
        }
        Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => {}
        Err(error) => return Err(error),
    }

    // Publish without touching the previous floor until bytes are synced.
    // Repeating an exact update also retries an uncertain durability result.
    let mut staged = tempfile::NamedTempFile::new_in(&writer)?;
    staged.write_all(record(records.len(), registry.head_digest()).as_bytes())?;
    staged
        .as_file()
        .sync_all()
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    let staged = staged.into_temp_path();
    #[cfg(windows)]
    codex_utils_path::replace_synced_file(&staged, &path)
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    #[cfg(not(windows))]
    std::fs::rename(&staged, &path).map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    sync_owner_directory(&writer)
}

/// Compare the original physical snapshot with this store's current authenticated
/// withdrawal floor. Reading this record does not authenticate a new frontier.
#[cfg(target_os = "linux")]
pub(super) fn require_original_read_view_floor(
    root: &std::path::Path,
    registry_id: &codex_hepta_types::StableId,
    registry: &DatasetWithdrawalRegistry,
    binding: Digest32,
) -> Result<(), ArtifactOwnerHostError> {
    let snapshot = registry.snapshot();
    let scope = snapshot
        .scope()
        .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?;
    if binding.is_zero() || snapshot.records().len() > MAX_DURABLE_ARTIFACT_RECORDS {
        return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
    }
    let registry_hash = Digest32::of_bytes(registry_id.as_str().as_bytes());
    let scope_digest = scope.digest();
    let count = snapshot.records().len();
    let head = registry.head_digest();
    let expected = format!(
        "HEPTA-WITHDRAWAL-FLOOR-V1\n{registry_hash}\n{scope_digest}\n{binding}\n{count}\n{head}\n"
    );
    let path = root.join("writer").join(WITHDRAWAL_FLOOR_NAME);
    if std::fs::symlink_metadata(&path)?.is_dir() {
        return crate::owner_service::DurableWithdrawalFloor::new(
            root,
            registry_id,
            scope_digest,
            binding,
        )
        .require_exact_frontier(registry)
        .map_err(ArtifactOwnerHostError::from);
    }
    if read_small_record(&path, MAX_FLOOR_BYTES)? != expected.as_bytes() {
        return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
    }
    Ok(())
}
