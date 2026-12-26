//! Checked logical field accounting on borrowed owner state, before deep clone.

use super::BorrowedReadSet;
use super::CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1;
use super::CELL_SPARSE_MEM_READSET_MAX_BYTES_V1;
use super::CellSparseMemReadSetQueryV1;
use crate::CellExecutionError;
use crate::CellMemSnapshotV1;
use crate::CellScopeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;

struct Measure {
    bytes: usize,
    limit: usize,
}

impl Measure {
    fn add(&mut self, bytes: usize) -> Result<(), CellExecutionError> {
        self.bytes = self
            .bytes
            .checked_add(bytes)
            .filter(|value| *value <= self.limit)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        Ok(())
    }

    fn id(&mut self, id: &StableId) -> Result<(), CellExecutionError> {
        let length = id.as_str().len();
        if length == 0 || length > 128 {
            return Err(CellExecutionError::InvalidInput);
        }
        self.add(4)?;
        self.add(length)
    }

    fn scope(&mut self, scope: &CellScopeV1) -> Result<(), CellExecutionError> {
        self.id(&scope.agent_id)?;
        self.id(&scope.cell_id)?;
        self.id(&scope.run_id)?;
        self.add(32)
    }

    fn mem_snapshot(&mut self, snapshot: &CellMemSnapshotV1) -> Result<(), CellExecutionError> {
        self.scope(&snapshot.scope)?;
        // Definition/frontier, epoch/revision, complete 160-byte state profile.
        self.add(2 * 32 + 2 * 8 + 160)
    }
}

pub(super) fn query_bytes(
    query: &CellSparseMemReadSetQueryV1,
) -> Result<usize, CellExecutionError> {
    let mut size = Measure {
        bytes: 0,
        limit: CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1,
    };
    size.add(32 + 8 + 32)?;
    size.scope(&query.sparse.scope)?;
    size.id(&query.sparse.operation_id)?;
    size.add(4 * 32 + 2 * 8)?;
    size.scope(&query.mem.scope)?;
    size.id(&query.mem.operation_id)?;
    size.add(4 * 32 + 2 * 8)?;
    Ok(size.bytes)
}

pub(super) fn material_bytes(parts: &BorrowedReadSet<'_>) -> Result<usize, CellExecutionError> {
    let mut size = Measure {
        bytes: 0,
        limit: CELL_SPARSE_MEM_READSET_MAX_BYTES_V1,
    };
    // Outer header/anchor and the logical byte-count field. Each child export
    // also retains its own header/anchor; count all three copies explicitly.
    size.add(3 * (32 + 8 + 32) + 8)?;
    size.scope(&parts.sparse_snapshot.scope)?;
    size.add(2 * 32 + 2 * 8 + 1)?;
    let checkpoint = parts
        .sparse_snapshot
        .checkpoint
        .as_ref()
        .ok_or(CellExecutionError::CommitConflict)?;
    size.add(
        checkpoint
            .cell_readset_material_bytes()
            .map_err(|_| CellExecutionError::StateTransitionRejected)?,
    )?;

    let receipt = parts.sparse_receipt;
    // This fixed profile encodes one deny-all byte. It does not collapse
    // distinct authority-bearing postures into a common grants-any bit.
    if receipt.authority != AuthorityPosture::DENY_ALL {
        return Err(CellExecutionError::InvalidInput);
    }
    size.id(&receipt.operation_id)?;
    size.scope(&receipt.scope)?;
    size.add(7 * 32)?;
    receipt.representation.validate()?;
    for values in [
        &receipt.representation.drive_q24,
        &receipt.representation.prediction_q24,
    ] {
        size.add(8)?;
        size.add(
            values
                .len()
                .checked_mul(8)
                .ok_or(CellExecutionError::CapacityExceeded)?,
        )?;
    }
    if receipt.policy.is_empty() || receipt.policy.len() > 256 {
        return Err(CellExecutionError::IncompleteCandidates);
    }
    size.add(8)?;
    for entry in &receipt.policy {
        size.id(&entry.candidate_id)?;
        size.add(1 + 4)?;
    }
    size.id(&receipt.selected_candidate)?;
    // Confidence/OOD, deadline flag, all seven cost fields, deny-all posture.
    size.add(2 * 4 + 1 + 7 * 8 + 1)?;

    size.mem_snapshot(parts.mem_snapshot)?;
    size.id(&parts.mem_receipt.operation_id)?;
    size.add(32)?;
    size.mem_snapshot(&parts.mem_receipt.before)?;
    size.mem_snapshot(&parts.mem_receipt.after)?;
    size.add(2 * 8)?;
    Ok(size.bytes)
}
