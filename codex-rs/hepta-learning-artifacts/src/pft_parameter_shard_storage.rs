//! Retain and reload verified parameter bytes through host-authorized files.
//!
//! This layer grants no path, publication, selection, execution or activation
//! authority. The host authenticates the receipt and current binding separately,
//! and owns directory durability and any transaction across the individual files.

use std::fs;
use std::fs::File;
use std::io;
use std::io::Cursor;
use std::path::Path;
use std::path::PathBuf;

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

/// An external pin for a completed set of file writes, not a signed admission.
///
/// Retain and authenticate this value outside the files being loaded. The host
/// supplies the current binding and layout admission; neither is derived from
/// a worker's stored manifest. No receipt is returned after a partial failure.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftParameterShardRetentionReceiptV1 {
    pub binding: PftBoundaryBindingV1,
    pub manifest_digest: Digest32,
}

/// Owned bytes checked against one complete manifest and caller-admitted job.
///
/// Payloads use canonical owner order. This is full payload memory, not the
/// verifier's 32-KiB hashing scratch bound. It gives no model loading authority.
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
    Coverage,
    ReceiptMismatch,
    TotalPayloadCapacity,
    Parameters(PftParameterShardErrorV1),
    Storage(ArtifactStorageError),
}

impl std::fmt::Display for PftParameterShardStorageErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT parameter shard storage rejected: {self:?}")
    }
}

impl std::error::Error for PftParameterShardStorageErrorV1 {}

impl From<PftParameterShardErrorV1> for PftParameterShardStorageErrorV1 {
    fn from(value: PftParameterShardErrorV1) -> Self {
        Self::Parameters(value)
    }
}

impl From<ArtifactStorageError> for PftParameterShardStorageErrorV1 {
    fn from(value: ArtifactStorageError) -> Self {
        Self::Storage(value)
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
    crate::durable_io::sync_all(&directory).map_err(|_| ArtifactStorageError::Indeterminate)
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
    // The legacy capability-based API stays available on every platform. The
    // owner-managed route cannot promise durable directory entries without
    // the directory-sync primitive it uses on Unix.
    if !cfg!(unix) {
        return Err(ArtifactStorageError::Io(io::ErrorKind::Unsupported).into());
    }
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
pub(crate) fn persist_pft_parameter_shards_v1(
    root: &Path,
    verified: &VerifiedPftParameterShardsV1,
    manifest_bytes: &[u8],
    payloads: &[PftParameterShardPayloadV1<'_>],
) -> Result<(), PftParameterShardStorageErrorV1> {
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
                crate::durable_io::sync_all(&file)
                    .map_err(|_| ArtifactStorageError::Indeterminate)?;
            }
            Err(error) => return Err(error.into()),
        }
    }
    sync_directory(&directory)?;
    sync_directory(root)?;
    Ok(())
}

/// Recheck the owner-stored sidecars against the previously authenticated proof.
pub(crate) fn recheck_pft_parameter_shards_v1(
    root: &Path,
    expected: &VerifiedPftParameterShardsV1,
    manifest_bytes: &[u8],
) -> Result<(), PftParameterShardStorageErrorV1> {
    let digest = expected.manifest_digest();
    if Digest32::of_bytes(manifest_bytes) != digest {
        return Err(PftParameterShardErrorV1::PayloadMismatch.into());
    }
    let layouts: Vec<_> = expected
        .shards()
        .iter()
        .map(|shard| shard.spec.clone())
        .collect();
    let mut files = expected
        .shards()
        .iter()
        .map(|shard| open_stored(root, &shard_path(digest, shard)))
        .collect::<Result<Vec<_>, _>>()?;
    let mut readers: Vec<_> = files
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    verify_pft_parameter_shards_v1(expected.binding(), &layouts, manifest_bytes, &mut readers)?;
    Ok(())
}

fn verify_payloads(
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    manifest: &[u8],
    payloads: &[&[u8]],
) -> Result<VerifiedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
    let mut cursors: Vec<_> = payloads.iter().copied().map(Cursor::new).collect();
    let mut readers: Vec<_> = cursors
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    Ok(verify_pft_parameter_shards_v1(
        expected,
        admitted_layouts,
        manifest,
        &mut readers,
    )?)
}

/// Verify every complete payload before writing any caller-created file.
///
/// Destinations and payloads are in canonical owner order. All destinations
/// are existing create-only capabilities supplied by the authorized host.
/// Each successful write is locked and file-synchronized by existing storage.
/// A later failure can leave earlier files complete; it returns no receipt and
/// does not publish a manifest. The host must reconcile those partial effects.
pub fn retain_pft_parameter_shards_v1(
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    manifest: &[u8],
    payloads: &[&[u8]],
    destinations: Vec<CreateOnlyArtifactFile>,
) -> Result<PftParameterShardRetentionReceiptV1, PftParameterShardStorageErrorV1> {
    let shards = decode_pft_parameter_shards_v1(expected, admitted_layouts, manifest)?;
    if destinations.len() != shards.len() || payloads.len() != shards.len() {
        return Err(PftParameterShardStorageErrorV1::Coverage);
    }
    let verified = verify_payloads(expected, admitted_layouts, manifest, payloads)?;
    for (file, payload) in destinations.into_iter().zip(payloads) {
        write_new(file, payload)?;
    }
    Ok(PftParameterShardRetentionReceiptV1 {
        binding: expected.clone(),
        manifest_digest: verified.manifest_digest(),
    })
}

/// Reopen through authorized read-only files and reverify every complete byte.
///
/// The external receipt, current binding, layouts and manifest must agree.
/// The caller's total-byte budget is checked before reading any payload. The
/// returned owned payload allocation is bounded by that budget and the upstream
/// limits of 2..=16 owners with at most 64 MiB each; vector/allocator overhead
/// and other caller memory are additional. This does not guarantee availability,
/// freshness of external authorization, directory sync or cross-file atomicity.
pub fn load_pft_parameter_shards_v1(
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    sources: Vec<File>,
    max_total_payload_bytes: u64,
) -> Result<LoadedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
    if receipt.binding != *expected || receipt.manifest_digest != Digest32::of_bytes(manifest) {
        return Err(PftParameterShardStorageErrorV1::ReceiptMismatch);
    }
    let shards = decode_pft_parameter_shards_v1(expected, admitted_layouts, manifest)?;
    if sources.len() != shards.len() {
        return Err(PftParameterShardStorageErrorV1::Coverage);
    }
    let mut sizes = Vec::with_capacity(shards.len());
    let mut total = 0_u64;
    for shard in &shards {
        let width = match shard.spec.encoding {
            PftParameterEncodingV1::Float32LittleEndian => 4,
            PftParameterEncodingV1::Float64LittleEndian => 8,
        };
        let size = shard
            .spec
            .parameters
            .checked_mul(width)
            .ok_or(PftParameterShardStorageErrorV1::TotalPayloadCapacity)?;
        total = total
            .checked_add(size)
            .ok_or(PftParameterShardStorageErrorV1::TotalPayloadCapacity)?;
        sizes.push(size);
    }
    if total > max_total_payload_bytes {
        return Err(PftParameterShardStorageErrorV1::TotalPayloadCapacity);
    }
    let payloads: Vec<Vec<u8>> = sources
        .into_iter()
        .zip(sizes)
        .map(|(file, bytes)| {
            read_bounded(
                file,
                MAX_SHARD_BYTES,
                bytes,
                ArtifactStorageError::PayloadMismatch,
            )
        })
        .collect::<Result<_, _>>()?;
    let references: Vec<_> = payloads.iter().map(Vec::as_slice).collect();
    let verified = verify_payloads(expected, admitted_layouts, manifest, &references)?;
    Ok(LoadedPftParameterShardsV1 { verified, payloads })
}

#[cfg(test)]
#[path = "pft_parameter_shard_storage_tests.rs"]
mod tests;
