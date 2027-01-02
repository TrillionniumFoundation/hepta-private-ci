//! Tag 11 is a source-only lineage fence, not RETURN, genesis or adoption.
//! Claimed E/root/origin bytes are compared to original replay, never decoded
//! into a new authority or a replacement owner lineage.

use super::GaussianLineageFenceRequestV2;
use super::TAG;
use super::types::MAX_LINEAGE_BYTES;
use crate::CellExecutionError;
use crate::CellGaussianSourceFenceBindingV1;
use crate::CellJournalPartitionV1;
use crate::CellKernelV1;
use crate::JournalAnchor;
use crate::cell_journal::FrameContext;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;
use crate::cell_owner::CellPartitionOwnerV1;
use codex_hepta_types::Digest32;

const DOMAIN: &[u8; 8] = b"HPTAGF02";
const MAX_RECORD_BYTES: usize = 2522;

pub(super) fn encode(
    index: usize,
    request: &GaussianLineageFenceRequestV2,
) -> Result<Vec<u8>, CellExecutionError> {
    request.validate()?;
    let lineage = request.lineage.binding_bytes()?;
    let source = &request.expected_source;
    let mut bytes = vec![TAG];
    put_u64(&mut bytes, index as u64);
    bytes.extend_from_slice(DOMAIN);
    put_id(&mut bytes, &request.migration_operation_id);
    for digest in [
        request.scope.digest(),
        request.proposal_digest,
        source.journal_header_digest,
        source.observed_anchor.checkpoint_digest,
        source.definition_digest,
        source.source_frontier,
        source.checkpoint_digest,
    ] {
        put_digest(&mut bytes, digest);
    }
    for value in [
        source.observed_anchor.sequence,
        source.writer_epoch,
        source.revision,
    ] {
        put_u64(&mut bytes, value);
    }
    put_u64(&mut bytes, lineage.len() as u64);
    bytes.extend_from_slice(&lineage);
    if bytes.len() > MAX_RECORD_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(bytes)
}

pub(in crate::cell_journal) fn apply_record<K: CellKernelV1>(
    bytes: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    owner: &mut CellPartitionOwnerV1<K>,
    frame: &FrameContext<'_>,
) -> Result<(), CellExecutionError> {
    if bytes.len() > MAX_RECORD_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut read = Reader(bytes);
    if read.byte()? != TAG {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let index = read.usize()?;
    let spec = specs.get(index).ok_or(CellExecutionError::JournalCorrupt)?;
    if &read.take::<8>()? != DOMAIN {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let operation = read.id()?;
    let scope_digest = read.digest()?;
    let proposal = read.digest()?;
    let journal_header_digest = read.digest()?;
    let anchor_digest = read.digest()?;
    let definition_digest = read.digest()?;
    let source_frontier = read.digest()?;
    let checkpoint_digest = read.digest()?;
    let expected_source = CellGaussianSourceFenceBindingV1 {
        journal_header_digest,
        observed_anchor: JournalAnchor {
            sequence: read.u64()?,
            checkpoint_digest: anchor_digest,
        },
        definition_digest,
        source_frontier,
        writer_epoch: read.u64()?,
        revision: read.u64()?,
        checkpoint_digest,
    };
    let count = read.count(MAX_LINEAGE_BYTES)?;
    if read.0.len() != count {
        return Err(CellExecutionError::JournalCorrupt);
    }
    // This value exists only because preceding original records reconstructed
    // it. No field is parsed from the claimed lineage bytes.
    let lineage = owner
        .gaussian_lineage(&spec.scope)?
        .ok_or(CellExecutionError::JournalCorrupt)?;
    if lineage.binding_bytes()? != read.0 {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let request = GaussianLineageFenceRequestV2::capture(
        spec.scope.clone(),
        operation,
        expected_source,
        proposal,
        lineage.clone(),
    )
    .map_err(|_| CellExecutionError::JournalCorrupt)?;
    if scope_digest != spec.scope.digest()
        || journal_header_digest != Digest32::of_bytes(frame.header)
        || Some(expected_source.observed_anchor) != frame.previous
        || encode(index, &request).map_err(|_| CellExecutionError::JournalCorrupt)? != bytes
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_gaussian_lineage_fence(request, frame.anchor)
        .map_err(|_| CellExecutionError::JournalCorrupt)
}
