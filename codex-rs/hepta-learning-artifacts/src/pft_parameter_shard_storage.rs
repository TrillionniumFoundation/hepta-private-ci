//! Durable sidecar bytes for an already verified PFT shard manifest.
//!
//! This storage adapter does not authenticate a writer, publish a registry head,
//! or grant activation. The host must authorize the root and keep its namespace
//! stable, including final file entries, throughout each call. Existing owner
//! fencing only serializes cooperative writers; it is not hostile namespace
//! protection. Directory syncing currently requires Unix-style filesystem support.
//! Partial I/O progress may leave immutable orphans; this is not a transaction.

use std::fs;
use std::fs::File;
use std::io;
use std::io::Cursor;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::ArtifactStorageError;
use crate::CreateOnlyArtifactFile;
use crate::PftBoundaryBindingV1;
use crate::PftParameterEncodingV1;
use crate::PftParameterShardErrorV1;
use crate::PftParameterShardReaderV1;
use crate::PftParameterShardSpecV1;
use crate::PftParameterShardV1;
use crate::VerifiedPftParameterShardsV1;
use crate::decode_pft_parameter_shards_v1;
use crate::storage::read_bounded;
use crate::storage::resolve_beneath_trusted_root;
use crate::storage::write_new;
use crate::verify_pft_parameter_shards_v1;

const MAX_SHARD_BYTES: usize = 64 * 1024 * 1024;

pub struct PftParameterShardPayloadV1<'a> {
    pub owner: u32,
    pub bytes: &'a [u8],
}

/// A completed storage observation, not a signed receipt or future availability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PersistedPftParameterShardsV1 {
    manifest_digest: Digest32,
    shards: u32,
    encoded_bytes: u64,
    authority: AuthorityPosture,
}

impl PersistedPftParameterShardsV1 {
    pub fn manifest_digest(&self) -> Digest32 {
        self.manifest_digest
    }

    pub fn shards(&self) -> u32 {
        self.shards
    }

    pub fn encoded_bytes(&self) -> u64 {
        self.encoded_bytes
    }

    pub fn authority(&self) -> AuthorityPosture {
        self.authority
    }
}

/// Owned cold-read snapshots; filesystem changes cannot alter these bytes.
pub struct LoadedPftParameterShardsV1 {
    verified: VerifiedPftParameterShardsV1,
    payloads: Vec<Vec<u8>>,
}

impl LoadedPftParameterShardsV1 {
    pub fn verified(&self) -> &VerifiedPftParameterShardsV1 {
        &self.verified
    }

    pub fn payloads(&self) -> &[Vec<u8>] {
        &self.payloads
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PftParameterShardStorageErrorV1 {
    Shards(PftParameterShardErrorV1),
    Storage(ArtifactStorageError),
}

impl std::fmt::Display for PftParameterShardStorageErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT shard storage rejected: {self:?}")
    }
}

impl std::error::Error for PftParameterShardStorageErrorV1 {}

impl From<ArtifactStorageError> for PftParameterShardStorageErrorV1 {
    fn from(error: ArtifactStorageError) -> Self {
        Self::Storage(error)
    }
}

impl From<PftParameterShardErrorV1> for PftParameterShardStorageErrorV1 {
    fn from(error: PftParameterShardErrorV1) -> Self {
        Self::Shards(error)
    }
}

impl From<io::Error> for PftParameterShardStorageErrorV1 {
    fn from(error: io::Error) -> Self {
        Self::Storage(error.into())
    }
}

fn encoded_size(shard: &PftParameterShardV1) -> u64 {
    let width = match shard.spec.encoding {
        PftParameterEncodingV1::Float32LittleEndian => 4,
        PftParameterEncodingV1::Float64LittleEndian => 8,
    };
    // Both callers obtain shards from the existing checked decoder/proof.
    shard.spec.parameters * width
}

fn bundle_path(digest: Digest32) -> PathBuf {
    PathBuf::from(format!("pft-shards-{digest}"))
}

fn shard_path(digest: Digest32, shard: &PftParameterShardV1) -> PathBuf {
    bundle_path(digest).join(format!(
        "owner-{}-{}.bin",
        shard.spec.owner, shard.bytes_digest
    ))
}

pub(crate) fn open_stored(root: &Path, relative: &Path) -> Result<File, ArtifactStorageError> {
    let path = resolve_beneath_trusted_root(root, relative)?;
    let metadata = fs::symlink_metadata(&path)?;
    if metadata.file_type().is_symlink() {
        return Err(ArtifactStorageError::PathEscape);
    }
    if !metadata.is_file() {
        return Err(ArtifactStorageError::NotRegular);
    }
    // The host's stable-namespace obligation covers the lstat/open interval.
    File::open(path).map_err(ArtifactStorageError::from)
}

fn sync_directory(path: &Path) -> Result<(), ArtifactStorageError> {
    let directory = File::open(path)?;
    if !directory.metadata()?.is_dir() {
        return Err(ArtifactStorageError::NotRegular);
    }
    directory
        .sync_all()
        .map_err(|_| ArtifactStorageError::Indeterminate)
}

/// Persist complete sidecars only after checking every borrowed payload again.
///
/// The host must hold its real writer fence after authenticating the publication
/// request. This function cannot replace those gates. All data and directory
/// syncs must succeed before a receipt is returned. A prior correct file is an
/// idempotent replay; a prior corrupt/partial file is never overwritten.
pub(crate) fn validate_pft_shard_payloads(
    verified: &VerifiedPftParameterShardsV1,
    manifest_bytes: &[u8],
    payloads: &[PftParameterShardPayloadV1<'_>],
) -> Result<(), PftParameterShardStorageErrorV1> {
    let digest = verified.manifest_digest();
    if Digest32::of_bytes(manifest_bytes) != digest {
        return Err(PftParameterShardErrorV1::PayloadMismatch.into());
    }
    if payloads.len() != verified.shards().len()
        || payloads
            .iter()
            .enumerate()
            .any(|(owner, payload)| payload.owner as usize != owner)
    {
        return Err(PftParameterShardErrorV1::ReaderCoverage.into());
    }
    for (shard, payload) in verified.shards().iter().zip(payloads) {
        if payload.bytes.len() as u64 != encoded_size(shard)
            || Digest32::of_bytes(payload.bytes) != shard.bytes_digest
        {
            return Err(PftParameterShardErrorV1::PayloadMismatch.into());
        }
    }
    Ok(())
}

/// Persist and sync all verified bytes under the host's trusted writer fence.
pub fn persist_pft_parameter_shards_v1(
    root: &Path,
    verified: &VerifiedPftParameterShardsV1,
    manifest_bytes: &[u8],
    payloads: &[PftParameterShardPayloadV1<'_>],
) -> Result<PersistedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
    validate_pft_shard_payloads(verified, manifest_bytes, payloads)?;
    let digest = verified.manifest_digest();
    let directory = resolve_beneath_trusted_root(root, bundle_path(digest))?;
    match fs::create_dir(&directory) {
        Ok(()) => {}
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
            let metadata = fs::symlink_metadata(&directory)?;
            if metadata.file_type().is_symlink() {
                return Err(ArtifactStorageError::PathEscape.into());
            }
            if !metadata.is_dir() {
                return Err(ArtifactStorageError::NotRegular.into());
            }
        }
        Err(error) => return Err(error.into()),
    }
    for (shard, payload) in verified.shards().iter().zip(payloads) {
        let relative = shard_path(digest, shard);
        match CreateOnlyArtifactFile::create_beneath_trusted_root(root, &relative) {
            Ok(file) => write_new(file, payload.bytes)?,
            Err(ArtifactStorageError::AlreadyExists) => {
                let file = open_stored(root, &relative)?;
                let stored = read_bounded(
                    file.try_clone()?,
                    MAX_SHARD_BYTES,
                    encoded_size(shard),
                    ArtifactStorageError::PayloadMismatch,
                )?;
                if Digest32::of_bytes(&stored) != shard.bytes_digest {
                    return Err(PftParameterShardErrorV1::PayloadMismatch.into());
                }
                // The clone and this sync refer to the same opened descriptor.
                file.sync_all()
                    .map_err(|_| ArtifactStorageError::Indeterminate)?;
            }
            Err(error) => return Err(error.into()),
        }
    }
    sync_directory(&directory)?;
    sync_directory(root)?;
    Ok(PersistedPftParameterShardsV1 {
        manifest_digest: digest,
        shards: verified.shards().len() as u32,
        encoded_bytes: verified.shards().iter().map(encoded_size).sum(),
        authority: AuthorityPosture::DENY_ALL,
    })
}

/// Cold-read complete snapshots against an independently retained manifest pin.
///
/// The caller supplies the authenticated manifest bytes, expected binding and
/// admitted layouts after its existing registry/current-head checks. The pin
/// must not be inferred from the storage being checked. No previous in-memory
/// verification substitutes for these new reads. Snapshot memory is bounded by
/// the existing 16-owner, 64-MiB-per-shard format, not claimed LLM scalability.
pub fn load_pft_parameter_shards_v1(
    root: &Path,
    expected_manifest_digest: Digest32,
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    manifest_bytes: &[u8],
) -> Result<LoadedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
    if expected_manifest_digest.is_zero()
        || Digest32::of_bytes(manifest_bytes) != expected_manifest_digest
    {
        return Err(PftParameterShardErrorV1::PayloadMismatch.into());
    }
    let shards = decode_pft_parameter_shards_v1(expected, admitted_layouts, manifest_bytes)?;
    let mut payloads = Vec::with_capacity(shards.len());
    for shard in &shards {
        let relative = shard_path(expected_manifest_digest, shard);
        payloads.push(read_bounded(
            open_stored(root, &relative)?,
            MAX_SHARD_BYTES,
            encoded_size(shard),
            ArtifactStorageError::PayloadMismatch,
        )?);
    }
    let mut cursors: Vec<_> = payloads.iter().map(Cursor::new).collect();
    let mut readers: Vec<_> = cursors
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    let verified =
        verify_pft_parameter_shards_v1(expected, admitted_layouts, manifest_bytes, &mut readers)?;
    Ok(LoadedPftParameterShardsV1 { verified, payloads })
}

#[cfg(all(test, unix))]
#[path = "pft_parameter_shard_storage_tests.rs"]
mod tests;
