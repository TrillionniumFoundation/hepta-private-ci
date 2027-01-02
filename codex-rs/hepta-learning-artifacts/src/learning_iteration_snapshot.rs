//! Immutable iteration checkpoints. File integrity and structural replay do not
//! authenticate an owner or establish that a snapshot is the current head.
//! The host must retain the exact receipt and frozen scope independently.
use std::fs::File;
use std::path::Path;

use codex_hepta_types::Digest32;

use crate::ArtifactStorageError;
use crate::CreateOnlyArtifactFile;
use crate::FrozenLearningScopeV2;
use crate::LearningIterationCoordinatorV1;
use crate::storage::read_bounded;
use crate::storage::write_new;

#[path = "learning_iteration_snapshot_wire.rs"]
mod wire;

/// Local storage metadata only. This is not a step, publication or use receipt.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct LearningIterationSnapshotReceiptV1 {
    pub scope_binding: Digest32,
    pub head_digest: Digest32,
    pub file_digest: Digest32,
    pub records: usize,
    pub encoded_bytes: usize,
}

/// Persist a complete snapshot at a new name under a host-owned directory.
/// The host authenticates the iteration and scope before calling, syncs the
/// parent directory and publishes its current-head pin after this returns.
pub fn write_learning_iteration_snapshot_beneath(
    root: impl AsRef<Path>,
    relative: impl AsRef<Path>,
    iteration: &LearningIterationCoordinatorV1,
    scope: &FrozenLearningScopeV2,
) -> Result<LearningIterationSnapshotReceiptV1, ArtifactStorageError> {
    let checked = iteration
        .clone()
        .with_frozen_scope(scope.clone())
        .map_err(|_| ArtifactStorageError::ScopeMismatch)?;
    let snapshot = checked.snapshot();
    let scope_binding = scope.binding();
    let bytes = wire::encode(snapshot, scope_binding)?;
    let receipt = LearningIterationSnapshotReceiptV1 {
        scope_binding,
        head_digest: snapshot.head_digest,
        file_digest: Digest32::of_bytes(&bytes),
        records: snapshot.receipts.len(),
        encoded_bytes: bytes.len(),
    };
    let file = CreateOnlyArtifactFile::create_beneath_trusted_root(root, relative)?;
    write_new(file, &bytes)?;
    Ok(receipt)
}

/// Read exactly one independently pinned checkpoint, replay all observations
/// and reapply the original frozen scope. No missing or stale head is repaired.
/// External owner authentication and rollback protection remain mandatory.
pub fn read_learning_iteration_snapshot(
    file: File,
    expected: LearningIterationSnapshotReceiptV1,
    scope: FrozenLearningScopeV2,
) -> Result<LearningIterationCoordinatorV1, ArtifactStorageError> {
    if expected.scope_binding != scope.binding() {
        return Err(ArtifactStorageError::ScopeMismatch);
    }
    if expected.scope_binding.is_zero()
        || expected.file_digest.is_zero()
        || expected.head_digest.is_zero()
        || expected.records > wire::MAX_RECEIPTS
        || expected.encoded_bytes == 0
        || expected.encoded_bytes > wire::MAX_BYTES
    {
        return Err(ArtifactStorageError::InvalidReceipt);
    }
    let bytes = read_bounded(
        file,
        wire::MAX_BYTES,
        expected.encoded_bytes as u64,
        ArtifactStorageError::Corrupt,
    )?;
    if Digest32::of_bytes(&bytes) != expected.file_digest {
        return Err(ArtifactStorageError::Corrupt);
    }
    let snapshot = wire::decode(&bytes, expected.scope_binding)?;
    if snapshot.head_digest != expected.head_digest
        || snapshot.receipts.len() != expected.records
        || wire::encode(&snapshot, expected.scope_binding)? != bytes
    {
        return Err(ArtifactStorageError::Corrupt);
    }
    LearningIterationCoordinatorV1::from_snapshot(snapshot)
        .map_err(|_| ArtifactStorageError::Semantic)?
        .with_frozen_scope(scope)
        .map_err(|_| ArtifactStorageError::ScopeMismatch)
}

#[cfg(test)]
#[path = "learning_iteration_snapshot_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "learning_iteration_snapshot_v2_tests.rs"]
mod v2_tests;
