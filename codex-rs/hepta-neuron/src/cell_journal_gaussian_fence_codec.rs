//! Separate source-fence domain in CJ03; old readers refuse this new tag.
//! This is neither a Gaussian RETURN nor a target genesis.

use super::FrameContext;
use crate::CellExecutionError;
use crate::CellGaussianSourceFenceBindingV1;
use crate::CellGaussianSourceFenceRequestV1;
use crate::CellJournalPartitionV1;
use crate::CellKernelV1;
use crate::JournalAnchor;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;
use crate::cell_owner::CellPartitionOwnerV1;
use codex_hepta_types::Digest32;

pub(super) const TAG: u8 = 10;
const DOMAIN: &[u8; 8] = b"HPTAGS01";

pub(super) fn encode(
    index: usize,
    request: &CellGaussianSourceFenceRequestV1,
) -> Result<Vec<u8>, CellExecutionError> {
    request.validate()?;
    let source = &request.expected_source;
    let mut bytes = vec![TAG];
    put_u64(&mut bytes, index as u64);
    bytes.extend_from_slice(DOMAIN);
    put_id(&mut bytes, &request.migration_operation_id);
    put_id(&mut bytes, &request.source_operation_id);
    for digest in [
        request.scope.digest(),
        request.source_semantic_digest,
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
    // 313 fixed bytes plus the two bounded original IDs: at most 2,361 bytes.
    Ok(bytes)
}

pub(super) fn apply_record<K: CellKernelV1>(
    bytes: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    owner: &mut CellPartitionOwnerV1<K>,
    frame: &FrameContext<'_>,
) -> Result<(), CellExecutionError> {
    let mut read = Reader(bytes);
    if read.byte()? != TAG {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let index = read.usize()?;
    let spec = specs.get(index).ok_or(CellExecutionError::JournalCorrupt)?;
    if &read.take::<8>()? != DOMAIN {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let migration_operation_id = read.id()?;
    let source_operation_id = read.id()?;
    let scope_digest = read.digest()?;
    let source_semantic_digest = read.digest()?;
    let proposal_digest = read.digest()?;
    let journal_header_digest = read.digest()?;
    let anchor_digest = read.digest()?;
    let definition_digest = read.digest()?;
    let source_frontier = read.digest()?;
    let checkpoint_digest = read.digest()?;
    let observed_anchor = JournalAnchor {
        sequence: read.u64()?,
        checkpoint_digest: anchor_digest,
    };
    let writer_epoch = read.u64()?;
    let revision = read.u64()?;
    read.finish()?;
    let request = CellGaussianSourceFenceRequestV1 {
        scope: spec.scope.clone(),
        source_operation_id,
        source_semantic_digest,
        migration_operation_id,
        expected_source: CellGaussianSourceFenceBindingV1 {
            journal_header_digest,
            observed_anchor,
            definition_digest,
            source_frontier,
            writer_epoch,
            revision,
            checkpoint_digest,
        },
        proposal_digest,
    };
    if scope_digest != spec.scope.digest()
        || journal_header_digest != Digest32::of_bytes(frame.header)
        || Some(observed_anchor) != frame.previous
        || encode(index, &request).map_err(|_| CellExecutionError::JournalCorrupt)? != bytes
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_gaussian_source_fence(request, frame.anchor)
        .map_err(|_| CellExecutionError::JournalCorrupt)
}
