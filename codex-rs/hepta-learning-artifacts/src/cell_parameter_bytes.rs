//! Read the three declared byte components of one independently pinned bundle.
//!
//! The existing bundle defines the complete shared-base/adapter/head roster.
//! This module does not infer a model topology or interpret tensor, manifest,
//! compatibility, tokenizer or runtime digests. The host still authenticates
//! the bundle pin, grants file access and determines current-use eligibility.

use std::fs::File;

use codex_hepta_types::Digest32;

use crate::ArtifactStorageError;
use crate::CasArtifactRefV1;
use crate::CellParameterBundleErrorV1;
use crate::CellParameterBundleV1;
use crate::storage::read_bounded;

const MAX_COMPONENT_BYTES: usize = 64 * 1024 * 1024;

/// Already-open, host-authorized files for the exact named bundle roles.
/// No path is discovered or opened, and no component is selected by `latest`.
pub struct CellParameterFilesV1 {
    pub shared_base: File,
    pub adapter: File,
    pub head: File,
}

/// All three byte components were read against the same immutable bundle.
///
/// Fields are private and the metadata stays borrowed for this value's entire
/// lifetime. A failed load exposes no partial result. This is an observation
/// of owned bytes, not a tensor decoder, executable model or future-use grant.
pub struct LoadedCellParameterBytesV1<'bundle> {
    bundle: &'bundle CellParameterBundleV1,
    shared_base: Vec<u8>,
    adapter: Vec<u8>,
    head: Vec<u8>,
}

impl LoadedCellParameterBytesV1<'_> {
    pub fn bundle(&self) -> &CellParameterBundleV1 {
        self.bundle
    }

    pub fn shared_base(&self) -> &[u8] {
        &self.shared_base
    }

    pub fn adapter(&self) -> &[u8] {
        &self.adapter
    }

    pub fn head(&self) -> &[u8] {
        &self.head
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellParameterBytesErrorV1 {
    Bundle(CellParameterBundleErrorV1),
    PinMismatch,
    ComponentCapacity,
    TotalPayloadCapacity,
    Storage(ArtifactStorageError),
}

impl std::fmt::Display for CellParameterBytesErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "cell parameter bytes rejected: {self:?}")
    }
}

impl std::error::Error for CellParameterBytesErrorV1 {}

impl From<ArtifactStorageError> for CellParameterBytesErrorV1 {
    fn from(error: ArtifactStorageError) -> Self {
        Self::Storage(error)
    }
}

/// Read the exact shared base, adapter and head, returning only a complete set.
///
/// `expected_bundle` must be retained independently of the supplied metadata.
/// This function validates the existing bundle and exact pin, then checks all
/// declared lengths and their checked sum before any file read or payload
/// allocation. Each component is at most 64 MiB. The caller's total limit
/// bounds logical payload bytes; vector capacity and allocator overhead are
/// additional and this API does not promise a process-memory ceiling.
///
/// Existing storage supplies regular-file checks, shared nonblocking locks,
/// reads from offset zero, and exact length checks before and after the read.
/// Every complete payload must match its existing content pin. A later error
/// can follow earlier reads, but yields no handle and performs no publication
/// or owner mutation. Files and shared file offsets are consumed capabilities.
///
/// The host owns immutable-input discipline and current authorization. The
/// result does not prove that the three declared components contain all of a
/// model's dependencies, or that their formats and composition are executable.
/// Ordinary kernel I/O is not made interruptible by this synchronous API.
pub fn load_cell_parameter_bytes_v1<'bundle>(
    bundle: &'bundle CellParameterBundleV1,
    expected_bundle: Digest32,
    sources: CellParameterFilesV1,
    max_total_payload_bytes: u64,
) -> Result<LoadedCellParameterBytesV1<'bundle>, CellParameterBytesErrorV1> {
    bundle
        .validate()
        .map_err(CellParameterBytesErrorV1::Bundle)?;
    if expected_bundle.is_zero() || bundle.bundle_digest != expected_bundle {
        return Err(CellParameterBytesErrorV1::PinMismatch);
    }
    let artifacts = [
        &bundle.shared_base,
        &bundle.adapter.artifact,
        &bundle.head.artifact,
    ];
    let total = artifacts.iter().try_fold(0_u64, |total, artifact| {
        if artifact.encoded_size_bytes > MAX_COMPONENT_BYTES as u64 {
            return Err(CellParameterBytesErrorV1::ComponentCapacity);
        }
        total
            .checked_add(artifact.encoded_size_bytes)
            .ok_or(CellParameterBytesErrorV1::TotalPayloadCapacity)
    })?;
    if total > max_total_payload_bytes {
        return Err(CellParameterBytesErrorV1::TotalPayloadCapacity);
    }
    let shared_base = read_component(sources.shared_base, &bundle.shared_base)?;
    let adapter = read_component(sources.adapter, &bundle.adapter.artifact)?;
    let head = read_component(sources.head, &bundle.head.artifact)?;
    Ok(LoadedCellParameterBytesV1 {
        bundle,
        shared_base,
        adapter,
        head,
    })
}

fn read_component(
    file: File,
    artifact: &CasArtifactRefV1,
) -> Result<Vec<u8>, CellParameterBytesErrorV1> {
    let bytes = read_bounded(
        file,
        MAX_COMPONENT_BYTES,
        artifact.encoded_size_bytes,
        ArtifactStorageError::PayloadMismatch,
    )?;
    if Digest32::of_bytes(&bytes) != artifact.content_digest {
        return Err(ArtifactStorageError::PayloadMismatch.into());
    }
    Ok(bytes)
}

#[cfg(test)]
#[path = "cell_parameter_bytes_tests.rs"]
mod tests;
