//! CJ04-only records. Canonical JSON has a separate tag and rejects unknown fields.

use crate::CellExecutionError;
use crate::cell_mem::*;
use crate::cell_mem_native::CellMemNativeReturnV1;
use crate::cell_mem_native::validate_returns;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use crate::cell_mem_owner::CellMemStoreV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub(crate) const TAG: u8 = 5;
pub(crate) const MAX_BYTES: usize = 8192;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    status: u32,
    output: Vec<u8>,
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Record {
    AdmitV1 {
        index: usize,
        operation: String,
        before: [u8; 32],
        request: [u8; 32],
        revision: u64,
        epoch: u64,
        sequence: u64,
        action: u8,
        value: i32,
    },
    CommitV1 {
        index: usize,
        operation: String,
        request: [u8; 32],
        returns: Vec<Frame>,
        elapsed: u64,
    },
    ResetV1 {
        index: usize,
        frontier: [u8; 32],
        epoch: u64,
    },
}

fn encode(record: &Record) -> Result<Vec<u8>, CellExecutionError> {
    let mut bytes = vec![TAG];
    bytes.extend(serde_json::to_vec(record).map_err(|_| CellExecutionError::InvalidInput)?);
    if bytes.len() > MAX_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(bytes)
}

pub(crate) fn admission(
    index: usize,
    prepared: &CellMemPreparedV1,
) -> Result<Vec<u8>, CellExecutionError> {
    let input = &prepared.input;
    let (action, value) = match input.action {
        CellMemActionV1::Hold => (0, 0),
        CellMemActionV1::Write(value) => (1, value),
        CellMemActionV1::Reset => (2, 0),
    };
    encode(&Record::AdmitV1 {
        index,
        operation: input.operation_id.as_str().to_owned(),
        before: *input.snapshot.checkpoint.digest().as_array(),
        request: *input.digest().as_array(),
        revision: input.snapshot.revision,
        epoch: input.snapshot.writer_epoch,
        sequence: input.macro_sequence,
        action,
        value,
    })
}

pub(crate) fn commit(
    index: usize,
    proposal: &CellMemProposalV1,
) -> Result<Vec<u8>, CellExecutionError> {
    encode(&Record::CommitV1 {
        index,
        operation: proposal.prepared.input.operation_id.as_str().to_owned(),
        request: *proposal.prepared.input.digest().as_array(),
        elapsed: proposal.dispatch_wall_nanos,
        returns: proposal
            .returns
            .iter()
            .map(|r| Frame {
                status: r.status,
                output: r.output.clone(),
            })
            .collect(),
    })
}

pub(crate) fn reset(
    index: usize,
    frontier: Digest32,
    epoch: u64,
) -> Result<Vec<u8>, CellExecutionError> {
    encode(&Record::ResetV1 {
        index,
        frontier: *frontier.as_array(),
        epoch,
    })
}

fn decode(bytes: &[u8]) -> Result<Record, CellExecutionError> {
    if bytes.first() != Some(&TAG) || bytes.len() > MAX_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let record: Record =
        serde_json::from_slice(&bytes[1..]).map_err(|_| CellExecutionError::JournalCorrupt)?;
    if encode(&record)?.as_slice() != bytes {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(record)
}

pub(crate) struct DecodedCommit {
    pub(crate) index: usize,
    pub(crate) operation: String,
    pub(crate) request: Digest32,
    pub(crate) returns: Vec<CellMemNativeReturnV1>,
    pub(crate) elapsed: u64,
}

fn commit_record(record: Record) -> Result<DecodedCommit, CellExecutionError> {
    let Record::CommitV1 {
        index,
        operation,
        request,
        returns,
        elapsed,
    } = record
    else {
        return Err(CellExecutionError::JournalCorrupt);
    };
    if !(2..=5).contains(&returns.len()) || returns.iter().any(|r| r.output.len() != 88) {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(DecodedCommit {
        index,
        operation,
        request: Digest32::from_array(request),
        returns: returns
            .into_iter()
            .map(|r| CellMemNativeReturnV1 {
                status: r.status,
                output: r.output,
            })
            .collect(),
        elapsed,
    })
}

pub(crate) fn decode_commit(bytes: &[u8]) -> Result<DecodedCommit, CellExecutionError> {
    commit_record(decode(bytes)?)
}

pub(crate) fn apply(
    bytes: &[u8],
    specs: &[CellMemJournalPartitionV1],
    store: &mut CellMemStoreV1,
) -> Result<(), CellExecutionError> {
    let record = decode(bytes)?;
    let index = match &record {
        Record::AdmitV1 { index, .. }
        | Record::CommitV1 { index, .. }
        | Record::ResetV1 { index, .. } => *index,
    };
    let spec = specs.get(index).ok_or(CellExecutionError::JournalCorrupt)?;
    match record {
        Record::AdmitV1 {
            operation,
            before,
            request,
            revision,
            epoch,
            sequence,
            action,
            value,
            ..
        } => {
            let snapshot = store.snapshot(&spec.scope)?;
            if snapshot.revision != revision
                || snapshot.writer_epoch != epoch
                || snapshot.checkpoint.digest().as_array() != &before
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let action = match (action, value) {
                (0, 0) => CellMemActionV1::Hold,
                (1, value) => CellMemActionV1::Write(value),
                (2, 0) => CellMemActionV1::Reset,
                _ => return Err(CellExecutionError::JournalCorrupt),
            };
            let input = CellMemStepInputV1 {
                operation_id: StableId::new(operation)
                    .map_err(|_| CellExecutionError::JournalCorrupt)?,
                snapshot,
                macro_sequence: sequence,
                action,
            };
            if input.digest().as_array() != &request {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let CellMemStepEntryV1::Ready(prepared) = store.prepare(input)? else {
                return Err(CellExecutionError::JournalCorrupt);
            };
            store.admit(&prepared)
        }
        record @ Record::CommitV1 { .. } => {
            let commit = commit_record(record)?;
            let input = store
                .pending(&spec.scope)?
                .ok_or(CellExecutionError::JournalCorrupt)?;
            if input.operation_id.as_str() != commit.operation || input.digest() != commit.request {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let prepared = CellMemPreparedV1 {
                definition: spec.definition.clone(),
                input,
            };
            let returns = commit.returns;
            let checkpoint = validate_returns(&prepared, &returns)?;
            store.commit(CellMemProposalV1 {
                prepared,
                returns,
                checkpoint,
                dispatch_wall_nanos: commit.elapsed,
            })?;
            Ok(())
        }
        Record::ResetV1 {
            frontier, epoch, ..
        } => store.reset(&spec.scope, Digest32::from_array(frontier), epoch),
    }
}
