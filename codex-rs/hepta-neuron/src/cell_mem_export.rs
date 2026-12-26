//! Current committed MEM observations under the original shared CJ04 owner.

use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellMemReceiptV1;
use crate::CellMemSnapshotV1;
use crate::CellScopeV1;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Data observed through a live owner, not a signature or continuing capability.
/// Public fields are ordinary data; consumers must obtain this observation from
/// their own original journal and establish currentness at consumption.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemWitnessedCheckpointV1 {
    pub journal_header_digest: Digest32,
    /// The shared frame chain includes Sparse and MEM records in other scopes.
    pub shared_frame_anchor: JournalAnchor,
    pub partition_snapshot: CellMemSnapshotV1,
    pub receipt: CellMemReceiptV1,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// Observe exactly the current MEM commit without writing or recovering.
    /// A pending target, old receipt or owner reset without a new commit refuses.
    /// A committed native RESET/HOLD may legitimately have empty registers.
    /// Other partitions may advance or remain pending under the shared anchor.
    ///
    /// This borrow holds local state stable. The final independent witness read
    /// is the observation point; the witness may advance immediately afterward.
    pub fn witnessed_mem_checkpoint(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
    ) -> Result<CellMemWitnessedCheckpointV1, CellExecutionError> {
        self.require_healthy()?;
        if self.current.is_some()
            || self.header.len() != super::HEADER_BYTES
            || !self.header.starts_with(super::memory::MAGIC)
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let index = self.mem_owner.index(scope)?;
        let definition = &self
            .mem_specs
            .get(index)
            .ok_or(CellExecutionError::JournalCorrupt)?
            .definition;
        if self.mem_owner.pending(scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let snapshot = self.mem_owner.snapshot(scope)?;
        let receipt = self
            .mem_owner
            .lookup(scope, operation_id, request_digest)?
            .ok_or(CellExecutionError::OperationConflict)?;
        snapshot.checkpoint.validate(definition)?;
        if snapshot.definition_digest != definition.semantic_digest()? || receipt.after != snapshot
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let anchor = self.head.ok_or(CellExecutionError::JournalCorrupt)?;
        let observation = CellMemWitnessedCheckpointV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            shared_frame_anchor: anchor,
            partition_snapshot: snapshot,
            receipt,
        };
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(anchor)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(observation)
    }
}
