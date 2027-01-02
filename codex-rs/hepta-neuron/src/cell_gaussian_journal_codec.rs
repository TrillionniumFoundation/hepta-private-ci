//! Canonical complete native intent/output records in the original CJ03 chain.
//! New tags are fail-closed in older readers; no worker runs during decoding.

use codex_hepta_types::Digest32;

use super::Reader;
use super::put_digest;
use super::put_id;
use super::put_u64;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellStateOwnerV1;
use crate::GaussianPairwiseObservationV1;
use crate::GaussianPairwiseRequestV1;
use crate::cell_gaussian_checkpoint::CellGaussianTransitionV1;
use crate::cell_gaussian_journal_types::*;
use crate::cell_journal::CellJournalPartitionV1;
use crate::cell_owner::CellPartitionOwnerV1;

pub(crate) const ADMISSION_TAG: u8 = 7;
pub(crate) const RETURN_TAG: u8 = 8;
const ADMISSION_DOMAIN: &[u8; 8] = b"HPTAGN01";
const RETURN_DOMAIN: &[u8; 8] = b"HPTAGR01";

pub(crate) fn encode_admission<K: CellKernelV1>(
    index: usize,
    a: &CellGaussianAdmissionV1<K>,
) -> Vec<u8> {
    let mut b = vec![ADMISSION_TAG];
    put_u64(&mut b, index as u64);
    b.extend_from_slice(ADMISSION_DOMAIN);
    for v in [a.snapshot.revision, a.snapshot.writer_epoch] {
        put_u64(&mut b, v);
    }
    for d in [
        a.snapshot.scope.digest(),
        a.snapshot.definition_digest,
        a.snapshot.source_frontier,
        a.snapshot
            .checkpoint
            .as_ref()
            .map_or(Digest32::ZERO, CellCheckpointV1::digest),
    ] {
        put_digest(&mut b, d);
    }
    put_id(&mut b, &a.input.operation_id);
    for d in [
        a.semantic_digest,
        a.invocation_digest,
        a.input.source_frontier,
        a.input.objective_digest,
        a.input.ndu_digest,
    ] {
        put_digest(&mut b, d);
    }
    for v in [
        a.sequence,
        a.admitted_at_micros,
        a.input.monotonic_micros,
        a.input.deadline_micros,
    ] {
        put_u64(&mut b, v);
    }
    b.push(match a.input.transition {
        CellGaussianTransitionV1::Seed => 0,
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative) => 1,
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Positive) => 2,
    });
    put_u64(&mut b, a.request.as_bytes().len() as u64);
    b.extend_from_slice(a.request.as_bytes());
    b
}

pub(crate) fn encode_return(index: usize, r: &CellGaussianReceiptV1) -> Vec<u8> {
    let mut b = vec![RETURN_TAG];
    put_u64(&mut b, index as u64);
    b.extend_from_slice(RETURN_DOMAIN);
    put_id(&mut b, &r.operation_id);
    for d in [
        r.semantic_digest,
        r.returned.invocation_digest,
        r.request_digest,
        r.returned.worker_digest,
        r.returned.archive_digest,
        r.checkpoint_before,
        r.checkpoint_after,
    ] {
        put_digest(&mut b, d);
    }
    for v in [
        r.returned.completed_at_micros,
        r.returned.cost.elapsed_micros,
        r.settled_at_micros,
    ] {
        put_u64(&mut b, v);
    }
    for value in [
        r.returned.cost.cpu_micros,
        r.returned.cost.peak_resident_bytes,
    ] {
        b.push(u8::from(value.is_some()));
        if let Some(v) = value {
            put_u64(&mut b, v);
        }
    }
    b.push(match r.disposition {
        CellGaussianDispositionV1::Committed => 0,
        CellGaussianDispositionV1::Expired => 1,
        CellGaussianDispositionV1::Cancelled => 2,
    });
    put_u64(&mut b, r.returned.output.len() as u64);
    b.extend_from_slice(&r.returned.output);
    b
}

pub(crate) fn apply_record<K: CellKernelV1>(
    bytes: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    owner: &mut CellPartitionOwnerV1<K>,
) -> Result<(), CellExecutionError> {
    let mut read = Reader(bytes);
    let tag = read.byte()?;
    let index = read.usize()?;
    let spec = specs.get(index).ok_or(CellExecutionError::JournalCorrupt)?;
    if tag == ADMISSION_TAG {
        if &read.take::<8>()? != ADMISSION_DOMAIN {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let snapshot = owner.snapshot(&spec.scope)?;
        if read.u64()? != snapshot.revision
            || read.u64()? != snapshot.writer_epoch
            || read.digest()? != snapshot.scope.digest()
            || read.digest()? != snapshot.definition_digest
            || read.digest()? != snapshot.source_frontier
            || read.digest()?
                != snapshot
                    .checkpoint
                    .as_ref()
                    .map_or(Digest32::ZERO, CellCheckpointV1::digest)
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let operation_id = read.id()?;
        let semantic_digest = read.digest()?;
        let invocation_digest = read.digest()?;
        let source_frontier = read.digest()?;
        let objective_digest = read.digest()?;
        let ndu_digest = read.digest()?;
        let sequence = read.u64()?;
        let admitted_at_micros = read.u64()?;
        let monotonic_micros = read.u64()?;
        let deadline_micros = read.u64()?;
        let transition = match read.byte()? {
            0 => CellGaussianTransitionV1::Seed,
            1 => CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
            2 => CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Positive),
            _ => return Err(CellExecutionError::JournalCorrupt),
        };
        let raw = read_blob(&mut read, GaussianPairwiseRequestV1::MAX_TRANSPORT_BYTES)?;
        let request = GaussianPairwiseRequestV1::decode_transport(&raw)
            .map_err(|_| CellExecutionError::JournalCorrupt)?;
        read.finish()?;
        let admission = CellGaussianAdmissionV1 {
            snapshot,
            input: CellGaussianInputV1 {
                scope: spec.scope.clone(),
                operation_id,
                source_frontier,
                objective_digest,
                ndu_digest,
                transition,
                monotonic_micros,
                deadline_micros,
            },
            semantic_digest,
            invocation_digest,
            request,
            sequence,
            admitted_at_micros,
        };
        if encode_admission(index, &admission) != bytes {
            return Err(CellExecutionError::JournalCorrupt);
        }
        return owner
            .install_gaussian_admission(&spec.definition, admission)
            .map_err(|_| CellExecutionError::JournalCorrupt);
    }
    if tag != RETURN_TAG || &read.take::<8>()? != RETURN_DOMAIN {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let operation_id = read.id()?;
    let semantic_digest = read.digest()?;
    let invocation_digest = read.digest()?;
    let request_digest = read.digest()?;
    let worker_digest = read.digest()?;
    let archive_digest = read.digest()?;
    let checkpoint_before = read.digest()?;
    let checkpoint_after = read.digest()?;
    let completed_at_micros = read.u64()?;
    let elapsed_micros = read.u64()?;
    let settled_at_micros = read.u64()?;
    let cpu_micros = read_optional(&mut read)?;
    let peak_resident_bytes = read_optional(&mut read)?;
    let disposition = match read.byte()? {
        0 => CellGaussianDispositionV1::Committed,
        1 => CellGaussianDispositionV1::Expired,
        2 => CellGaussianDispositionV1::Cancelled,
        _ => return Err(CellExecutionError::JournalCorrupt),
    };
    let output = read_blob(&mut read, crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1)?;
    read.finish()?;
    let admission = owner
        .pending_gaussian(&spec.scope)?
        .ok_or(CellExecutionError::JournalCorrupt)?;
    if admission.input.operation_id != operation_id || admission.semantic_digest != semantic_digest
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let returned = ReturnedGaussianWorkerV1 {
        invocation_digest,
        request_digest,
        worker_digest,
        archive_digest,
        completed_at_micros,
        cost: CellGaussianWorkerCostV1 {
            elapsed_micros,
            cpu_micros,
            peak_resident_bytes,
        },
        output,
    };
    let (receipt, checkpoint) = owner
        .check_gaussian_return_with_cancellation(
            &spec.definition,
            &admission,
            &returned,
            settled_at_micros,
            disposition == CellGaussianDispositionV1::Cancelled,
        )
        .map_err(|_| CellExecutionError::JournalCorrupt)?;
    if receipt.checkpoint_before != checkpoint_before
        || receipt.checkpoint_after != checkpoint_after
        || receipt.disposition != disposition
        || encode_return(index, &receipt) != bytes
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_gaussian_return(&admission, receipt, checkpoint)
        .map_err(|_| CellExecutionError::JournalCorrupt)
}

fn read_optional(read: &mut Reader<'_>) -> Result<Option<u64>, CellExecutionError> {
    match read.byte()? {
        0 => Ok(None),
        1 => Ok(Some(read.u64()?)),
        _ => Err(CellExecutionError::JournalCorrupt),
    }
}

fn read_blob(read: &mut Reader<'_>, bound: usize) -> Result<Box<[u8]>, CellExecutionError> {
    let n = read.count(bound)?;
    if read.0.len() < n {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let (head, tail) = read.0.split_at(n);
    read.0 = tail;
    Ok(head.into())
}
