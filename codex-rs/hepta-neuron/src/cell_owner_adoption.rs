//! Explicit in-process definition cutover on the existing state owner.
//! The host supplies separately admitted artifact/runtime definitions. Owning
//! this mutable state owner is the write capability; numerical/publication
//! receipts do not create it. This is not a durable journal transition.
use super::CellPartitionOwnerV1;
use crate::{CellCheckpointV1, CellDefinitionV1, CellExecutionError, CellKernelV1,
    CellOwnerSnapshotV1, CellScopeV1, CellStateOwnerV1, SparseConfig};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};

/// Exact reset-only successor request. All fields are observations supplied by
/// the host, not proof of artifact selection, qualification or source permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDefinitionAdoptionV1<K: CellKernelV1 = SparseConfig> {
    pub operation_id: StableId,
    pub expected: CellOwnerSnapshotV1<K>,
    pub predecessor: CellDefinitionV1<K>,
    pub successor: CellDefinitionV1<K>,
}

impl<K: CellKernelV1> CellDefinitionAdoptionV1<K> {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        let before = self.predecessor.semantic_digest()?;
        let after = self.successor.semantic_digest()?;
        if self.operation_id.as_str().len() > 1024
            || self.expected.scope.cell_id != self.predecessor.cell_id
            || self.successor.cell_id != self.predecessor.cell_id
            || self.expected.definition_digest != before
            || self.predecessor.bundle_digest == self.successor.bundle_digest
            || self.predecessor.runtime.generation.get().checked_add(1)
                != Some(self.successor.runtime.generation.get())
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let mut bytes = b"hepta.cell.definition-adoption.reset.v1\0".to_vec();
        let id = self.operation_id.as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
        bytes.extend_from_slice(id);
        for digest in [self.expected.scope.digest(), before, after, self.expected.source_frontier,
            self.expected.checkpoint.as_ref().map_or(Digest32::ZERO, CellCheckpointV1::digest)]
        {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [self.expected.writer_epoch, self.expected.revision] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Historical evidence generated and retained by the actual in-process owner.
/// Replay never switches a later state back. Present use still needs fresh
/// artifact/source checks and the exact current owner snapshot.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDefinitionAdoptionReceiptV1 {
    operation_id: StableId,
    request_digest: Digest32,
    scope: CellScopeV1,
    predecessor_definition: Digest32,
    successor_definition: Digest32,
    successor_bundle: Digest32,
    source_frontier: Digest32,
    generation: Generation,
    discarded_checkpoint: Digest32,
    writer_epoch: u64,
    revision: u64,
}
impl CellDefinitionAdoptionReceiptV1 {
    pub fn operation_id(&self) -> &StableId { &self.operation_id }
    pub fn request_digest(&self) -> Digest32 { self.request_digest }
    pub fn scope(&self) -> &CellScopeV1 { &self.scope }
    pub fn predecessor_definition(&self) -> Digest32 { self.predecessor_definition }
    pub fn successor_definition(&self) -> Digest32 { self.successor_definition }
    pub fn successor_bundle(&self) -> Digest32 { self.successor_bundle }
    pub fn source_frontier(&self) -> Digest32 { self.source_frontier }
    pub fn generation(&self) -> Generation { self.generation }
    pub fn discarded_checkpoint(&self) -> Digest32 { self.discarded_checkpoint }
    pub fn writer_epoch(&self) -> u64 { self.writer_epoch }
    pub fn revision(&self) -> u64 { self.revision }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}


/// A checked transition holding exclusive access to the original partition.
/// Dropping it preserves semantic state. The host can perform its last live
/// artifact/source checks before calling the infallible in-memory commit.
pub struct PreparedCellDefinitionAdoptionV1<'a, K: CellKernelV1 = SparseConfig> {
    partition: &'a mut super::Partition<K>,
    receipt: CellDefinitionAdoptionReceiptV1,
    retained: Option<CellDefinitionAdoptionReceiptV1>,
}
impl<K: CellKernelV1> PreparedCellDefinitionAdoptionV1<'_, K> {
    pub fn commit(self) -> CellDefinitionAdoptionReceiptV1 {
        if let Some(retained) = self.retained {
            self.partition.snapshot.definition_digest = self.receipt.successor_definition;
            self.partition.snapshot.writer_epoch = self.receipt.writer_epoch;
            self.partition.snapshot.revision = self.receipt.revision;
            self.partition.snapshot.checkpoint = None;
            self.partition.adoptions.push(retained);
        }
        self.receipt
    }
}

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    /// Read exact original owner history. It grants no present-use authority and
    /// does not require today's state to remain at this historical generation.
    pub fn acknowledged_definition_adoption(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
    ) -> Result<Option<CellDefinitionAdoptionReceiptV1>, CellExecutionError> {
        let partition = self.partitions.iter().find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        match partition.adoptions.iter().find(|receipt| &receipt.operation_id == operation_id) {
            Some(receipt) if receipt.request_digest == request_digest => Ok(Some(receipt.clone())),
            Some(_) => Err(CellExecutionError::OperationConflict),
            None => Ok(None),
        }
    }

    /// Admit one exactly-next numeric definition and reset temporal state.
    ///
    /// The host must independently authorize the actual artifact/runtime
    /// cutover. No calibration, new definition or adoption grant is synthesized.
    /// Existing fence, pending-dispatch, snapshot, role and capacity gates apply.
    /// Exclusive mutable ownership serializes this bounded in-memory mutation;
    /// the durable CellOwnerJournalV1's frozen definition table is unchanged.
    pub fn admit_successor_and_reset(
        &mut self,
        request: &CellDefinitionAdoptionV1<K>,
    ) -> Result<CellDefinitionAdoptionReceiptV1, CellExecutionError> {
        Ok(self.prepare_successor_and_reset(request)?.commit())
    }

    /// Same checked transition, with the final semantic mutation deferred while
    /// the caller retains exclusive access through the returned opaque value.
    pub fn prepare_successor_and_reset(
        &mut self,
        request: &CellDefinitionAdoptionV1<K>,
    ) -> Result<PreparedCellDefinitionAdoptionV1<'_, K>, CellExecutionError> {
        let request_digest = request.digest()?;
        let scope = &request.expected.scope;
        let partition = self.partitions.iter().find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if let Some(receipt) = partition.adoptions.iter()
            .find(|receipt| receipt.operation_id == request.operation_id)
        {
            if receipt.request_digest != request_digest {
                return Err(CellExecutionError::OperationConflict);
            }
            let receipt = receipt.clone();
            let partition = self.partitions.iter_mut().find(|p| &p.snapshot.scope == scope)
                .ok_or(CellExecutionError::ScopeMismatch)?;
            return Ok(PreparedCellDefinitionAdoptionV1 { partition, receipt, retained: None });
        }
        self.require_writable(scope)?;
        if let Some(seal) = request.successor.native.role_seal() {
            seal.check_scope(scope)?;
        }
        if partition.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if partition.snapshot != request.expected {
            return Err(CellExecutionError::CommitConflict);
        }
        if partition.receipts.iter().any(|r| r.operation_id == request.operation_id) {
            return Err(CellExecutionError::OperationConflict);
        }
        if partition.receipts.len() + partition.adoptions.len() >= self.max_receipts_per_partition {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let writer_epoch = partition.snapshot.writer_epoch.checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let revision = partition.snapshot.revision.checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let receipt = CellDefinitionAdoptionReceiptV1 {
            operation_id: request.operation_id.clone(), request_digest, scope: scope.clone(),
            predecessor_definition: request.expected.definition_digest,
            successor_definition: request.successor.semantic_digest()?,
            successor_bundle: request.successor.bundle_digest,
            source_frontier: request.expected.source_frontier,
            generation: request.successor.runtime.generation,
            discarded_checkpoint: request.expected.checkpoint.as_ref()
                .map_or(Digest32::ZERO, CellCheckpointV1::digest),
            writer_epoch, revision,
        };
        let retained = receipt.clone();
        let partition = self.partitions.iter_mut().find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        partition.adoptions.try_reserve(1).map_err(|_| CellExecutionError::CapacityExceeded)?;
        // All allocation and validation precede the eventual installation.
        // Old committed receipts remain historical after the infallible commit.
        Ok(PreparedCellDefinitionAdoptionV1 { partition, receipt, retained: Some(retained) })
    }
}

#[cfg(test)]
#[path = "cell_owner_adoption_tests.rs"]
mod tests;
