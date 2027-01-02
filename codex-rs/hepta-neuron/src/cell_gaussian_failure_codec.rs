//! Separate failed-Child record. Original normal tags 7/8 stay byte-identical.
//! Replay verifies retained facts only; it never starts or queries a process.

use super::Reader;
use super::put_digest;
use super::put_id;
use super::put_u64;
use crate::CellExecutionError;
use crate::CellGaussianChildTerminationV1;
use crate::CellGaussianFailureReasonV1;
use crate::CellGaussianFailureReceiptV1;
use crate::CellGaussianWorkerCostV1;
use crate::CellGaussianWorkerFailureReadbackV1;
use crate::CellKernelV1;
use crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1;
use crate::cell_journal::CellJournalPartitionV1;
use crate::cell_owner::CellPartitionOwnerV1;

pub(crate) const FAILURE_TAG: u8 = 9;
const FAILURE_DOMAIN: &[u8; 8] = b"HPTAGF01";

pub(crate) fn encode(index: usize, r: &CellGaussianFailureReceiptV1) -> Vec<u8> {
    let f = &r.returned.observation;
    let mut b = vec![FAILURE_TAG];
    put_u64(&mut b, index as u64);
    b.extend_from_slice(FAILURE_DOMAIN);
    put_id(&mut b, &r.operation_id);
    for d in [
        r.semantic_digest,
        f.invocation_digest,
        f.request_digest,
        f.worker_digest,
        f.archive_digest,
        r.checkpoint_before,
    ] {
        put_digest(&mut b, d);
    }
    for v in [
        f.completed_at_micros,
        f.cost.elapsed_micros,
        r.settled_at_micros,
    ] {
        put_u64(&mut b, v);
    }
    for value in [f.cost.cpu_micros, f.cost.peak_resident_bytes] {
        b.push(u8::from(value.is_some()));
        if let Some(v) = value {
            put_u64(&mut b, v);
        }
    }
    put_u64(&mut b, u64::from(f.child_pid));
    let (tag, number) = match f.termination {
        CellGaussianChildTerminationV1::ExitCode(n) => (0, n),
        CellGaussianChildTerminationV1::UnixSignal(n) => (1, n),
    };
    b.push(tag);
    b.push(number);
    b.push(match f.reason {
        CellGaussianFailureReasonV1::Cancelled => 0,
        CellGaussianFailureReasonV1::Deadline => 1,
        CellGaussianFailureReasonV1::Io => 2,
        CellGaussianFailureReasonV1::ChildExit => 3,
        CellGaussianFailureReasonV1::InvalidOutput => 4,
    });
    b.push(u8::from(f.cleanup_signal_sent));
    for raw in [&f.stdout_prefix, &f.stderr_prefix] {
        put_u64(&mut b, raw.len() as u64);
        b.extend_from_slice(raw);
    }
    b
}

pub(crate) fn apply<K: CellKernelV1>(
    bytes: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    owner: &mut CellPartitionOwnerV1<K>,
) -> Result<(), CellExecutionError> {
    let mut read = Reader(bytes);
    if read.byte()? != FAILURE_TAG {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let index = read.usize()?;
    let spec = specs.get(index).ok_or(CellExecutionError::JournalCorrupt)?;
    if &read.take::<8>()? != FAILURE_DOMAIN {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let operation_id = read.id()?;
    let semantic_digest = read.digest()?;
    let invocation_digest = read.digest()?;
    let request_digest = read.digest()?;
    let worker_digest = read.digest()?;
    let archive_digest = read.digest()?;
    let checkpoint_before = read.digest()?;
    let completed_at_micros = read.u64()?;
    let elapsed_micros = read.u64()?;
    let settled_at_micros = read.u64()?;
    let cpu_micros = optional(&mut read)?;
    let peak_resident_bytes = optional(&mut read)?;
    let child_pid = u32::try_from(read.u64()?).map_err(|_| CellExecutionError::JournalCorrupt)?;
    let termination = match (read.byte()?, read.byte()?) {
        (0, n) => CellGaussianChildTerminationV1::ExitCode(n),
        (1, n) => CellGaussianChildTerminationV1::UnixSignal(n),
        _ => return Err(CellExecutionError::JournalCorrupt),
    };
    let reason = match read.byte()? {
        0 => CellGaussianFailureReasonV1::Cancelled,
        1 => CellGaussianFailureReasonV1::Deadline,
        2 => CellGaussianFailureReasonV1::Io,
        3 => CellGaussianFailureReasonV1::ChildExit,
        4 => CellGaussianFailureReasonV1::InvalidOutput,
        _ => return Err(CellExecutionError::JournalCorrupt),
    };
    let cleanup_signal_sent = read.boolean()?;
    let stdout_prefix = blob(&mut read, crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 + 1)?;
    let stderr_prefix = blob(&mut read, 4097)?;
    read.finish()?;
    let admission = owner
        .pending_gaussian(&spec.scope)?
        .ok_or(CellExecutionError::JournalCorrupt)?;
    if admission.input.operation_id != operation_id || admission.semantic_digest != semantic_digest
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let returned = ReturnedGaussianFailureV1 {
        observation: CellGaussianWorkerFailureReadbackV1 {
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
            child_pid,
            termination,
            reason,
            cleanup_signal_sent,
            stdout_prefix,
            stderr_prefix,
        },
    };
    let receipt = owner
        .check_gaussian_failure(&spec.definition, &admission, &returned, settled_at_micros)
        .map_err(|_| CellExecutionError::JournalCorrupt)?;
    if receipt.checkpoint_before != checkpoint_before || encode(index, &receipt) != bytes {
        return Err(CellExecutionError::JournalCorrupt);
    }
    owner
        .install_gaussian_failure(&admission, receipt)
        .map_err(|_| CellExecutionError::JournalCorrupt)
}

fn optional(r: &mut Reader<'_>) -> Result<Option<u64>, CellExecutionError> {
    match r.byte()? {
        0 => Ok(None),
        1 => Ok(Some(r.u64()?)),
        _ => Err(CellExecutionError::JournalCorrupt),
    }
}

fn blob(r: &mut Reader<'_>, bound: usize) -> Result<Box<[u8]>, CellExecutionError> {
    let n = r.count(bound)?;
    if r.0.len() < n {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let (head, tail) = r.0.split_at(n);
    r.0 = tail;
    Ok(head.into())
}
