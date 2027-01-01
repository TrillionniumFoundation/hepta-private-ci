use std::cell::Cell as Counter;
use std::error::Error;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::*;
use crate::*;

#[derive(Clone, Copy, Debug)]
enum PendingFault {
    ReadError,
    Missing,
    ConflictingOperation,
}

/// Delegate admission, measurement, and state to the real embedded owner.
/// Only its post-measurement pending observation is faulted.
struct AccountingOwner {
    inner: CellPartitionOwnerV1,
    fault: PendingFault,
    writes: usize,
    pending_reads: Counter<usize>,
}

impl CellStateOwnerV1 for AccountingOwner {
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
        self.pending_reads.set(self.pending_reads.get() + 1);
        let pending = self.inner.pending_inference(scope)?;
        match self.fault {
            PendingFault::ReadError => Err(CellExecutionError::OwnerUnavailable),
            PendingFault::Missing => Ok(None),
            PendingFault::ConflictingOperation => Ok(pending.map(|mut admission| {
                admission.operation_id = id("different-operation");
                admission
            })),
        }
    }

    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<(), CellExecutionError> {
        self.writes += 1;
        self.inner.record_host_queue_age(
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
        self.inner.lookup(scope, operation_id, semantic_request_digest)
    }

    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.inner.snapshot(scope)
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

#[test]
fn pending_failures_preserve_native_error_and_prevent_redispatch() {
    for fault in [
        PendingFault::ReadError,
        PendingFault::Missing,
        PendingFault::ConflictingOperation,
    ] {
        for backend in [None, Some(NeuronModelError::Unavailable)] {
            let inner = owner(&["run1"]);
            let snapshot = checked(inner.snapshot(&scope("run1")));
            let first = checked(prepare_cell_step(
                &definition(),
                &inner,
                &Encoder,
                input("run1"),
                /*now_micros*/ 10,
            ));
            let duplicate = checked(prepare_cell_step(
                &definition(),
                &inner,
                &Encoder,
                input("run1"),
                /*now_micros*/ 10,
            ));
            let mut expected_pending = checked(admission_for_step(&first, /*now_micros*/ 11));
            expected_pending.host_queue_age_micros = Some(7);
            let mut owner = AccountingOwner {
                inner,
                fault,
                writes: 0,
                pending_reads: Counter::new(/*value*/ 0),
            };
            let mut control = RecordedControl::new();
            control.failure = backend;
            let mut samples = 0;
            let error = infer_cell_with_clock(first, &mut owner, &mut control, || {
                let now = [11, 18][samples];
                samples += 1;
                now
            })
            .expect_err("post-dispatch accounting must fail closed");
            let accounting = match fault {
                PendingFault::ReadError => CellExecutionError::OwnerUnavailable,
                PendingFault::Missing => CellExecutionError::InferenceNotAdmitted,
                PendingFault::ConflictingOperation => CellExecutionError::OperationConflict,
            };
            let expected = match backend {
                Some(backend) => CellExecutionError::BackendAndAccounting {
                    backend,
                    accounting: Box::new(accounting),
                },
                None => accounting,
            };
            assert_eq!(error, expected, "{fault:?} / {backend:?}");
            assert_eq!(
                error
                    .source()
                    .and_then(|source| source.downcast_ref::<NeuronModelError>()),
                backend.as_ref()
            );
            assert_eq!(
                checked(owner.inner.pending_inference(&scope("run1"))),
                Some(expected_pending.clone())
            );
            assert_eq!(checked(owner.inner.snapshot(&scope("run1"))), snapshot);
            assert!(matches!(
                infer_cell_with_clock(duplicate, &mut owner, &mut control, || 19),
                Err(CellExecutionError::InferencePending)
            ));
            assert_eq!(
                (
                    samples,
                    owner.writes,
                    owner.pending_reads.get(),
                    control.executions,
                    control.reads,
                ),
                (2, 1, 1, 1, 0)
            );
            assert_eq!(
                checked(owner.inner.pending_inference(&scope("run1"))),
                Some(expected_pending)
            );
        }
    }
}
