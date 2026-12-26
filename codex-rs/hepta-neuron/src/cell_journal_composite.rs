//! Fixed current Sparse/MEM read sets under the original global CJ04 witness.

use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellMemReceiptV1;
use crate::CellMemSnapshotV1;
use crate::CellMemWitnessedCheckpointV1;
use crate::CellOwnerSnapshotV1;
use crate::CellWitnessedCheckpointV1;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;

#[path = "cell_composite_types.rs"]
mod types;
pub use types::CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1;
pub use types::CELL_SPARSE_MEM_READSET_MAX_BYTES_V1;
pub use types::CellMemCurrentCommitKeyV1;
pub use types::CellSparseCurrentCommitKeyV1;
pub use types::CellSparseMemReadSetQueryV1;
pub use types::CellSparseMemWitnessedReadSetV1;
#[path = "cell_composite_binding.rs"]
mod binding;
#[path = "cell_composite_measure.rs"]
mod measure;

struct BorrowedReadSet<'a> {
    sparse_snapshot: &'a CellOwnerSnapshotV1,
    sparse_receipt: &'a CellDecisionReceiptV1,
    mem_snapshot: &'a CellMemSnapshotV1,
    mem_receipt: &'a CellMemReceiptV1,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// Capture one completed state of each kind under an exact shared head.
    /// Both complete borrowed parts are checked and logically sized before any
    /// snapshot/receipt clone. No admission, commit, recovery or model executes.
    /// The final independent witness read is this observation's currentness point.
    pub fn witnessed_sparse_mem_readset(
        &self,
        query: &CellSparseMemReadSetQueryV1,
    ) -> Result<CellSparseMemWitnessedReadSetV1, CellExecutionError> {
        let parts = self.borrowed_sparse_mem_readset(query)?;
        let logical_material_bytes = measure::material_bytes(&parts)?;
        let readset = CellSparseMemWitnessedReadSetV1 {
            journal_header_digest: query.journal_header_digest,
            shared_frame_anchor: query.shared_frame_anchor,
            sparse: CellWitnessedCheckpointV1 {
                journal_header_digest: query.journal_header_digest,
                shared_frame_anchor: query.shared_frame_anchor,
                partition_snapshot: parts.sparse_snapshot.clone(),
                receipt: parts.sparse_receipt.clone(),
            },
            mem: CellMemWitnessedCheckpointV1 {
                journal_header_digest: query.journal_header_digest,
                shared_frame_anchor: query.shared_frame_anchor,
                partition_snapshot: parts.mem_snapshot.clone(),
                receipt: parts.mem_receipt.clone(),
            },
            logical_material_bytes,
        };
        self.require_composite_witness(query.shared_frame_anchor)?;
        Ok(readset)
    }

    /// Recheck the original full readset using borrowed parts, without replacing
    /// it or cloning another observation. Any global head change refuses, even
    /// for an unrelated partition. This is not a continuing read/effect lease.
    pub fn require_sparse_mem_readset_current(
        &self,
        query: &CellSparseMemReadSetQueryV1,
        original: &CellSparseMemWitnessedReadSetV1,
    ) -> Result<(), CellExecutionError> {
        let parts = self.borrowed_sparse_mem_readset(query)?;
        if original.journal_header_digest != query.journal_header_digest
            || original.shared_frame_anchor != query.shared_frame_anchor
            || original.sparse.journal_header_digest != query.journal_header_digest
            || original.sparse.shared_frame_anchor != query.shared_frame_anchor
            || original.mem.journal_header_digest != query.journal_header_digest
            || original.mem.shared_frame_anchor != query.shared_frame_anchor
            || parts.sparse_snapshot != &original.sparse.partition_snapshot
            || parts.sparse_receipt != &original.sparse.receipt
            || parts.mem_snapshot != &original.mem.partition_snapshot
            || parts.mem_receipt != &original.mem.receipt
            || measure::material_bytes(&parts)? != original.logical_material_bytes
        {
            return Err(CellExecutionError::CommitConflict);
        }
        self.require_composite_witness(query.shared_frame_anchor)
    }

    fn borrowed_sparse_mem_readset(
        &self,
        query: &CellSparseMemReadSetQueryV1,
    ) -> Result<BorrowedReadSet<'_>, CellExecutionError> {
        self.require_healthy()?;
        measure::query_bytes(query)?;
        if self.current.is_some()
            || self.header.len() != super::HEADER_BYTES
            || !self.header.starts_with(super::memory::MAGIC)
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        query.require_scope_relation()?;
        if Digest32::of_bytes(&self.header) != query.journal_header_digest
            || self.head != Some(query.shared_frame_anchor)
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let sparse = &query.sparse;
        let sparse_definition = &self.specs[self.partition_index(&sparse.scope)?].definition;
        let (sparse_snapshot, sparse_receipt) = self.owner.current_parts(
            &sparse.scope,
            &sparse.operation_id,
            sparse.semantic_request_digest,
        )?;
        let checkpoint = sparse_snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        if sparse_snapshot.definition_digest != sparse_definition.semantic_digest()?
            || sparse_snapshot.definition_digest != sparse.definition_digest
            || sparse_snapshot.source_frontier != sparse.source_frontier
            || sparse_snapshot.writer_epoch != sparse.writer_epoch
            || sparse_snapshot.revision != sparse.revision
            || checkpoint.digest() != sparse.checkpoint_digest
            || sparse_receipt.scope != sparse_snapshot.scope
            || sparse_receipt.source_frontier != sparse_snapshot.source_frontier
            || sparse_receipt.bundle_digest != sparse_definition.bundle_digest
            || sparse_receipt.checkpoint_after != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let mem = &query.mem;
        let index = self.mem_owner.index(&mem.scope)?;
        let mem_definition = &self
            .mem_specs
            .get(index)
            .ok_or(CellExecutionError::JournalCorrupt)?
            .definition;
        let (mem_snapshot, mem_receipt) =
            self.mem_owner
                .current_parts(&mem.scope, &mem.operation_id, mem.request_digest)?;
        mem_snapshot.checkpoint.validate(mem_definition)?;
        if mem_snapshot.definition_digest != mem_definition.semantic_digest()?
            || mem_snapshot.definition_digest != mem.definition_digest
            || mem_snapshot.source_frontier != mem.source_frontier
            || mem_snapshot.writer_epoch != mem.writer_epoch
            || mem_snapshot.revision != mem.revision
            || mem_snapshot.checkpoint.digest() != mem.checkpoint_digest
            || mem_receipt.after != *mem_snapshot
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(BorrowedReadSet {
            sparse_snapshot,
            sparse_receipt,
            mem_snapshot,
            mem_receipt,
        })
    }

    fn require_composite_witness(&self, anchor: JournalAnchor) -> Result<(), CellExecutionError> {
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(anchor)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }
}
