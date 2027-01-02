//! Distinct typed Gaussian fence frames. Legacy ordinary tag 6 is unchanged.

use super::*;
use crate::CellGaussianFenceSourceV1;
use crate::CellGaussianFreshSeedBindingV1;
use crate::cell_gaussian_fence::GaussianSourceFenceRecordV1;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_u64;

pub(super) const TAG: u8 = 10;
const DOMAIN: &[u8; 8] = b"HPTAGF01";

pub(super) fn encode(
    index: usize,
    record: &GaussianSourceFenceRecordV1,
) -> Result<Vec<u8>, CellExecutionError> {
    let fields = record.bounded_fields()?;
    if fields.len() + 17 > MAX_FRAME_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    let mut bytes = vec![TAG];
    put_u64(&mut bytes, index as u64);
    bytes.extend_from_slice(DOMAIN);
    bytes.extend_from_slice(&fields);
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
    let migration_operation_id = read.id()?;
    let source = CellGaussianFenceSourceV1 {
        operation_id: read.id()?,
        request_digest: read.digest()?,
        journal_header_digest: read.digest()?,
        observed_anchor: JournalAnchor {
            sequence: read.u64()?,
            checkpoint_digest: read.digest()?,
        },
        scope_digest: read.digest()?,
        definition_digest: read.digest()?,
        source_frontier: read.digest()?,
        writer_epoch: read.u64()?,
        revision: read.u64()?,
        checkpoint_digest: read.digest()?,
        complete_model_digest: read.digest()?,
    };
    if read.byte()? != 1 {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let target = CellGaussianFreshSeedBindingV1 {
        scope_digest: read.digest()?,
        definition_digest: read.digest()?,
        complete_model_digest: read.digest()?,
        source_frontier: read.digest()?,
        writer_epoch: read.u64()?,
        objective_digest: read.digest()?,
    };
    read.finish()?;
    if source.journal_header_digest != Digest32::of_bytes(frame.header)
        || Some(source.observed_anchor) != frame.previous
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_gaussian_source_fence(
            &spec.scope,
            &spec.definition,
            GaussianSourceFenceRecordV1 {
                migration_operation_id,
                source,
                target,
            },
            frame.anchor,
        )
        .map_err(|_| CellExecutionError::JournalCorrupt)
}
