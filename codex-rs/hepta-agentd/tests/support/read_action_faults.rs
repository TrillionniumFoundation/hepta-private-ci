//! The canonical owner remains responsible for all state. This adapter models a
//! remote owner's changed snapshot and a real operation-pool close at readback.

use std::cell::Cell;
use std::time::Duration;

use codex_hepta_neuron::*;
use codex_hepta_operations::DurableOperationStore;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) enum AtSnapshot {
    Drift(usize),
    CloseAfterRead(DurableOperationStore),
}

pub(super) struct Owner {
    inner: CellPartitionOwnerV1,
    snapshots: Cell<usize>,
    fault: AtSnapshot,
}

impl Owner {
    pub(super) fn new(inner: CellPartitionOwnerV1, fault: AtSnapshot) -> Self {
        Self {
            inner,
            snapshots: Cell::new(0),
            fault,
        }
    }
    pub(super) fn snapshot_count(&self) -> usize {
        self.snapshots.get()
    }
}

impl CellStateOwnerV1 for Owner {
    fn admit_inference(
        &mut self,
        admission: CellInferenceAdmissionV1,
    ) -> Result<(), CellExecutionError> {
        self.inner.admit_inference(admission)
    }
    fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.inner.pending_inference(scope)
    }
    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<(), CellExecutionError> {
        self.inner
            .record_host_queue_age(scope, operation_id, request_digest, host_queue_age_micros)
    }
    fn lookup(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.inner
            .lookup(scope, operation_id, semantic_request_digest)
    }
    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        let count = self.snapshots.get() + 1;
        self.snapshots.set(count);
        let mut snapshot = self.inner.snapshot(scope)?;
        match &self.fault {
            AtSnapshot::Drift(at) if count >= *at => {
                snapshot.writer_epoch += 1;
            }
            AtSnapshot::CloseAfterRead(operations) if count == 3 => {
                let operations = operations.clone();
                let (sent, received) = std::sync::mpsc::channel();
                tokio::spawn(async move {
                    operations.close().await;
                    let _ = sent.send(());
                });
                received
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            }
            AtSnapshot::Drift(_) | AtSnapshot::CloseAfterRead(_) => {}
        }
        Ok(snapshot)
    }
    fn commit(
        &mut self,
        proposal: CellStateProposalV1,
        now_micros: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.inner.commit(proposal, now_micros)
    }
    fn reconcile(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        operation_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.inner.reconcile(scope, operation_id, operation_digest)
    }
}
