//! Shared pure install validation for the live append and complete cold prefix.

use super::MAGIC;
use super::Material;
use super::PreparedSparseSplitV1;
use super::SparseSplitReceiptV1;
use super::SparseSplitRequestV1;
use super::State;
use super::codec;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellJournalPartitionV1;
use crate::CellOwnerJournalV1;
use crate::CellOwnerSnapshotV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::cell_owner::SplitOwnerDelta;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) fn snapshot_context(
    snapshot: &CellOwnerSnapshotV1,
) -> Result<Digest32, CellExecutionError> {
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .ok_or(CellExecutionError::CommitConflict)?;
    let mut bytes = b"hepta.cell.split.full-snapshot.v1".to_vec();
    for digest in [
        crate::CellScopeV1::digest(&snapshot.scope),
        snapshot.definition_digest,
        snapshot.source_frontier,
        checkpoint.split_context_digest(),
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&snapshot.writer_epoch.to_be_bytes());
    bytes.extend_from_slice(&snapshot.revision.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

fn validate(
    specs: &[CellJournalPartitionV1],
    state: &State,
    owner: &CellPartitionOwnerV1,
    header: Digest32,
    before: JournalAnchor,
    request: SparseSplitRequestV1,
) -> Result<Material, CellExecutionError> {
    if state.receipt.is_some() {
        return Err(CellExecutionError::OperationAlreadyCommitted);
    }
    let request_digest = SparseSplitRequestV1::digest(&request)?;
    let descriptor = &state.descriptor;
    if request.descriptor_digest != super::SparseSplitDescriptorV1::digest(descriptor)? {
        return Err(CellExecutionError::OperationConflict);
    }
    let indices = descriptor.indices(specs)?;
    let parent_spec = &specs[indices[0]];
    if owner.pending_inference(&parent_spec.scope)?.is_some() {
        return Err(CellExecutionError::InferencePending);
    }
    let parent = owner.snapshot(&parent_spec.scope)?;
    let parent_receipt = owner
        .lookup(
            &parent_spec.scope,
            &request.parent_operation_id,
            request.parent_semantic_request_digest,
        )?
        .ok_or(CellExecutionError::OperationConflict)?;
    let checkpoint = parent
        .checkpoint
        .as_ref()
        .ok_or(CellExecutionError::CommitConflict)?;
    if parent.definition_digest != parent_spec.definition.semantic_digest()?
        || parent_receipt.scope != parent.scope
        || parent_receipt.source_frontier != parent.source_frontier
        || parent_receipt.bundle_digest != parent_spec.definition.bundle_digest
        || parent_receipt.checkpoint_after != crate::SparseCheckpoint::digest(checkpoint)
        || checkpoint.body_digest() != parent_spec.definition.bundle_digest
    {
        return Err(CellExecutionError::CommitConflict);
    }
    let projected = checkpoint
        .split_state_v1(&descriptor.partition)
        .map_err(|_| CellExecutionError::StateTransitionRejected)?;
    let epoch = parent
        .writer_epoch
        .checked_add(1)
        .ok_or(CellExecutionError::CapacityExceeded)?;
    let parent_context = snapshot_context(&parent)?;
    let mut children = Vec::with_capacity(2);
    for (index, child) in projected.into_iter().enumerate() {
        let spec = &specs[indices[index + 1]];
        if child.parent_config_digest != parent_spec.definition.runtime.native_config_digest
            || child.parent_scope != crate::CellScopeV1::digest(&parent.scope)
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let definition = spec.definition.semantic_digest()?;
        let mut binding = b"hepta.cell.split.seed-input.v1".to_vec();
        for digest in [
            header,
            before.checkpoint_digest,
            request_digest,
            parent_context,
            crate::CellScopeV1::digest(&spec.scope),
            definition,
        ] {
            binding.extend_from_slice(digest.as_array());
        }
        binding.extend_from_slice(&before.sequence.to_be_bytes());
        let seed = checkpoint
            .checked_split_seed(
                child,
                &spec.definition.native,
                spec.definition.bundle_digest,
                Digest32::of_bytes(&binding),
            )
            .map_err(|_| CellExecutionError::StateTransitionRejected)?;
        children.push(CellOwnerSnapshotV1 {
            scope: spec.scope.clone(),
            definition_digest: definition,
            source_frontier: parent.source_frontier,
            writer_epoch: epoch,
            revision: 1,
            checkpoint: Some(seed),
        });
    }
    let children: [CellOwnerSnapshotV1; 2] = children
        .try_into()
        .map_err(|_| CellExecutionError::InvalidDefinition)?;
    owner.check_split_install(&parent, children.clone())?;
    Ok(Material {
        request,
        header,
        before,
        parent,
        parent_receipt,
        children,
    })
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    fn require_split_witness(&self) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        if self.split.is_none() || !self.header.starts_with(MAGIC) {
            return Err(CellExecutionError::InvalidDefinition);
        }
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }

    /// Query a historical install, never the current state of a child. The
    /// original shared owner/witness are required even for exact retries.
    pub fn lookup_sparse_split(
        &self,
        operation: &StableId,
        request_digest: Digest32,
    ) -> Result<Option<SparseSplitReceiptV1>, CellExecutionError> {
        self.require_split_witness()?;
        if request_digest.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let state = self
            .split
            .as_ref()
            .ok_or(CellExecutionError::InvalidDefinition)?;
        match &state.receipt {
            Some(receipt) if &receipt.material.request.operation_id == operation => {
                if SparseSplitRequestV1::digest(&receipt.material.request)? != request_digest {
                    return Err(CellExecutionError::OperationConflict);
                }
                Ok(Some(receipt.clone()))
            }
            Some(_) | None => Ok(None),
        }
    }

    /// Read and validate owned state without writing, repairing or dispatching.
    /// No caller-supplied checkpoint or migration output is accepted.
    pub fn prepare_sparse_split(
        &self,
        request: SparseSplitRequestV1,
    ) -> Result<PreparedSparseSplitV1, CellExecutionError> {
        self.require_split_witness()?;
        let state = self
            .split
            .as_ref()
            .ok_or(CellExecutionError::InvalidDefinition)?;
        let before = self.head.ok_or(CellExecutionError::CommitConflict)?;
        let material = validate(
            &self.specs,
            state,
            &self.owner,
            Digest32::of_bytes(&self.header),
            before,
            request,
        )?;
        let payload = codec::encode(&material)?;
        self.check_reserved_capacity(payload.len(), self.pending_record_reservations())?;
        Ok(PreparedSparseSplitV1 { material, payload })
    }

    /// Atomically retire the quiescent parent and install both checked seeds.
    /// This does not install an Agentd body, select artifacts or change a route.
    pub fn commit_sparse_split(
        &mut self,
        prepared: PreparedSparseSplitV1,
    ) -> Result<SparseSplitReceiptV1, CellExecutionError> {
        if let Some(receipt) = self.lookup_sparse_split(
            &prepared.material.request.operation_id,
            SparseSplitRequestV1::digest(&prepared.material.request)?,
        )? {
            if receipt.material != prepared.material {
                return Err(CellExecutionError::CommitConflict);
            }
            return Ok(receipt);
        }
        let state = self
            .split
            .as_ref()
            .ok_or(CellExecutionError::InvalidDefinition)?;
        let before = self.head.ok_or(CellExecutionError::CommitConflict)?;
        let material = validate(
            &self.specs,
            state,
            &self.owner,
            Digest32::of_bytes(&self.header),
            before,
            prepared.material.request.clone(),
        )?;
        if material != prepared.material || codec::encode(&material)? != prepared.payload {
            return Err(CellExecutionError::CommitConflict);
        }
        self.check_reserved_capacity(prepared.payload.len(), self.pending_record_reservations())?;
        let delta: SplitOwnerDelta = self
            .owner
            .check_split_install(&material.parent, material.children.clone())?;
        let installed_anchor =
            super::super::next_anchor(&self.header, self.head, &prepared.payload)?;
        let receipt = SparseSplitReceiptV1 {
            material,
            installed_anchor,
        };
        let next_state = State {
            descriptor: state.descriptor.clone(),
            receipt: Some(receipt.clone()),
        };
        self.persist(prepared.payload)?;
        self.owner.apply_split_install(delta);
        self.split = Some(next_state);
        Ok(receipt)
    }
}

pub(in crate::cell_journal) fn apply_record(
    payload: &[u8],
    specs: &[CellJournalPartitionV1],
    header: &[u8],
    before: Option<JournalAnchor>,
    after: JournalAnchor,
    owner: &mut CellPartitionOwnerV1,
    state: &mut State,
) -> Result<(), CellExecutionError> {
    let (request, recorded_before) = codec::decode(payload)?;
    if before != Some(recorded_before) || !header.starts_with(MAGIC) {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let material = validate(
        specs,
        state,
        owner,
        Digest32::of_bytes(header),
        recorded_before,
        request,
    )?;
    if codec::encode(&material)? != payload {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let delta: SplitOwnerDelta =
        owner.check_split_install(&material.parent, material.children.clone())?;
    owner.apply_split_install(delta);
    state.receipt = Some(SparseSplitReceiptV1 {
        material,
        installed_anchor: after,
    });
    Ok(())
}
