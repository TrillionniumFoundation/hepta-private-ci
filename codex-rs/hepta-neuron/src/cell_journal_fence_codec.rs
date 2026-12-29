//! Bounded canonical source-fence frames; ordinary record bytes stay unchanged.

use super::FrameContext;
use super::*;
use crate::cell_fence::ParentFenceRecordV1;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;

pub(super) const TAG: u8 = 6;
const DOMAIN: &[u8; 8] = b"HPTACF01";

pub(super) fn encode(
    index: usize,
    record: &ParentFenceRecordV1,
) -> Result<Vec<u8>, CellExecutionError> {
    let migration_bytes = record.migration_operation_id.as_str().len();
    let source_bytes = record.source_operation_id.as_str().len();
    if migration_bytes > 1024 || source_bytes > 1024 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    let size = 313 + migration_bytes + source_bytes;
    if size > MAX_FRAME_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    let mut bytes = Vec::with_capacity(size);
    bytes.push(TAG);
    put_u64(&mut bytes, index as u64);
    bytes.extend_from_slice(DOMAIN);
    put_id(&mut bytes, &record.migration_operation_id);
    put_id(&mut bytes, &record.source_operation_id);
    put_digest(&mut bytes, record.source_request_digest);
    put_digest(&mut bytes, record.source_header_digest);
    put_u64(&mut bytes, record.source_observed_anchor.sequence);
    put_digest(&mut bytes, record.source_observed_anchor.checkpoint_digest);
    put_digest(&mut bytes, record.scope_digest);
    put_digest(&mut bytes, record.definition_digest);
    put_digest(&mut bytes, record.source_frontier);
    put_u64(&mut bytes, record.writer_epoch);
    put_u64(&mut bytes, record.revision);
    put_digest(&mut bytes, record.checkpoint_digest);
    put_digest(&mut bytes, record.genesis_digest);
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
    let spec = specs
        .get(read.usize()?)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    if &read.take::<8>()? != DOMAIN {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let record = ParentFenceRecordV1 {
        migration_operation_id: read.id()?,
        source_operation_id: read.id()?,
        source_request_digest: read.digest()?,
        source_header_digest: read.digest()?,
        source_observed_anchor: JournalAnchor {
            sequence: read.u64()?,
            checkpoint_digest: read.digest()?,
        },
        scope_digest: read.digest()?,
        definition_digest: read.digest()?,
        source_frontier: read.digest()?,
        writer_epoch: read.u64()?,
        revision: read.u64()?,
        checkpoint_digest: read.digest()?,
        genesis_digest: read.digest()?,
    };
    read.finish()?;
    if record.source_header_digest != Digest32::of_bytes(frame.header)
        || Some(record.source_observed_anchor) != frame.previous
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_parent_fence(&spec.scope, record, frame.anchor)
        .map_err(|_| CellExecutionError::JournalCorrupt)
}
