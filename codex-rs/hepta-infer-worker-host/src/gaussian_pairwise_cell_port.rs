//! Trusted host adapter for the original Cell journal's single-use dispatch.
//! It reuses the pinned worker, serial permit and original Completion. It keeps
//! no checkpoint map. Host loss leaves the durable journal intent unresolved.

use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellGaussianAdmissionV1;
use codex_hepta_neuron::CellGaussianDispatchV1;
use codex_hepta_neuron::CellGaussianHostClockV1;
use codex_hepta_neuron::CellGaussianKernelV1;
use codex_hepta_neuron::CellGaussianReceiptV1;
use codex_hepta_neuron::CellGaussianWorkerBindingV1;
use codex_hepta_neuron::CellGaussianWorkerCostV1;
use codex_hepta_neuron::CellGaussianWorkerPortV1;
use codex_hepta_neuron::CellGaussianWorkerReadbackV1;

use super::*;

pub(super) struct CellInvocationContext {
    pub invocation_digest: Digest32,
    pub archive_digest: Digest32,
    pub clock: Arc<dyn CellGaussianHostClockV1>,
    pub cancellation: CancellationToken,
}

#[derive(Debug)]
pub(super) struct CellCompletedBinding {
    pub invocation_digest: Digest32,
    pub archive_digest: Digest32,
    // Original host sample after local execution/custody wall cost is finalized.
    // The normal return separately preserves its earlier complete-IO Instant.
    // Neither observation claims to be the child's exit timestamp.
    pub completed_at_micros: Result<u64, CellExecutionError>,
    pub cancellation: CancellationToken,
}

/// The original artifact owner must authenticate the supplied static archive
/// identity against the explicitly pinned worker before constructing this port.
/// Nonzero digests encode that selection; this constructor does not authorize it.
pub struct GaussianPairwiseCellPortV1 {
    worker: GaussianPairwiseWorkerV1,
    archive_digest: Digest32,
    clock: Arc<dyn CellGaussianHostClockV1>,
    cancellation: CancellationToken,
}

/// Original process facts for diagnosis/cost custody. This readback does not
/// clear Completion, resolve journal pending, or authorize an execution.
#[derive(Debug)]
pub struct GaussianPairwiseCellProcessReadbackV1 {
    pub invocation_digest: Digest32,
    pub archive_digest: Digest32,
    pub completed_at_micros: Result<u64, CellExecutionError>,
    pub observation: GaussianPairwiseWorkerObservationV1,
    pub normal_frame_retained: bool,
    pub delivery_error: Option<GaussianPairwiseWorkerErrorV1>,
}

impl GaussianPairwiseCellPortV1 {
    pub fn new(
        worker: GaussianPairwiseWorkerV1,
        archive_digest: Digest32,
        clock: Arc<dyn CellGaussianHostClockV1>,
        cancellation: CancellationToken,
    ) -> Result<Self, CellExecutionError> {
        if archive_digest.is_zero() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(Self {
            worker,
            archive_digest,
            clock,
            cancellation,
        })
    }

    pub async fn read_original_process(
        &self,
        invocation_digest: Digest32,
    ) -> Result<Option<GaussianPairwiseCellProcessReadbackV1>, CellExecutionError> {
        let state = self.worker.prepared.completion.lock().await;
        let Completion::Complete(attempt) = &*state else {
            return Ok(None);
        };
        let binding = attempt
            .cell_binding
            .as_ref()
            .ok_or(CellExecutionError::ModelBindingMismatch)?;
        if binding.invocation_digest != invocation_digest
            || binding.archive_digest != self.archive_digest
        {
            return Err(CellExecutionError::OperationConflict);
        }
        Ok(Some(GaussianPairwiseCellProcessReadbackV1 {
            invocation_digest,
            archive_digest: binding.archive_digest,
            completed_at_micros: binding.completed_at_micros.clone(),
            observation: attempt.observation.clone(),
            normal_frame_retained: attempt.normal_return().is_some(),
            delivery_error: attempt.result.as_ref().err().cloned(),
        }))
    }
}

impl CellGaussianWorkerPortV1 for GaussianPairwiseCellPortV1 {
    fn binding(&self) -> CellGaussianWorkerBindingV1 {
        CellGaussianWorkerBindingV1 {
            worker_digest: self.worker.prepared.digest,
            archive_digest: self.archive_digest,
        }
    }

    fn now_micros(&self) -> Result<u64, CellExecutionError> {
        self.clock.now_micros()
    }

    fn cancelled(&self) -> bool {
        self.cancellation.is_cancelled()
    }

    async fn dispatch(
        &mut self,
        dispatch: CellGaussianDispatchV1<CellGaussianKernelV1>,
    ) -> Result<(), CellExecutionError> {
        if dispatch.worker_binding() != self.binding() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let admission = dispatch.admission();
        let now = self.clock.now_micros()?;
        if now < admission.admitted_at_micros() || now >= admission.input().deadline_micros {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let remaining = Duration::from_micros(admission.input().deadline_micros - now);
        let started = Instant::now();
        let deadline = started + remaining.min(MAX_WALL);
        let cancellation = self.cancellation.child_token();
        let cancel_on_drop = cancellation.clone().drop_guard();
        let context = CellInvocationContext {
            invocation_digest: admission.invocation_digest(),
            archive_digest: self.archive_digest,
            clock: Arc::clone(&self.clock),
            cancellation: cancellation.clone(),
        };
        let prepared = Arc::clone(&self.worker.prepared);
        let purpose = GaussianPairwiseLocalPurposeV1::FreshTransition;
        let command = command(&prepared, purpose);
        let owned = OwnedWork {
            prepared,
            request: admission.request().clone(),
            purpose,
            started,
            deadline,
            cancellation,
            command,
            cell: Some(context),
        };
        // The witnessed handle is consumed by this call. There is no constructor
        // from a cloned retained admission and no recovery dispatch route.
        drop(dispatch);
        let runtime = tokio::runtime::Handle::try_current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let result = runtime.spawn(perform_owned(owned)).await;
        match result {
            Ok(Delivery::Stored) => {
                // A normal return from this dispatch future is not cancellation.
                // Dropping it while awaiting keeps the guard armed and the
                // owned task still publishes its original completion.
                let _ = cancel_on_drop.disarm();
                Ok(())
            }
            Ok(Delivery::Denied(_)) => Err(CellExecutionError::InferencePending),
            Err(_) => {
                *self.worker.prepared.completion.lock().await = Completion::Unresolved;
                Err(CellExecutionError::InferencePending)
            }
        }
    }

    async fn read_normal_return<'a>(
        &'a mut self,
        admission: &'a CellGaussianAdmissionV1<CellGaussianKernelV1>,
    ) -> Result<Option<CellGaussianWorkerReadbackV1>, CellExecutionError> {
        let state = self.worker.prepared.completion.lock().await;
        let Completion::Complete(attempt) = &*state else {
            return Ok(None);
        };
        let binding = attempt
            .cell_binding
            .as_ref()
            .ok_or(CellExecutionError::ModelBindingMismatch)?;
        if binding.invocation_digest != admission.invocation_digest()
            || binding.archive_digest != self.archive_digest
            || attempt.observation.request_digest
                != Digest32::of_bytes(admission.request().as_bytes())
            || attempt.observation.executable_digest != self.worker.prepared.digest
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let Some(normal) = attempt.normal_return() else {
            // A crash, output failure or unreaped child is not a normal return.
            // The existing Completion and all process observations remain held.
            return Ok(None);
        };
        if !attempt.observation.reaped
            || attempt.observation.exit_code != Some(0)
            || attempt.observation.stdout_bytes != normal.frame().as_bytes().len()
            || attempt.observation.stdout_digest != normal.frame().digest()
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(Some(CellGaussianWorkerReadbackV1 {
            invocation_digest: binding.invocation_digest,
            request_digest: attempt.observation.request_digest,
            worker_digest: attempt.observation.executable_digest,
            archive_digest: binding.archive_digest,
            completed_at_micros: binding.completed_at_micros.clone()?,
            cost: CellGaussianWorkerCostV1 {
                elapsed_micros: u64::try_from(attempt.observation.elapsed_nanos / 1000)
                    .map_err(|_| CellExecutionError::CapacityExceeded)?,
                cpu_micros: None,
                peak_resident_bytes: None,
            },
            output: normal.frame().as_bytes().into(),
            cancellation_observed: binding.cancellation.is_cancelled()
                || self.cancellation.is_cancelled(),
        }))
    }

    async fn release_receipt<'a>(
        &'a mut self,
        receipt: &'a CellGaussianReceiptV1,
    ) -> Result<(), CellExecutionError> {
        if receipt.worker_binding() != self.binding() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let mut state = self.worker.prepared.completion.lock().await;
        match &*state {
            Completion::Ready => return Ok(()),
            Completion::Complete(attempt) => {
                let binding = attempt
                    .cell_binding
                    .as_ref()
                    .ok_or(CellExecutionError::ModelBindingMismatch)?;
                let normal = attempt
                    .normal_return()
                    .ok_or(CellExecutionError::InferencePending)?;
                let original_cost = CellGaussianWorkerCostV1 {
                    elapsed_micros: u64::try_from(attempt.observation.elapsed_nanos / 1000)
                        .map_err(|_| CellExecutionError::CapacityExceeded)?,
                    cpu_micros: None,
                    peak_resident_bytes: None,
                };
                if binding.invocation_digest != receipt.invocation_digest()
                    || binding.archive_digest != receipt.worker_binding().archive_digest
                    || attempt.observation.request_digest != receipt.request_digest()
                    || normal.frame().as_bytes() != receipt.returned_frame()
                    || receipt.worker_completed_at_micros()
                        != binding.completed_at_micros.clone()?
                    || receipt.cost() != &original_cost
                    || !attempt.observation.reaped
                {
                    return Err(CellExecutionError::OperationConflict);
                }
            }
            Completion::Running | Completion::Unresolved => {
                return Err(CellExecutionError::InferencePending);
            }
        }
        *state = Completion::Ready;
        Ok(())
    }
}

#[cfg(test)]
#[path = "gaussian_pairwise_cell_port_tests.rs"]
mod tests;
