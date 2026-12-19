//! Read-only evidence retained when a returned backend call cannot be acknowledged.
//!
//! This is process-local diagnostic data, not a validated numerical result or
//! a durable cost settlement. The existing metrics intent and replay rules stay
//! authoritative after restart. A backend error proves only that the trait call
//! returned; it does not prove whether a physical device executed.

use super::*;

#[derive(Clone, Debug)]
pub struct NeuronMicrobatchFailureObservationV1 {
    pub(super) plan: NeuronMicrobatchPlanV1,
    pub(super) returned: Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1>,
    pub(super) backend_call_elapsed_micros: Option<u64>,
    pub(super) host_sample: NeuronHostResourceSampleV1,
    pub(super) worker_error: NeuronMicrobatchErrorV1,
    pub(super) proposed_metric: Option<NeuronBatchMetricV1>,
}

impl NeuronMicrobatchFailureObservationV1 {
    /// The original immutable plan; its digest binds the snapshot and all heads.
    pub fn plan(&self) -> &NeuronMicrobatchPlanV1 {
        &self.plan
    }

    /// Unvalidated original return. Even Ok here is not an accepted execution.
    pub fn returned(&self) -> &Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        &self.returned
    }

    /// Local synchronous trait-call duration, excluding later validation and I/O.
    /// None means that the sampled duration could not be represented as u64.
    pub fn backend_call_elapsed_micros(&self) -> Option<u64> {
        self.backend_call_elapsed_micros
    }

    /// The caller's original OS sample, with unavailable fields still None.
    /// This does not authenticate the sample or turn cumulative CPU into a cost.
    pub fn host_sample(&self) -> NeuronHostResourceSampleV1 {
        self.host_sample
    }

    pub fn worker_error(&self) -> NeuronMicrobatchErrorV1 {
        self.worker_error
    }

    /// An attempted completion metric, never evidence that its append committed.
    /// A failed write/sync still requires the original WAL recovery procedure.
    pub fn proposed_metric(&self) -> Option<&NeuronBatchMetricV1> {
        self.proposed_metric.as_ref()
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl NeuronMicrobatchWorkerV1 {
    /// Returns only the most recently retained failed call for this exact plan.
    /// Preflight denials do not erase an earlier observation or fabricate a call.
    /// The Arc can outlive this worker, but reopening a worker does not recover it.
    pub fn failed_backend_observation(
        &self,
        plan_digest: Digest32,
    ) -> Option<Arc<NeuronMicrobatchFailureObservationV1>> {
        self.failed_backend_observation
            .as_ref()
            .filter(|observation| observation.plan.digest() == plan_digest)
            .map(Arc::clone)
    }

    pub(super) fn retain_failed_backend_call(
        &mut self,
        plan: &NeuronMicrobatchPlanV1,
        returned: Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1>,
        backend_call_elapsed_micros: Option<u64>,
        host_sample: NeuronHostResourceSampleV1,
        worker_error: NeuronMicrobatchErrorV1,
        proposed_metric: Option<NeuronBatchMetricV1>,
    ) -> NeuronMicrobatchErrorV1 {
        // Move the original returned buffers, including rejected values. No
        // successful-result copy or additional backend invocation is needed.
        self.failed_backend_observation = Some(Arc::new(
            NeuronMicrobatchFailureObservationV1 {
                plan: plan.clone(),
                returned,
                backend_call_elapsed_micros,
                host_sample,
                worker_error,
                proposed_metric,
            },
        ));
        worker_error
    }
}
