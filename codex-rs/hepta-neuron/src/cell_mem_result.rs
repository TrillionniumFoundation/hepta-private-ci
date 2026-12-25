//! Bounded retained MEM results. These bytes carry no native dispatch authority.

use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::cell_mem::*;
use crate::cell_mem_codec as codec;
use crate::cell_mem_native::validate_returns;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub const MAX_CELL_MEM_RESULT_BYTES_V1: usize = 16_384;
// A legacy result can only name a CJ04 owner. CJ06 has its own result version.
pub(crate) fn result_magic(header: &[u8]) -> Result<&'static [u8; 8], CellExecutionError> {
    if header.len() != 40 {
        return Err(CellExecutionError::JournalCorrupt);
    }
    match &header[..8] {
        b"HPTACJ04" => Ok(b"HPTAMR01"),
        b"HPTACJ06" => Ok(b"HPTAMR02"),
        _ => Err(CellExecutionError::JournalCorrupt),
    }
}
const MAX_INPUT_BYTES: usize = 4096;
const PREFIX_BYTES: usize = 88;

/// Complete result material for one scoped, durably admitted operation.
/// A host must durably retain these bytes before relying on cold readback.
/// The digest detects damage; provenance has the same trusted-port boundary as
/// the original dispatch. Decoding does not grant execution or commit rights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemResultMaterialV1 {
    bytes: Vec<u8>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    agent: String,
    cell: String,
    run: String,
    principal: [u8; 32],
    definition: [u8; 32],
    frontier: [u8; 32],
    epoch: u64,
    revision: u64,
    checkpoint: Vec<u8>,
    operation: String,
    sequence: u64,
    action: u8,
    value: i32,
}

struct Decoded<'a> {
    header: &'a [u8],
    digest: Digest32,
    input: Input,
    commit: codec::DecodedCommit,
}

fn decode(bytes: &[u8]) -> Result<Decoded<'_>, CellExecutionError> {
    if bytes.len() < PREFIX_BYTES + 32
        || bytes.len() > MAX_CELL_MEM_RESULT_BYTES_V1
        || &bytes[..8] != result_magic(&bytes[8..48])?
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let input_size = u32::from_be_bytes(
        bytes[80..84]
            .try_into()
            .map_err(|_| CellExecutionError::JournalCorrupt)?,
    ) as usize;
    let commit_size = u32::from_be_bytes(
        bytes[84..88]
            .try_into()
            .map_err(|_| CellExecutionError::JournalCorrupt)?,
    ) as usize;
    if input_size == 0
        || input_size > MAX_INPUT_BYTES
        || commit_size == 0
        || commit_size > codec::MAX_BYTES
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let input_end = PREFIX_BYTES
        .checked_add(input_size)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    let commit_end = input_end
        .checked_add(commit_size)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    if commit_end.checked_add(32) != Some(bytes.len())
        || Digest32::of_bytes(&bytes[..commit_end]).as_array() != &bytes[commit_end..]
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let raw_input = &bytes[PREFIX_BYTES..input_end];
    let input: Input =
        serde_json::from_slice(raw_input).map_err(|_| CellExecutionError::JournalCorrupt)?;
    if serde_json::to_vec(&input).map_err(|_| CellExecutionError::JournalCorrupt)? != raw_input {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut digest = [0; 32];
    digest.copy_from_slice(&bytes[48..80]);
    Ok(Decoded {
        header: &bytes[8..48],
        digest: Digest32::from_array(digest),
        input,
        commit: codec::decode_commit(&bytes[input_end..commit_end])?,
    })
}

impl CellMemResultMaterialV1 {
    /// Check the bounded versioned representation. Owner, input, native return
    /// and receipt checks still run when the material is submitted for commit.
    pub fn decode(bytes: &[u8]) -> Result<Self, CellExecutionError> {
        decode(bytes)?;
        Ok(Self {
            bytes: bytes.to_vec(),
        })
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub(crate) fn seal(
        header: &[u8],
        index: usize,
        proposal: &CellMemProposalV1,
    ) -> Result<Self, CellExecutionError> {
        let magic = result_magic(header)?;
        let request = &proposal.prepared.input;
        let snapshot = &request.snapshot;
        let (action, value) = match request.action {
            CellMemActionV1::Hold => (0, 0),
            CellMemActionV1::Write(value) => (1, value),
            CellMemActionV1::Reset => (2, 0),
        };
        let input = Input {
            agent: snapshot.scope.agent_id.as_str().to_owned(),
            cell: snapshot.scope.cell_id.as_str().to_owned(),
            run: snapshot.scope.run_id.as_str().to_owned(),
            principal: *snapshot.scope.principal_digest.as_array(),
            definition: *snapshot.definition_digest.as_array(),
            frontier: *snapshot.source_frontier.as_array(),
            epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint: snapshot.checkpoint.encode().to_vec(),
            operation: request.operation_id.as_str().to_owned(),
            sequence: request.macro_sequence,
            action,
            value,
        };
        let input = serde_json::to_vec(&input).map_err(|_| CellExecutionError::InvalidInput)?;
        let commit = codec::commit(index, proposal)?;
        if input.len() > MAX_INPUT_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut bytes = magic.to_vec();
        bytes.extend_from_slice(header);
        bytes.extend_from_slice(request.digest().as_array());
        bytes.extend_from_slice(&(input.len() as u32).to_be_bytes());
        bytes.extend_from_slice(&(commit.len() as u32).to_be_bytes());
        bytes.extend_from_slice(&input);
        bytes.extend_from_slice(&commit);
        let digest = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(digest.as_array());
        Self::decode(&bytes)
    }

    pub(crate) fn proposal(
        &self,
        header: &[u8],
        specs: &[CellMemJournalPartitionV1],
    ) -> Result<CellMemProposalV1, CellExecutionError> {
        let decoded = decode(&self.bytes)?;
        if decoded.header != header {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let spec = specs
            .get(decoded.commit.index)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let raw = decoded.input;
        let input = CellMemStepInputV1 {
            operation_id: StableId::new(raw.operation)
                .map_err(|_| CellExecutionError::InvalidInput)?,
            snapshot: CellMemSnapshotV1 {
                scope: CellScopeV1 {
                    agent_id: StableId::new(raw.agent)
                        .map_err(|_| CellExecutionError::InvalidInput)?,
                    cell_id: StableId::new(raw.cell)
                        .map_err(|_| CellExecutionError::InvalidInput)?,
                    run_id: StableId::new(raw.run).map_err(|_| CellExecutionError::InvalidInput)?,
                    principal_digest: Digest32::from_array(raw.principal),
                },
                definition_digest: Digest32::from_array(raw.definition),
                source_frontier: Digest32::from_array(raw.frontier),
                writer_epoch: raw.epoch,
                revision: raw.revision,
                checkpoint: CellMemPairStateV1::decode(&raw.checkpoint, &spec.definition)?,
            },
            macro_sequence: raw.sequence,
            action: match (raw.action, raw.value) {
                (0, 0) => CellMemActionV1::Hold,
                (1, value) => CellMemActionV1::Write(value),
                (2, 0) => CellMemActionV1::Reset,
                _ => return Err(CellExecutionError::InvalidInput),
            },
        };
        if input.snapshot.scope != spec.scope
            || input.snapshot.definition_digest != spec.definition.semantic_digest()?
            || input.operation_id.as_str() != decoded.commit.operation
            || input.digest() != decoded.digest
            || input.digest() != decoded.commit.request
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let prepared = CellMemPreparedV1 {
            definition: spec.definition.clone(),
            input,
        };
        let checkpoint = validate_returns(&prepared, &decoded.commit.returns)?;
        Ok(CellMemProposalV1 {
            prepared,
            returns: decoded.commit.returns,
            checkpoint,
            dispatch_wall_nanos: decoded.commit.elapsed,
        })
    }
}
