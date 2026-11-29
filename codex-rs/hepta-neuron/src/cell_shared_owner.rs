//! Exactly one original state owner, with a separate pending-only read view.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;

use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInferenceAdmissionV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::CellStateProposalV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// The sole mutation facade returned with the feature port. This is deliberately
/// not Clone and exposes neither its mutex nor the underlying journal handle.
pub struct SharedCellStateOwnerV1<O: CellStateOwnerV1>(Arc<Mutex<O>>);
pub(crate) struct PendingView<O: CellStateOwnerV1>(Arc<Mutex<O>>);

pub(crate) fn share<O: CellStateOwnerV1>(owner: O) -> (SharedCellStateOwnerV1<O>, PendingView<O>) {
    let owner = Arc::new(Mutex::new(owner));
    (
        SharedCellStateOwnerV1(Arc::clone(&owner)),
        PendingView(owner),
    )
}

impl<O: CellStateOwnerV1> SharedCellStateOwnerV1<O> {
    fn lock(&self) -> Result<MutexGuard<'_, O>, CellExecutionError> {
        self.0
            .lock()
            .map_err(|_| CellExecutionError::OwnerUnavailable)
    }
}

impl<O: CellStateOwnerV1> PendingView<O> {
    pub(crate) fn read(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        let owner = self
            .0
            .lock()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let admission = owner.pending_inference(scope)?;
        if let Some(admission) = &admission
            && owner.snapshot(scope)? != admission.snapshot
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(admission)
    }
}

impl<O: CellStateOwnerV1> CellStateOwnerV1 for SharedCellStateOwnerV1<O> {
    fn admit_inference(
        &mut self,
        admission: CellInferenceAdmissionV1,
    ) -> Result<(), CellExecutionError> {
        self.lock()?.admit_inference(admission)
    }
    fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.lock()?.pending_inference(scope)
    }
    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<(), CellExecutionError> {
        self.lock()?.record_host_queue_age(
            scope,
            operation_id,
            request_digest,
            host_queue_age_micros,
        )
    }
    fn lookup(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.lock()?
            .lookup(scope, operation_id, semantic_request_digest)
    }
    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.lock()?.snapshot(scope)
    }
    fn commit(
        &mut self,
        proposal: CellStateProposalV1,
        now_micros: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.lock()?.commit(proposal, now_micros)
    }
    fn reconcile(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        operation_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.lock()?
            .reconcile(scope, operation_id, operation_digest)
    }
}
