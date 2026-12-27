//! New composite domains; existing Sparse/MEM and journal identity bytes stay unchanged.

use super::BorrowedReadSet;
use super::CellSparseMemReadSetQueryV1;
use super::CellSparseMemWitnessedReadSetV1;
use super::measure;
use crate::CellExecutionError;
use crate::CellMemSnapshotV1;
use crate::CellScopeV1;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

fn push_scope(bytes: &mut Vec<u8>, scope: &CellScopeV1) {
    push_id(bytes, &scope.agent_id);
    push_id(bytes, &scope.cell_id);
    push_id(bytes, &scope.run_id);
    bytes.extend_from_slice(scope.principal_digest.as_array());
}

fn push_anchor(bytes: &mut Vec<u8>, header: Digest32, anchor: JournalAnchor) {
    bytes.extend_from_slice(header.as_array());
    bytes.extend_from_slice(&anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
}

fn push_mem_snapshot(bytes: &mut Vec<u8>, snapshot: &CellMemSnapshotV1) {
    push_scope(bytes, &snapshot.scope);
    bytes.extend_from_slice(snapshot.definition_digest.as_array());
    bytes.extend_from_slice(snapshot.source_frontier.as_array());
    bytes.extend_from_slice(&snapshot.writer_epoch.to_be_bytes());
    bytes.extend_from_slice(&snapshot.revision.to_be_bytes());
    bytes.extend_from_slice(snapshot.checkpoint.digest().as_array());
}

impl CellSparseMemReadSetQueryV1 {
    pub(super) fn require_scope_relation(&self) -> Result<(), CellExecutionError> {
        let sparse = &self.sparse.scope;
        let mem = &self.mem.scope;
        if sparse.agent_id != mem.agent_id
            || sparse.run_id != mem.run_id
            || sparse.principal_digest != mem.principal_digest
            || sparse.principal_digest == Digest32::ZERO
            || sparse.cell_id == mem.cell_id
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(())
    }

    /// Bounded identity of the original read plan, without freshness.
    pub fn identity_digest(&self) -> Result<Digest32, CellExecutionError> {
        measure::query_bytes(self)?;
        self.require_scope_relation()?;
        let mut bytes = b"hepta.cell.sparse-mem-query.v1\0".to_vec();
        push_anchor(
            &mut bytes,
            self.journal_header_digest,
            self.shared_frame_anchor,
        );
        for (kind, scope, definition, frontier, epoch, revision, checkpoint, operation, request) in [
            (
                0_u8,
                &self.sparse.scope,
                self.sparse.definition_digest,
                self.sparse.source_frontier,
                self.sparse.writer_epoch,
                self.sparse.revision,
                self.sparse.checkpoint_digest,
                &self.sparse.operation_id,
                self.sparse.semantic_request_digest,
            ),
            (
                1_u8,
                &self.mem.scope,
                self.mem.definition_digest,
                self.mem.source_frontier,
                self.mem.writer_epoch,
                self.mem.revision,
                self.mem.checkpoint_digest,
                &self.mem.operation_id,
                self.mem.request_digest,
            ),
        ] {
            bytes.push(kind);
            push_scope(&mut bytes, scope);
            for value in [definition, frontier, checkpoint, request] {
                bytes.extend_from_slice(value.as_array());
            }
            for value in [epoch, revision] {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
            push_id(&mut bytes, operation);
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

impl CellSparseMemWitnessedReadSetV1 {
    /// Bind complete source identities and receipts under the common head.
    /// This neither authenticates the owner nor grants future freshness.
    pub fn state_digest(&self) -> Result<Digest32, CellExecutionError> {
        let parts = BorrowedReadSet {
            sparse_snapshot: &self.sparse.partition_snapshot,
            sparse_receipt: &self.sparse.receipt,
            mem_snapshot: &self.mem.partition_snapshot,
            mem_receipt: &self.mem.receipt,
        };
        let measured = measure::material_bytes(&parts)?;
        if measured != self.logical_material_bytes
            || self.sparse.journal_header_digest != self.journal_header_digest
            || self.mem.journal_header_digest != self.journal_header_digest
            || self.sparse.shared_frame_anchor != self.shared_frame_anchor
            || self.mem.shared_frame_anchor != self.shared_frame_anchor
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let mut bytes = b"hepta.cell.sparse-mem-state.v1\0".to_vec();
        push_anchor(
            &mut bytes,
            self.journal_header_digest,
            self.shared_frame_anchor,
        );
        let snapshot = parts.sparse_snapshot;
        push_scope(&mut bytes, &snapshot.scope);
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        for digest in [
            snapshot.definition_digest,
            snapshot.source_frontier,
            checkpoint.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [snapshot.writer_epoch, snapshot.revision] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        let receipt = parts.sparse_receipt;
        push_id(&mut bytes, &receipt.operation_id);
        push_scope(&mut bytes, &receipt.scope);
        for digest in [
            receipt.operation_digest,
            receipt.semantic_request_digest,
            receipt.bundle_digest,
            receipt.source_frontier,
            receipt.checkpoint_before,
            receipt.checkpoint_after,
            receipt.model_output_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for values in [
            &receipt.representation.drive_q24,
            &receipt.representation.prediction_q24,
        ] {
            bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
            for value in values {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        bytes.extend_from_slice(&(receipt.policy.len() as u64).to_be_bytes());
        for entry in &receipt.policy {
            push_id(&mut bytes, &entry.candidate_id);
            bytes.push(u8::from(entry.allowed));
            bytes.extend_from_slice(&entry.probability_ppm.to_be_bytes());
        }
        push_id(&mut bytes, &receipt.selected_candidate);
        bytes.extend_from_slice(&receipt.confidence_ppm.to_be_bytes());
        bytes.extend_from_slice(&receipt.ood_ppm.to_be_bytes());
        bytes.push(u8::from(receipt.deadline_exceeded));
        let cost = &receipt.cost;
        for value in [
            cost.model_latency_micros,
            cost.queue_age_micros,
            cost.resident_bytes,
            cost.transient_allocation_bytes,
            cost.checkpoint_bytes,
            u64::try_from(cost.consumed_input_bytes)
                .map_err(|_| CellExecutionError::CapacityExceeded)?,
            u64::try_from(cost.truncated_input_bytes)
                .map_err(|_| CellExecutionError::CapacityExceeded)?,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.push(u8::from(receipt.authority.grants_any()));
        push_mem_snapshot(&mut bytes, parts.mem_snapshot);
        push_id(&mut bytes, &parts.mem_receipt.operation_id);
        bytes.extend_from_slice(parts.mem_receipt.operation_digest.as_array());
        push_mem_snapshot(&mut bytes, &parts.mem_receipt.before);
        push_mem_snapshot(&mut bytes, &parts.mem_receipt.after);
        let calls = u64::try_from(parts.mem_receipt.native_calls)
            .map_err(|_| CellExecutionError::CapacityExceeded)?;
        bytes.extend_from_slice(&calls.to_be_bytes());
        bytes.extend_from_slice(&parts.mem_receipt.dispatch_wall_nanos.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}
