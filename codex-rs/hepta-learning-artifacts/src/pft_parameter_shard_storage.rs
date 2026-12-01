//! Retain and reload verified parameter bytes through host-authorized files.
//!
//! This layer grants no path, publication, selection, execution or activation
//! authority. The host authenticates the receipt and current binding separately,
//! and owns directory durability and any transaction across the individual files.

use std::fs::File;
use std::io::Cursor;

use codex_hepta_types::Digest32;

use crate::ArtifactStorageError;
use crate::CreateOnlyArtifactFile;
use crate::PftBoundaryBindingV1;
use crate::PftParameterEncodingV1;
use crate::PftParameterShardErrorV1;
use crate::PftParameterShardReaderV1;
use crate::PftParameterShardSpecV1;
use crate::VerifiedPftParameterShardsV1;
use crate::decode_pft_parameter_shards_v1;
use crate::storage::read_bounded;
use crate::storage::write_new;
use crate::verify_pft_parameter_shards_v1;

const MAX_SHARD_BYTES: usize = 64 * 1024 * 1024;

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
