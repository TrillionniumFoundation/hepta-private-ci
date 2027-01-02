//! Original journal admission and readback through a trusted host worker port.
//! The host authenticates the executable/archive and clock epoch. Public data
//! returned by a port is not self-authenticating authority or a commit API.

use std::future::Future;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellGaussianAdmissionV1;
use crate::CellGaussianDispatchV1;
use crate::CellGaussianInputV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianReceiptV1;
use crate::CellGaussianWorkerBindingV1;
use crate::CellGaussianWorkerCostV1;
use crate::CellKernelV1;
use crate::CellOwnerJournalV1;
use crate::CellScopeV1;
use crate::cell_gaussian_journal_types::ReturnedGaussianWorkerV1;

/// The original host's monotonic epoch must remain consistent with the journal.
/// Clock failure is not replaced with zero or with recovery elapsed time.
pub trait CellGaussianHostClockV1: Send + Sync {
    fn now_micros(&self) -> Result<u64, CellExecutionError>;
}

/// Complete observed normal-return data from the original trusted host port.
/// Constructing this data is not proof of execution and grants no state write.
pub struct CellGaussianWorkerReadbackV1 {
    pub invocation_digest: Digest32,
    pub request_digest: Digest32,
    pub worker_digest: Digest32,
    pub archive_digest: Digest32,
    pub completed_at_micros: u64,
    pub cost: CellGaussianWorkerCostV1,
    pub output: Box<[u8]>,
    pub cancellation_observed: bool,
}

/// Implement only against the original pinned worker and retained owned task.
/// dispatch consumes the non-Clone, witnessed handle once. read_normal_return
/// must only inspect that original invocation: no dispatch, retry or inference.
/// release_receipt may drop a retained task only after its original complete
/// return has been acknowledged by this journal. None never permits a replay.
pub trait CellGaussianWorkerPortV1 {
    fn binding(&self) -> CellGaussianWorkerBindingV1;
    fn now_micros(&self) -> Result<u64, CellExecutionError>;
    fn cancelled(&self) -> bool;

    fn dispatch(
        &mut self,
        dispatch: CellGaussianDispatchV1<CellGaussianKernelV1>,
    ) -> impl Future<Output = Result<(), CellExecutionError>> + Send;

    fn read_normal_return<'a>(
        &'a mut self,
        admission: &'a CellGaussianAdmissionV1<CellGaussianKernelV1>,
    ) -> impl Future<Output = Result<Option<CellGaussianWorkerReadbackV1>, CellExecutionError>> + Send + 'a;

    /// Missing failure capability remains UNKNOWN. Cancellation alone is not
    /// a failed terminal; only original completed wait/reap may supply one.
    fn read_terminal_failure<'a>(
        &'a mut self,
        _admission: &'a CellGaussianAdmissionV1<CellGaussianKernelV1>,
    ) -> impl Future<
        Output = Result<Option<crate::CellGaussianWorkerFailureReadbackV1>, CellExecutionError>,
    > + Send
    + 'a {
        async { Ok(None) }
    }

    /// Called only with this journal's durable failed-computation receipt.
    fn release_failure_receipt<'a>(
        &'a mut self,
        _receipt: &'a crate::CellGaussianFailureReceiptV1,
    ) -> impl Future<Output = Result<(), CellExecutionError>> + Send + 'a {
        async { Err(CellExecutionError::OwnerUnavailable) }
    }

    fn release_receipt<'a>(
        &'a mut self,
        receipt: &'a CellGaussianReceiptV1,
    ) -> impl Future<Output = Result<(), CellExecutionError>> + Send + 'a;
}

/// A committed original receipt is reported even when local worker release
/// fails. That failure does not undo the journal, or authorize another call.
#[derive(Debug)]
pub struct CellGaussianSettlementV1 {
    pub receipt: CellGaussianReceiptV1,
    pub worker_release_error: Option<CellExecutionError>,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Admit before native contact, then use only the original retained result.
    /// Dropping this future never creates a replacement dispatch handle.
    /// The port is a trusted host boundary, like the existing inference port;
    /// supplying an arbitrary implementation is not an execution attestation.
    pub async fn execute_gaussian_with_worker(
        &mut self,
        input: CellGaussianInputV1,
        port: &mut impl CellGaussianWorkerPortV1,
    ) -> Result<CellGaussianSettlementV1, CellExecutionError> {
        self.check_gaussian_port(&input.scope, port)?;
        if port.cancelled() {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let dispatch = self.admit_gaussian_checked(input, || port.now_micros())?;
        let admission = dispatch.admission().clone();
        port.dispatch(dispatch).await?;
        self.reconcile_gaussian_with_worker(
            &admission.input().scope,
            &admission.input().operation_id,
            admission.semantic_digest(),
            port,
        )
        .await
    }

    /// Read the original invocation, never dispatch it. An unavailable host,
    /// missing normal return or unknown child leaves the original intent pending.
    /// A late/cancelled complete return is retained without advancing checkpoint.
    pub async fn reconcile_gaussian_with_worker(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        port: &mut impl CellGaussianWorkerPortV1,
    ) -> Result<CellGaussianSettlementV1, CellExecutionError> {
        self.check_gaussian_port(scope, port)?;
        if let Some(receipt) = self.gaussian_receipt(scope, operation, semantic)? {
            let worker_release_error = port.release_receipt(&receipt).await.err();
            return Ok(CellGaussianSettlementV1 {
                receipt,
                worker_release_error,
            });
        }
        let admission = self
            .pending_gaussian(scope)?
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if &admission.input().operation_id != operation || admission.semantic_digest() != semantic {
            return Err(CellExecutionError::OperationConflict);
        }
        let observed = port
            .read_normal_return(&admission)
            .await?
            .ok_or(CellExecutionError::InferencePending)?;
        if observed.output.len() != crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let returned = ReturnedGaussianWorkerV1 {
            invocation_digest: observed.invocation_digest,
            request_digest: observed.request_digest,
            worker_digest: observed.worker_digest,
            archive_digest: observed.archive_digest,
            completed_at_micros: observed.completed_at_micros,
            cost: observed.cost,
            output: observed.output,
        };
        // This is the same pre-append settlement boundary as the original
        // journal. Final use must still recheck the live owner/deadline.
        let now = port.now_micros()?;
        let cancelled = observed.cancellation_observed || port.cancelled();
        let receipt = self.record_gaussian_return_with_cancellation(
            scope, operation, semantic, returned, now, cancelled,
        )?;
        let worker_release_error = port.release_receipt(&receipt).await.err();
        Ok(CellGaussianSettlementV1 {
            receipt,
            worker_release_error,
        })
    }

    fn check_gaussian_port(
        &self,
        scope: &CellScopeV1,
        port: &impl CellGaussianWorkerPortV1,
    ) -> Result<(), CellExecutionError> {
        self.require_gaussian_current()?;
        let index = self.partition_index(scope)?;
        if self.specs[index]
            .definition
            .native
            .gaussian_worker_binding()
            != Some(port.binding())
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(())
    }
}

#[derive(Debug)]
pub struct CellGaussianFailureSettlementV1 {
    pub receipt: crate::CellGaussianFailureReceiptV1,
    pub worker_release_error: Option<CellExecutionError>,
}

/// Either kind is a computation fact with DENY_ALL, never a business ACK.
#[derive(Debug)]
pub enum CellGaussianTerminalSettlementV1 {
    Normal(CellGaussianSettlementV1),
    Failed(CellGaussianFailureSettlementV1),
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Same original admission and one dispatch, now able to settle a proven
    /// failed Child. An unknown/missing terminal still leaves pending intact.
    pub async fn execute_gaussian_terminal_with_worker(
        &mut self,
        input: CellGaussianInputV1,
        port: &mut impl CellGaussianWorkerPortV1,
    ) -> Result<CellGaussianTerminalSettlementV1, CellExecutionError> {
        self.check_gaussian_port(&input.scope, port)?;
        if port.cancelled() {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let dispatch = self.admit_gaussian_checked(input, || port.now_micros())?;
        let admission = dispatch.admission().clone();
        port.dispatch(dispatch).await?;
        self.reconcile_gaussian_terminal_with_worker(
            &admission.input().scope,
            &admission.input().operation_id,
            admission.semantic_digest(),
            port,
        )
        .await
    }

    /// Inspect the original completion only. This method contains no dispatch,
    /// inference or retry. A normal frame always keeps its original route.
    pub async fn reconcile_gaussian_terminal_with_worker(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        port: &mut impl CellGaussianWorkerPortV1,
    ) -> Result<CellGaussianTerminalSettlementV1, CellExecutionError> {
        self.check_gaussian_port(scope, port)?;
        if let Some(receipt) = self.gaussian_failure_receipt(scope, operation, semantic)? {
            let worker_release_error = port.release_failure_receipt(&receipt).await.err();
            return Ok(CellGaussianTerminalSettlementV1::Failed(
                CellGaussianFailureSettlementV1 {
                    receipt,
                    worker_release_error,
                },
            ));
        }
        match self
            .reconcile_gaussian_with_worker(scope, operation, semantic, port)
            .await
        {
            Ok(normal) => return Ok(CellGaussianTerminalSettlementV1::Normal(normal)),
            Err(CellExecutionError::InferencePending) => {}
            Err(error) => return Err(error),
        }
        let admission = self
            .pending_gaussian(scope)?
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if &admission.input().operation_id != operation || admission.semantic_digest() != semantic {
            return Err(CellExecutionError::OperationConflict);
        }
        let observation = port
            .read_terminal_failure(&admission)
            .await?
            .ok_or(CellExecutionError::InferencePending)?;
        let now = port.now_micros()?;
        let receipt = self.record_gaussian_failure(
            scope,
            operation,
            semantic,
            crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1 { observation },
            now,
        )?;
        // Durable acknowledgement precedes release; a release error does not
        // discard the receipt or authorize another invocation.
        let worker_release_error = port.release_failure_receipt(&receipt).await.err();
        Ok(CellGaussianTerminalSettlementV1::Failed(
            CellGaussianFailureSettlementV1 {
                receipt,
                worker_release_error,
            },
        ))
    }
}
