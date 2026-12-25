//! MEM partitions share the surrounding journal's lock, sequence and witness.

use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::cell_mem::*;
use crate::cell_mem_native::plan;
use crate::cell_mem_native::validate_returns;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemJournalPartitionV1 {
    pub scope: CellScopeV1,
    pub definition: CellMemDefinitionV1,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
}

struct Partition {
    definition: CellMemDefinitionV1,
    snapshot: CellMemSnapshotV1,
    pending: Option<CellMemStepInputV1>,
    receipts: Vec<CellMemReceiptV1>,
}

pub(crate) struct CellMemStoreV1(Vec<Partition>);

impl CellMemStoreV1 {
    pub(crate) fn new(specs: &[CellMemJournalPartitionV1]) -> Result<Self, CellExecutionError> {
        if specs.len() > 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut partitions: Vec<Partition> = Vec::with_capacity(specs.len());
        for spec in specs {
            if spec.scope.cell_id != spec.definition.cell_id
                || spec.scope.principal_digest.is_zero()
                || spec.source_frontier.is_zero()
                || spec.writer_epoch == 0
                || partitions.iter().any(|p| p.snapshot.scope == spec.scope)
            {
                return Err(CellExecutionError::ScopeMismatch);
            }
            partitions.push(Partition {
                definition: spec.definition.clone(),
                snapshot: CellMemSnapshotV1 {
                    scope: spec.scope.clone(),
                    definition_digest: spec.definition.semantic_digest()?,
                    source_frontier: spec.source_frontier,
                    writer_epoch: spec.writer_epoch,
                    revision: 0,
                    checkpoint: CellMemPairStateV1::initial(&spec.definition)?,
                },
                pending: None,
                receipts: Vec::new(),
            });
        }
        Ok(Self(partitions))
    }

    pub(crate) fn index(&self, scope: &CellScopeV1) -> Result<usize, CellExecutionError> {
        self.0
            .iter()
            .position(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    pub(crate) fn reservations(&self) -> usize {
        self.0.iter().filter(|p| p.pending.is_some()).count()
    }

    /// Borrow a completed partition before any result material is cloned.
    /// Currentness and the shared independent witness remain the caller's checks.
    pub(crate) fn current_parts(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
    ) -> Result<(&CellMemSnapshotV1, &CellMemReceiptV1), CellExecutionError> {
        let partition = &self.0[self.index(scope)?];
        if partition.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let receipt = partition
            .receipts
            .iter()
            .find(|receipt| &receipt.operation_id == operation_id)
            .ok_or(CellExecutionError::OperationConflict)?;
        if receipt.operation_digest != request_digest {
            return Err(CellExecutionError::OperationConflict);
        }
        Ok((&partition.snapshot, receipt))
    }

    /// Last append, which may predate an owner reset. The reader must
    /// compare its after-state with the current snapshot.
    pub(crate) fn last_committed(
        &self,
        scope: &CellScopeV1,
    ) -> Result<&CellMemReceiptV1, CellExecutionError> {
        self.0[self.index(scope)?]
            .receipts
            .last()
            .ok_or(CellExecutionError::CommitConflict)
    }

    pub(crate) fn snapshot(
        &self,
        scope: &CellScopeV1,
    ) -> Result<CellMemSnapshotV1, CellExecutionError> {
        Ok(self.0[self.index(scope)?].snapshot.clone())
    }

    pub(crate) fn pending(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellMemStepInputV1>, CellExecutionError> {
        Ok(self.0[self.index(scope)?].pending.clone())
    }

    pub(crate) fn lookup(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        digest: Digest32,
    ) -> Result<Option<CellMemReceiptV1>, CellExecutionError> {
        let partition = &self.0[self.index(scope)?];
        if let Some(receipt) = partition
            .receipts
            .iter()
            .find(|r| &r.operation_id == operation)
        {
            return if receipt.operation_digest == digest {
                Ok(Some(receipt.clone()))
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if let Some(pending) = &partition.pending {
            return if &pending.operation_id == operation && pending.digest() != digest {
                Err(CellExecutionError::OperationConflict)
            } else {
                Err(CellExecutionError::InferencePending)
            };
        }
        Ok(None)
    }

    pub(crate) fn prepare(
        &self,
        input: CellMemStepInputV1,
    ) -> Result<CellMemStepEntryV1, CellExecutionError> {
        if let Some(receipt) =
            self.lookup(&input.snapshot.scope, &input.operation_id, input.digest())?
        {
            return Ok(CellMemStepEntryV1::Replayed(Box::new(receipt)));
        }
        let p = &self.0[self.index(&input.snapshot.scope)?];
        if input.snapshot != p.snapshot {
            return Err(CellExecutionError::CommitConflict);
        }
        if p.receipts.len() == 4096 || p.snapshot.revision == u64::MAX {
            return Err(CellExecutionError::CapacityExceeded);
        }
        plan(&p.definition, &input)?;
        Ok(CellMemStepEntryV1::Ready(Box::new(CellMemPreparedV1 {
            definition: p.definition.clone(),
            input,
        })))
    }

    pub(crate) fn check_admission(
        &self,
        prepared: &CellMemPreparedV1,
    ) -> Result<(), CellExecutionError> {
        match self.prepare(prepared.input.clone())? {
            CellMemStepEntryV1::Ready(expected) if expected.definition == prepared.definition => {
                Ok(())
            }
            CellMemStepEntryV1::Ready(_) => Err(CellExecutionError::IncompatibleBundle),
            CellMemStepEntryV1::Replayed(_) => Err(CellExecutionError::OperationAlreadyCommitted),
        }
    }

    pub(crate) fn admit(&mut self, prepared: &CellMemPreparedV1) -> Result<(), CellExecutionError> {
        self.check_admission(prepared)?;
        let index = self.index(&prepared.input.snapshot.scope)?;
        self.0[index].pending = Some(prepared.input.clone());
        Ok(())
    }

    pub(crate) fn check_commit(
        &self,
        proposal: &CellMemProposalV1,
    ) -> Result<Option<CellMemReceiptV1>, CellExecutionError> {
        let input = &proposal.prepared.input;
        let p = &self.0[self.index(&input.snapshot.scope)?];
        if proposal.prepared.definition != p.definition {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let candidate = completed_receipt(proposal)?;
        if let Some(original) = p
            .receipts
            .iter()
            .find(|r| r.operation_id == input.operation_id)
        {
            return if original == &candidate {
                Ok(Some(original.clone()))
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if p.snapshot != input.snapshot {
            return Err(CellExecutionError::CommitConflict);
        }
        if p.pending.as_ref() != Some(input) {
            return Err(CellExecutionError::InferenceNotAdmitted);
        }
        if p.receipts.len() == 4096 || p.snapshot.revision == u64::MAX {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(None)
    }

    pub(crate) fn commit(
        &mut self,
        proposal: CellMemProposalV1,
    ) -> Result<CellMemReceiptV1, CellExecutionError> {
        if let Some(receipt) = self.check_commit(&proposal)? {
            return Ok(receipt);
        }
        let receipt = completed_receipt(&proposal)?;
        let index = self.index(&receipt.before.scope)?;
        let p = &mut self.0[index];
        p.snapshot = receipt.after.clone();
        p.receipts.push(receipt.clone());
        p.pending = None;
        Ok(receipt)
    }

    pub(crate) fn check_reset(
        &self,
        scope: &CellScopeV1,
        frontier: Digest32,
        epoch: u64,
    ) -> Result<(), CellExecutionError> {
        let p = &self.0[self.index(scope)?];
        if p.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if frontier.is_zero() || epoch <= p.snapshot.writer_epoch {
            return Err(CellExecutionError::CommitConflict);
        }
        if p.snapshot.revision == u64::MAX {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }

    pub(crate) fn reset(
        &mut self,
        scope: &CellScopeV1,
        frontier: Digest32,
        epoch: u64,
    ) -> Result<(), CellExecutionError> {
        self.check_reset(scope, frontier, epoch)?;
        let index = self.index(scope)?;
        let checkpoint = CellMemPairStateV1::initial(&self.0[index].definition)?;
        let p = &mut self.0[index];
        p.snapshot.source_frontier = frontier;
        p.snapshot.writer_epoch = epoch;
        p.snapshot.revision += 1;
        p.snapshot.checkpoint = checkpoint;
        Ok(())
    }
}

fn completed_receipt(proposal: &CellMemProposalV1) -> Result<CellMemReceiptV1, CellExecutionError> {
    let checkpoint = validate_returns(&proposal.prepared, &proposal.returns)?;
    if checkpoint != proposal.checkpoint {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    let input = &proposal.prepared.input;
    let mut after = input.snapshot.clone();
    after.revision = after
        .revision
        .checked_add(1)
        .ok_or(CellExecutionError::CapacityExceeded)?;
    after.checkpoint = checkpoint;
    Ok(CellMemReceiptV1 {
        operation_id: input.operation_id.clone(),
        operation_digest: input.digest(),
        before: input.snapshot.clone(),
        after,
        native_calls: proposal.returns.len(),
        dispatch_wall_nanos: proposal.dispatch_wall_nanos,
    })
}
