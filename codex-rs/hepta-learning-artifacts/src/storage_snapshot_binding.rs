//! Exact bounded snapshot bytes shared by full replay and same-call V2 reuse.
//! This helper authenticates no caller and grants no registry authority. Only an
//! already owner-verified opaque view permits reusing its parsed registry.
use super::ArtifactStorageError;
use super::MAX_SNAPSHOT;
use super::RegistrySnapshotReceipt;
use super::read_bounded;
use crate::limits::MAX_DURABLE_ARTIFACT_RECORDS;
use codex_hepta_types::Digest32;
use std::fs::File;

pub(crate) fn read_bound_registry_snapshot(
    file: File,
    expected: RegistrySnapshotReceipt,
) -> Result<Vec<u8>, ArtifactStorageError> {
    if expected.binding.is_zero()
        || expected.file_digest.is_zero()
        || expected.records > MAX_DURABLE_ARTIFACT_RECORDS
        || expected.encoded_bytes > MAX_SNAPSHOT
        || expected.encoded_bytes == 0
        || (expected.records == 0) != expected.head_digest.is_zero()
    {
        return Err(ArtifactStorageError::InvalidReceipt);
    }
    let bytes = read_bounded(
        file,
        MAX_SNAPSHOT,
        expected.encoded_bytes as u64,
        ArtifactStorageError::Corrupt,
    )?;
    if bytes.len() != expected.encoded_bytes || Digest32::of_bytes(&bytes) != expected.file_digest {
        return Err(ArtifactStorageError::Corrupt);
    }
    Ok(bytes)
}
