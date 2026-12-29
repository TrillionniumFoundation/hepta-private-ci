//! A fixed temporal and MEM pair under one lock, witness and capacity limit.
//! Each step is still a separate commit. Observing the pair gives no effect rights.

use super::*;

use crate::TemporalTraceConfigV1;

pub(super) const MAGIC: &[u8; 8] = b"HPTACJ06";

/// A simultaneous observation of the latest two receipts. Each member can have
/// its own source frontier, epoch and revision. Consumers must recheck freshness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalMemObservationV1 {
    pub trace: CellWitnessedCheckpointV1<TemporalTraceConfigV1>,
    pub memory: CellMemWitnessedCheckpointV1,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV1> {
    /// Explicitly open a new CJ06 owner or recover its identical frozen table.
    /// Never reinterpret a kernel-only, Sparse/MEM or split journal.
    pub fn open_temporal_memory(
        file: File,
        witness: W,
        trace: CellJournalPartitionV1<TemporalTraceConfigV1>,
        memory: CellMemJournalPartitionV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(std::slice::from_ref(&trace), max_records)?;
        if trace.scope.agent_id != memory.scope.agent_id
            || trace.scope.run_id != memory.scope.run_id
            || trace.scope.principal_digest != memory.scope.principal_digest
            || trace.scope.principal_digest.is_zero()
            || trace.scope.cell_id == memory.scope.cell_id
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        let mut table = b"hepta.cell.journal.temporal-memory.v1".to_vec();
        for (kind, scope, definition, frontier, epoch) in [
            (
                0u8,
                &trace.scope,
                trace.definition.semantic_digest()?,
                trace.source_frontier,
                trace.writer_epoch,
            ),
            (
                1u8,
                &memory.scope,
                memory.definition.semantic_digest()?,
                memory.source_frontier,
                memory.writer_epoch,
            ),
        ] {
            table.push(kind);
            for digest in [scope.digest(), definition, frontier] {
                table.extend_from_slice(digest.as_array());
            }
            table.extend_from_slice(&epoch.to_be_bytes());
        }
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(Digest32::of_bytes(&table).as_array());
        Self::open_profile(
            file,
            witness,
            vec![trace],
            vec![memory],
            header,
            max_records,
            Replay::temporal_memory(),
        )
    }

    /// Pin the exact shared head and both current operations. Each half performs
    /// its ordinary validation under one immutable owner borrow. The last witness
    /// read is the observation point. Pending work in either partition refuses.
    pub fn witnessed_temporal_mem_pair(
        &self,
        expected: JournalAnchor,
        trace_operation: &StableId,
        trace_digest: Digest32,
        mem_operation: &StableId,
        mem_digest: Digest32,
    ) -> Result<CellTemporalMemObservationV1, CellExecutionError> {
        self.require_healthy()?;
        let ([trace], [memory]) = (self.specs.as_slice(), self.mem_specs.as_slice()) else {
            return Err(CellExecutionError::JournalCorrupt);
        };
        if self.header.len() != HEADER_BYTES || !self.header.starts_with(MAGIC) {
            return Err(CellExecutionError::JournalCorrupt);
        }
        if self.head != Some(expected) {
            return Err(CellExecutionError::CommitConflict);
        }
        let trace = self.witnessed_checkpoint(&trace.scope, trace_operation, trace_digest)?;
        let memory = self.witnessed_mem_checkpoint(&memory.scope, mem_operation, mem_digest)?;
        if trace.shared_frame_anchor != expected
            || memory.shared_frame_anchor != expected
            || trace.journal_header_digest != memory.journal_header_digest
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(CellTemporalMemObservationV1 { trace, memory })
    }

    /// Reconstruct and compare the complete observation, including both public
    /// snapshots. No commit, recovery or inference can be triggered by this call.
    pub fn require_temporal_mem_current(
        &self,
        original: &CellTemporalMemObservationV1,
    ) -> Result<(), CellExecutionError> {
        let now = self.witnessed_temporal_mem_pair(
            original.trace.shared_frame_anchor,
            &original.trace.receipt.operation_id,
            original.trace.receipt.semantic_request_digest,
            &original.memory.receipt.operation_id,
            original.memory.receipt.operation_digest,
        )?;
        if &now != original {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }
}
