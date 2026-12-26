//! Authenticated bounded worker-side inference microbatch execution.
//!
//! The planner is not an effect owner. Each dequeued item is independently
//! checked against the loaded model and a fresh kernel-authority signed,
//! one-shot final-use grant. The existing real model driver runs each item.
//! This batches admission and shared storage, not GPU execution kernels.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::claim_final_use;
use codex_hepta_infer_core::SharedFeatureBufferV1;
use codex_hepta_infer_core::microbatch::BoundedMicrobatchSchedulerV1;
use codex_hepta_infer_core::microbatch::InferenceIntentV1;
use codex_hepta_infer_core::microbatch::MicrobatchKeyV1;
use codex_hepta_infer_core::microbatch::MicrobatchLimitsV1;
use codex_hepta_infer_core::microbatch::SchedulerErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use codex_hepta_types::StableId;

use crate::model_worker::InferenceWorker;
use crate::model_worker::ModelDriver;
use crate::model_worker::NeuronFeatureDriver;
use crate::model_worker::NeuronFeatureRequest;
#[cfg(test)]
use crate::model_worker::canonical_neuron_feature_payload_digest;
use crate::model_worker::canonical_neuron_feature_payload_digest_with_slice;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;

const MAX_TERMINAL_REQUEST_IDS: usize = 1_048_576;
const MAX_BOUND_SCOPES: usize = 16_384;

/// Fixed-size local replay fingerprint: never evict IDs while an owner lives.
/// A new owner generation must reconcile durable control state before serving;
/// the independent Final-use nonce ledger remains the cross-restart fence.
fn terminal_request_fingerprint(id: &StableId) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.infer-worker.terminal-request-id.v1\0",
        id.as_str().as_bytes(),
    ])
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BatchWorkerErrorV1 {
    InvalidRequest,
    DeadlineExpired,
    MetricsUnavailable,
    /// The queue accepted this identity but its original Admission record failed.
    AdmissionTelemetryIndeterminate,
    /// An entered physical effect lacks durable terminal Evidence. Reconcile
    /// the consumed identity; this error never authorizes a replay.
    TerminalTelemetryIndeterminate,
    /// A live route or deadline changed after the native effect was entered.
    StaleAfterEffect,
    ScopeFenced,
    InvalidBinding,
    Duplicate,
    NoAdmission,
    Scheduler(SchedulerErrorV1),
    Authority,
    Worker,
    Capacity,
}

#[derive(Debug)]
pub struct BatchWorkerItemOutcomeV1 {
    pub request_id: StableId,
    pub result: Result<NeuronFeatureReceiptV1, BatchWorkerErrorV1>,
}

#[derive(Debug)]
pub struct BatchWorkerPollV1 {
    pub expired: Vec<StableId>,
    pub outcomes: Vec<BatchWorkerItemOutcomeV1>,
    pub scanned_lanes: usize,
    pub pending: usize,
}

struct PendingV1 {
    model_id: String,
    request: NeuronFeatureRequest,
    feature: SharedFeatureBufferV1,
    signed: SignedFinalUseGrant,
    binding: FinalUseBinding,
}

/// Last independently authenticated CNS route binding supplied by the
/// operator. This is a bounded in-memory fence, not a durable authority.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ScopeFenceV1 {
    generation: codex_hepta_types::Generation,
    route_fence: u64,
    authority_epoch: u64,
}

/// One exclusive batch owner; no API exposes its underlying worker mutably.
/// Recovered durable control state must independently resolve all orphaned
/// requests before constructing this in-memory queue again.
pub struct AuthenticatedNeuronMicrobatchWorkerV1<D: ModelDriver + NeuronFeatureDriver> {
    scheduler: BoundedMicrobatchSchedulerV1,
    worker: InferenceWorker<D>,
    authority: FinalUseAuthority,
    pending: BTreeMap<StableId, PendingV1>,
    scope_frontiers: BTreeMap<StableId, ScopeFenceV1>,
    retired: BTreeSet<Digest32>,
    metric_sink: Option<Arc<dyn PhaseMetricSinkV1>>,
    failed_metrics: AtomicU64,
    maximum_pending: usize,
}

pub fn neuron_batch_final_use_binding_v1(
    worker_id: &str,
    key: &MicrobatchKeyV1,
    request: &NeuronFeatureRequest,
) -> Result<FinalUseBinding, BatchWorkerErrorV1> {
    neuron_batch_final_use_binding_with_slice_v1(
        worker_id,
        key,
        request,
        &request.feature_vector_q24,
    )
}

/// Revalidate the sealed borrowed features without allocating a second Q24 vector.
/// Keep the Current V2 signing domain and both execution ceilings.
fn neuron_batch_final_use_binding_with_slice_v1(
    worker_id: &str,
    key: &MicrobatchKeyV1,
    request: &NeuronFeatureRequest,
    features: &[i64],
) -> Result<FinalUseBinding, BatchWorkerErrorV1> {
    let payload_hex = canonical_neuron_feature_payload_digest_with_slice(request, features);
    if request.authorization.payload_digest != payload_hex
        || request.authorization.lease_payload_digest != payload_hex
        || request.authorization.reservation_model_digest != request.authorization.model_digest
        || Digest32::from_str(&request.authorization.model_digest).ok() != Some(key.model_digest)
    {
        return Err(BatchWorkerErrorV1::InvalidBinding);
    }
    let payload_digest =
        Digest32::from_str(&payload_hex).map_err(|_| BatchWorkerErrorV1::InvalidBinding)?;
    let request_id = request.authorization.request_id.as_bytes();
    let reservation_id = request.authorization.reservation_id.as_bytes();
    let model_id = request.authorization.model_digest.as_bytes();
    // This restored owner has no current V1 issuer. The versioned signing
    // domain also binds both execution ceilings; an earlier V1 signature
    // cannot authorize changed limits from a caller-owned request.
    let mut request_bytes = b"hepta.worker.batch-request.v2".to_vec();
    for field in [request_id, reservation_id, model_id] {
        request_bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
        request_bytes.extend_from_slice(field);
    }
    request_bytes.extend_from_slice(&request.authorization.deadline_ms.to_be_bytes());
    request_bytes.extend_from_slice(&request.authorization.maximum_tokens.to_be_bytes());
    request_bytes.extend_from_slice(
        &request
            .authorization
            .reservation_maximum_tokens
            .to_be_bytes(),
    );
    request_bytes.extend_from_slice(payload_digest.as_array());

    let mut scope_bytes = b"hepta.worker.batch-scope.v1".to_vec();
    for field in [key.scope_id.as_str().as_bytes(), worker_id.as_bytes()] {
        scope_bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
        scope_bytes.extend_from_slice(field);
    }
    scope_bytes.extend_from_slice(key.model_digest.as_array());
    scope_bytes.extend_from_slice(&key.generation.get().to_be_bytes());
    scope_bytes.extend_from_slice(&key.route_fence.to_be_bytes());
    scope_bytes.extend_from_slice(&key.authority_epoch.to_be_bytes());
    Ok(FinalUseBinding {
        subject_id: key.scope_id.to_string(),
        destination_id: worker_id.to_string(),
        request_sha256: *Digest32::of_bytes(&request_bytes).as_array(),
        scope_sha256: *Digest32::of_bytes(&scope_bytes).as_array(),
        payload_sha256: *payload_digest.as_array(),
    })
}

impl<D: ModelDriver + NeuronFeatureDriver> AuthenticatedNeuronMicrobatchWorkerV1<D> {
    pub fn new(
        worker: InferenceWorker<D>,
        authority: FinalUseAuthority,
        limits: MicrobatchLimitsV1,
    ) -> Result<Self, BatchWorkerErrorV1> {
        let scheduler =
            BoundedMicrobatchSchedulerV1::new(limits).map_err(BatchWorkerErrorV1::Scheduler)?;
        Ok(Self {
            scheduler,
            worker,
            authority,
            pending: BTreeMap::new(),
            scope_frontiers: BTreeMap::new(),
            retired: BTreeSet::new(),
            metric_sink: None,
            failed_metrics: AtomicU64::new(/*v*/ 0),
            maximum_pending: limits.max_pending,
        })
    }

    pub fn with_metric_sink(mut self, sink: Arc<dyn PhaseMetricSinkV1>) -> Self {
        self.metric_sink = Some(sink);
        self
    }

    /// Source-side telemetry readiness is a separate acceptance barrier.
    /// An absent, failed, or unflushed Evidence sink never makes this owner ready.
    /// Telemetry failure does not retroactively undo or retry an external effect.
    pub fn production_metrics_ready(&self) -> bool {
        self.metric_sink.as_ref().is_some_and(|sink| sink.healthy())
            && self.failed_metrics.load(Ordering::Acquire) == 0
    }

    /// Call outside a model effect boundary, after all admitted work settles.
    pub fn flush_production_metrics(&self) -> bool {
        let Some(sink) = &self.metric_sink else {
            return false;
        };
        if sink.flush().is_err() {
            self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
            return false;
        }
        self.production_metrics_ready()
    }

    pub fn pending(&self) -> usize {
        self.pending.len()
    }

    fn binding_current(&self, key: &MicrobatchKeyV1) -> bool {
        self.scope_frontiers
            .get(&key.scope_id)
            .is_some_and(|current| {
                current.generation == key.generation
                    && current.route_fence == key.route_fence
                    && current.authority_epoch == key.authority_epoch
            })
    }

    /// Telemetry is non-authorizing. Its sink exposes a separate health and
    /// durable flush barrier to the production acceptance owner.
    fn emit_metric(
        &self,
        scope: &StableId,
        request_id: &StableId,
        phase: PhaseMetricKindV1,
        elapsed: Duration,
        succeeded: bool,
    ) {
        if let Some(sink) = &self.metric_sink
            && sink
                .record(PhaseMetricEventV1 {
                    scope_digest: Digest32::of_bytes(scope.as_str().as_bytes()),
                    operation_digest: Digest32::of_bytes(request_id.as_str().as_bytes()),
                    phase,
                    latency_micros: u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX),
                    succeeded,
                })
                .is_err()
        {
            self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
        }
    }

    /// Admission copies no feature vector; queued payloads share Arc<[i64]>.
    /// Final-use signature verification and durable nonce claim occur only at
    /// actual worker execution, immediately before the model driver is called.
    pub fn enqueue(
        &mut self,
        now_ms: u64,
        model_id: String,
        request: NeuronFeatureRequest,
        key: MicrobatchKeyV1,
        signed: SignedFinalUseGrant,
    ) -> Result<(), BatchWorkerErrorV1> {
        let id = StableId::new(request.authorization.request_id.clone())
            .map_err(|_| BatchWorkerErrorV1::InvalidRequest)?;
        let scope = key.scope_id.clone();
        let started = Instant::now();
        let result = self.enqueue_inner(now_ms, model_id, request, key, signed, id.clone());
        self.emit_metric(
            &scope,
            &id,
            PhaseMetricKindV1::Admission,
            started.elapsed(),
            result.is_ok(),
        );
        result
    }

    fn enqueue_inner(
        &mut self,
        now_ms: u64,
        model_id: String,
        mut request: NeuronFeatureRequest,
        key: MicrobatchKeyV1,
        signed: SignedFinalUseGrant,
        id: StableId,
    ) -> Result<(), BatchWorkerErrorV1> {
        if self.retired.contains(&terminal_request_fingerprint(&id))
            || self.pending.contains_key(&id)
        {
            return Err(BatchWorkerErrorV1::Duplicate);
        }
        if self.pending.len() >= self.maximum_pending
            || self.retired.len() + self.pending.len() >= MAX_TERMINAL_REQUEST_IDS
        {
            return Err(BatchWorkerErrorV1::Capacity);
        }
        if key.generation.get() != self.worker.worker_generation()
            || key.authority_epoch != self.worker.authority_epoch()
            || signed.grant.authority_epoch != key.authority_epoch
            || request.authorization.cancelled
            || !self.binding_current(&key)
            || !self.worker.model_matches_digest(&model_id, key.model_digest)
        {
            return Err(BatchWorkerErrorV1::InvalidBinding);
        }
        let binding = neuron_batch_final_use_binding_v1(self.worker.worker_id(), &key, &request)?;
        if signed.grant.binding != binding {
            return Err(BatchWorkerErrorV1::InvalidBinding);
        }
        let feature =
            SharedFeatureBufferV1::from_vec(std::mem::take(&mut request.feature_vector_q24))
                .map_err(|_| BatchWorkerErrorV1::InvalidRequest)?;
        self.scheduler
            .enqueue(
                now_ms,
                InferenceIntentV1 {
                    request_id: id.clone(),
                    key,
                    feature_digest: feature.digest(),
                    shared_features: Some(feature.clone()),
                    deadline_ms: request.authorization.deadline_ms,
                },
            )
            .map_err(BatchWorkerErrorV1::Scheduler)?;
        self.pending.insert(
            id,
            PendingV1 {
                model_id,
                request,
                feature,
                signed,
                binding,
            },
        );
        Ok(())
    }

    /// Never replay an unknown or failed external effect. Every result,
    /// including authority denial, is terminal within this local generation.
    pub fn poll_and_execute(
        &mut self,
        now_ms: u64,
    ) -> Result<BatchWorkerPollV1, BatchWorkerErrorV1> {
        let scheduled_at = Instant::now();
        let poll = self
            .scheduler
            .poll(now_ms)
            .map_err(BatchWorkerErrorV1::Scheduler)?;
        if let Some(batch) = &poll.batch
            && let Some(first) = batch.requests.first()
        {
            // Records planning latency, not physical encoder batch execution.
            self.emit_metric(
                &batch.key.scope_id,
                &first.request_id,
                PhaseMetricKindV1::Microbatch,
                scheduled_at.elapsed(),
                /*succeeded*/ true,
            );
        }
        for id in &poll.expired_request_ids {
            self.pending.remove(id);
            self.retired.insert(terminal_request_fingerprint(id));
        }
        let mut outcomes = Vec::new();
        if let Some(batch) = poll.batch {
            for intent in batch.requests {
                let id = intent.request_id;
                let started = Instant::now();
                self.retired.insert(terminal_request_fingerprint(&id));
                let outcome = match self.pending.remove(&id) {
                    None => Err(BatchWorkerErrorV1::NoAdmission),
                    Some(mut pending) => {
                        if pending.feature.digest() != intent.feature_digest
                            || pending.signed.grant.authority_epoch != batch.key.authority_epoch
                            || !self.binding_current(&batch.key)
                        {
                            Err(BatchWorkerErrorV1::InvalidBinding)
                        } else {
                            pending.request.feature_vector_q24 =
                                pending.feature.as_slice().to_vec();

                            claim_final_use(&self.authority, &pending.signed, &pending.binding)
                                .map_err(|_| BatchWorkerErrorV1::Authority)
                                .and_then(|token| {
                                    self.authority
                                        .with_verified_effect(token, &pending.binding, || {
                                            // Planning telemetry and durable nonce claim can
                                            // wait. Advance the same trusted scheduling clock
                                            // before checking request and resource deadlines.
                                            // This never renews the independently checked grant.
                                            let current_now_ms = Instant::now()
                                                .checked_duration_since(scheduled_at)
                                                .and_then(|elapsed| {
                                                    u64::try_from(elapsed.as_millis()).ok()
                                                })
                                                .and_then(|elapsed_ms| {
                                                    now_ms.checked_add(elapsed_ms)
                                                })
                                                .ok_or(
                                                    crate::model_worker::Error::DeadlineExpired,
                                                )?;
                                            self.worker.run_neuron_features_receipt(
                                                current_now_ms,
                                                &pending.model_id,
                                                pending.request,
                                            )
                                        })
                                        .map_err(|_| BatchWorkerErrorV1::Authority)
                                        .and_then(|inner| {
                                            inner.map_err(|_| BatchWorkerErrorV1::Worker)
                                        })
                                })
                        }
                    }
                };
                let succeeded = matches!(
                    &outcome,
                    Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
                );
                self.emit_metric(
                    &batch.key.scope_id,
                    &id,
                    PhaseMetricKindV1::NeuronFeature,
                    started.elapsed(),
                    succeeded,
                );
                outcomes.push(BatchWorkerItemOutcomeV1 {
                    request_id: id,
                    result: outcome,
                });
            }
        }
        Ok(BatchWorkerPollV1 {
            expired: poll.expired_request_ids,
            outcomes,
            scanned_lanes: poll.scanned_lanes,
            pending: self.pending.len(),
        })
    }

    /// Install the independently authenticated current CNS route cutover.
    /// Only the trusted control owner may supply this binding. Unbound scopes
    /// cannot enqueue any work, even with a correctly signed old Final-use
    /// grant. Rollback is forbidden within a worker lifetime; on restart the
    /// control owner must rehydrate the frontier before admitting requests.
    ///
    /// This local admission fence complements, but never replaces, the durable
    /// signed Final-use nonce ledger and the authoritative CNS owner.
    pub fn fence_scope(
        &mut self,
        scope: &StableId,
        generation: codex_hepta_types::Generation,
        fence: u64,
        authority_epoch: u64,
    ) -> Result<Vec<StableId>, BatchWorkerErrorV1> {
        if fence == 0 || authority_epoch == 0 {
            return Err(BatchWorkerErrorV1::InvalidBinding);
        }
        if let Some(current) = self.scope_frontiers.get(scope) {
            if authority_epoch < current.authority_epoch
                || (authority_epoch == current.authority_epoch
                    && (generation < current.generation
                        || (generation == current.generation && fence < current.route_fence)))
            {
                return Err(BatchWorkerErrorV1::InvalidBinding);
            }
        } else if self.scope_frontiers.len() >= MAX_BOUND_SCOPES {
            return Err(BatchWorkerErrorV1::Capacity);
        }
        self.scope_frontiers.insert(
            scope.clone(),
            ScopeFenceV1 {
                generation,
                route_fence: fence,
                authority_epoch,
            },
        );
        let removed =
            self.scheduler
                .retain_scope_binding(scope, generation, fence, authority_epoch);
        for id in &removed {
            self.pending.remove(id);
            self.retired.insert(terminal_request_fingerprint(id));
        }
        Ok(removed)
    }
}

/// Current live Control/CNS cut for one scope. Never derive this from the
/// signed request or from a performance cache; the cut must be independent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LiveNeuronScopeBindingV1 {
    pub model_digest: Digest32,
    pub generation: Generation,
    pub route_fence: u64,
    pub authority_epoch: u64,
}

impl LiveNeuronScopeBindingV1 {
    pub fn matches(&self, key: &MicrobatchKeyV1) -> bool {
        self.model_digest == key.model_digest
            && self.generation == key.generation
            && self.route_fence == key.route_fence
            && self.authority_epoch == key.authority_epoch
    }
}

/// Product-supplied live Control/CNS frontier. Implementations must fetch an
/// independently protected current cut and fail closed on missing, stale or
/// unavailable state. A cached signed grant cannot stand in for this read.
pub trait LiveNeuronScopeFrontierV1: std::fmt::Debug + Send + Sync {
    fn latest(&self, scope: &StableId) -> Result<LiveNeuronScopeBindingV1, BatchWorkerErrorV1>;
}

fn check_live_scope(
    frontier: &dyn LiveNeuronScopeFrontierV1,
    key: &MicrobatchKeyV1,
) -> Result<(), BatchWorkerErrorV1> {
    let current = frontier
        .latest(&key.scope_id)
        .map_err(|_| BatchWorkerErrorV1::ScopeFenced)?;
    if current.matches(key) {
        Ok(())
    } else {
        Err(BatchWorkerErrorV1::ScopeFenced)
    }
}

fn elapsed_now_ms(initial_ms: u64, started: Instant) -> u64 {
    initial_ms.saturating_add(u64::try_from(started.elapsed().as_millis()).unwrap_or(u64::MAX))
}

/// Production-facing facade. It never exposes the ungated in-memory worker.
/// The host must supply its existing metric sink and live frontier. This
/// facade does not initialize a product host or manufacture a control lease.
/// Scopes also require the Current explicit, monotonic fence_scope binding.
///
/// An admitted effect is never retried merely because telemetry failed after
/// dispatch. Instead the completed outcomes are returned with an explicit
/// sink-flush status, and all subsequent admissions fail closed.
pub struct ProductionNeuronMicrobatchWorkerV1<D: ModelDriver + NeuronFeatureDriver> {
    inner: AuthenticatedNeuronMicrobatchWorkerV1<D>,
    frontier: Arc<dyn LiveNeuronScopeFrontierV1>,
}

#[derive(Debug)]
pub struct ProductionBatchPollV1 {
    pub poll: BatchWorkerPollV1,
    /// True only after the configured sink acknowledged flush. The host must
    /// independently ensure the sink is the durable Evidence implementation.
    pub metrics_flush_acknowledged: bool,
}

impl<D: ModelDriver + NeuronFeatureDriver> ProductionNeuronMicrobatchWorkerV1<D> {
    /// The host must provide its independently initialized durable Evidence
    /// sink. The unconfigured qualification constructor is not exposed here.
    pub fn new(
        worker: InferenceWorker<D>,
        authority: FinalUseAuthority,
        limits: MicrobatchLimitsV1,
        metrics: Arc<dyn PhaseMetricSinkV1>,
        frontier: Arc<dyn LiveNeuronScopeFrontierV1>,
    ) -> Result<Self, BatchWorkerErrorV1> {
        if !metrics.healthy() {
            return Err(BatchWorkerErrorV1::MetricsUnavailable);
        }
        let inner = AuthenticatedNeuronMicrobatchWorkerV1::new(worker, authority, limits)?
            .with_metric_sink(metrics);
        Ok(Self { inner, frontier })
    }

    pub fn pending(&self) -> usize {
        self.inner.pending()
    }

    pub fn production_metrics_ready(&self) -> bool {
        self.inner.production_metrics_ready()
    }

    /// Admission copies no feature vector; queued payloads share Arc<[i64]>.
    /// Final-use signature verification and durable nonce claim occur only at
    /// actual worker execution, immediately before the model driver is called.
    pub fn enqueue(
        &mut self,
        now_ms: u64,
        model_id: String,
        request: NeuronFeatureRequest,
        key: MicrobatchKeyV1,
        signed: SignedFinalUseGrant,
    ) -> Result<(), BatchWorkerErrorV1> {
        if !self.production_metrics_ready() {
            return Err(BatchWorkerErrorV1::MetricsUnavailable);
        }
        let id = StableId::new(request.authorization.request_id.clone())
            .map_err(|_| BatchWorkerErrorV1::InvalidRequest)?;
        let scope = key.scope_id.clone();
        let started = Instant::now();
        let result = self.enqueue_live_inner(now_ms, model_id, request, key, signed, id.clone());
        self.inner.emit_metric(
            &scope,
            &id,
            PhaseMetricKindV1::Admission,
            started.elapsed(),
            result.is_ok(),
        );
        result
    }

    fn enqueue_live_inner(
        &mut self,
        now_ms: u64,
        model_id: String,
        mut request: NeuronFeatureRequest,
        key: MicrobatchKeyV1,
        signed: SignedFinalUseGrant,
        id: StableId,
    ) -> Result<(), BatchWorkerErrorV1> {
        if self
            .inner
            .retired
            .contains(&terminal_request_fingerprint(&id))
            || self.inner.pending.contains_key(&id)
        {
            return Err(BatchWorkerErrorV1::Duplicate);
        }
        if self.inner.pending.len() >= self.inner.maximum_pending
            || self.inner.retired.len() + self.inner.pending.len() >= MAX_TERMINAL_REQUEST_IDS
        {
            return Err(BatchWorkerErrorV1::Capacity);
        }
        if key.generation.get() != self.inner.worker.worker_generation()
            || key.authority_epoch != self.inner.worker.authority_epoch()
            || signed.grant.authority_epoch != key.authority_epoch
            || request.authorization.cancelled
            || !self.inner.binding_current(&key)
            || !self.inner.worker.model_matches_digest(&model_id, key.model_digest)
        {
            return Err(BatchWorkerErrorV1::InvalidBinding);
        }
        check_live_scope(self.frontier.as_ref(), &key)?;
        let binding =
            neuron_batch_final_use_binding_v1(self.inner.worker.worker_id(), &key, &request)?;
        if signed.grant.binding != binding {
            return Err(BatchWorkerErrorV1::InvalidBinding);
        }
        let feature =
            SharedFeatureBufferV1::from_vec(std::mem::take(&mut request.feature_vector_q24))
                .map_err(|_| BatchWorkerErrorV1::InvalidRequest)?;
        self.inner
            .scheduler
            .enqueue(
                now_ms,
                InferenceIntentV1 {
                    request_id: id.clone(),
                    key,
                    feature_digest: feature.digest(),
                    shared_features: Some(feature.clone()),
                    deadline_ms: request.authorization.deadline_ms,
                },
            )
            .map_err(BatchWorkerErrorV1::Scheduler)?;
        self.inner.pending.insert(
            id,
            PendingV1 {
                model_id,
                request,
                feature,
                signed,
                binding,
            },
        );
        Ok(())
    }

    /// The flush happens after obtaining physical driver outcomes. A failed
    /// flush is reported without discarding those outcomes or retrying an
    /// indeterminate external effect.
    pub fn poll_and_execute(
        &mut self,
        now_ms: u64,
    ) -> Result<ProductionBatchPollV1, BatchWorkerErrorV1> {
        if !self.production_metrics_ready() {
            return Err(BatchWorkerErrorV1::MetricsUnavailable);
        }
        let poll = self.poll_live_and_execute(now_ms)?;
        let metrics_flush_acknowledged = self.inner.flush_production_metrics();
        Ok(ProductionBatchPollV1 {
            poll,
            metrics_flush_acknowledged,
        })
    }

    /// Emergency generation cutover remains available when telemetry fails.
    pub fn fence_scope(
        &mut self,
        scope: &StableId,
        generation: codex_hepta_types::Generation,
        fence: u64,
        authority_epoch: u64,
    ) -> Result<Vec<StableId>, BatchWorkerErrorV1> {
        self.inner
            .fence_scope(scope, generation, fence, authority_epoch)
    }

    /// Never replay an unknown or failed external effect. Every result,
    /// including authority denial, is terminal within this local generation.
    fn poll_live_and_execute(
        &mut self,
        now_ms: u64,
    ) -> Result<BatchWorkerPollV1, BatchWorkerErrorV1> {
        let inner = &mut self.inner;
        let frontier = self.frontier.as_ref();
        let scheduled_at = Instant::now();
        let poll = inner
            .scheduler
            .poll(now_ms)
            .map_err(BatchWorkerErrorV1::Scheduler)?;
        if let Some(batch) = &poll.batch
            && let Some(first) = batch.requests.first()
        {
            // Records planning latency, not physical encoder batch execution.
            inner.emit_metric(
                &batch.key.scope_id,
                &first.request_id,
                PhaseMetricKindV1::Microbatch,
                scheduled_at.elapsed(),
                /*succeeded*/ true,
            );
        }
        for id in &poll.expired_request_ids {
            inner.pending.remove(id);
            inner.retired.insert(terminal_request_fingerprint(id));
        }
        let mut outcomes = Vec::new();
        if let Some(batch) = poll.batch {
            for intent in batch.requests {
                let id = intent.request_id;
                let started = Instant::now();
                inner.retired.insert(terminal_request_fingerprint(&id));
                let outcome = match inner.pending.remove(&id) {
                    None => Err(BatchWorkerErrorV1::NoAdmission),
                    Some(mut pending) => {
                        if pending.feature.digest() != intent.feature_digest
                            || pending.signed.grant.authority_epoch != batch.key.authority_epoch
                            || !inner.binding_current(&batch.key)
                        {
                            Err(BatchWorkerErrorV1::InvalidBinding)
                        } else if elapsed_now_ms(now_ms, scheduled_at) >= intent.deadline_ms {
                            Err(BatchWorkerErrorV1::DeadlineExpired)
                        } else if check_live_scope(frontier, &batch.key).is_err() {
                            Err(BatchWorkerErrorV1::ScopeFenced)
                        } else {
                            pending.request.feature_vector_q24 =
                                pending.feature.as_slice().to_vec();

                            claim_final_use(&inner.authority, &pending.signed, &pending.binding)
                                .map_err(|_| BatchWorkerErrorV1::Authority)
                                .and_then(|token| {
                                    inner
                                        .authority
                                        .with_verified_effect(token, &pending.binding, || {
                                            // Read inside the same active-effect guard as the
                                            // original token and the physical worker call.
                                            check_live_scope(frontier, &batch.key)?;
                                            // Planning telemetry and durable nonce claim can
                                            // wait. Advance the same trusted scheduling clock
                                            // before checking request and resource deadlines.
                                            // This never renews the independently checked grant.
                                            let current_now_ms = Instant::now()
                                                .checked_duration_since(scheduled_at)
                                                .and_then(|elapsed| {
                                                    u64::try_from(elapsed.as_millis()).ok()
                                                })
                                                .and_then(|elapsed_ms| {
                                                    now_ms.checked_add(elapsed_ms)
                                                })
                                                .ok_or(BatchWorkerErrorV1::DeadlineExpired)?;
                                            if current_now_ms >= intent.deadline_ms {
                                                return Err(BatchWorkerErrorV1::DeadlineExpired);
                                            }
                                            inner
                                                .worker
                                                .run_neuron_features_receipt(
                                                    current_now_ms,
                                                    &pending.model_id,
                                                    pending.request,
                                                )
                                                .map_err(|_| BatchWorkerErrorV1::Worker)
                                        })
                                        .map_err(|_| BatchWorkerErrorV1::Authority)
                                        .and_then(|inner| inner)
                                })
                        }
                    }
                };
                let succeeded = matches!(
                    &outcome,
                    Ok(receipt) if receipt.status == NeuronFeatureTerminalStatusV1::Succeeded
                );
                inner.emit_metric(
                    &batch.key.scope_id,
                    &id,
                    PhaseMetricKindV1::NeuronFeature,
                    started.elapsed(),
                    succeeded,
                );
                outcomes.push(BatchWorkerItemOutcomeV1 {
                    request_id: id,
                    result: outcome,
                });
            }
        }
        Ok(BatchWorkerPollV1 {
            expired: poll.expired_request_ids,
            outcomes,
            scanned_lanes: poll.scanned_lanes,
            pending: inner.pending.len(),
        })
    }
}

#[path = "native_batched_neuron.rs"]
mod native;
pub use native::NativeProductionNeuronMicrobatchWorkerV1;

#[cfg(test)]
#[path = "batched_neuron_tests.rs"]
mod tests;
