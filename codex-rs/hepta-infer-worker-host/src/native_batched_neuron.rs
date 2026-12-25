//! Signed native microbatch owner over the Current worker and authority.
//!
//! A batch has independently signed members and exactly one backend invocation.
//! The existing scalar facades keep their own physical-outcome/flush contract.
//! This owner publishes successful receipts only after its original Evidence
//! writer confirms the terminal records. It supplies no model, grant or host.

use super::*;
use crate::model_worker::NeuronFeatureBatchDriver;
use std::sync::atomic::AtomicBool;

/// The host supplies the actual driver, authority and live Control reader.
/// A sink must be bound before admission; it cannot be replaced after use.
/// No API exposes the underlying worker for an unauthenticated batch call.
pub struct NativeProductionNeuronMicrobatchWorkerV1<D: NeuronFeatureBatchDriver> {
    inner: AuthenticatedNeuronMicrobatchWorkerV1<D>,
    frontier: Arc<dyn LiveNeuronScopeFrontierV1>,
    activity_started: bool,
    queue_clock_anchor: Option<(u64, Instant)>,
    last_caller_now_ms: Option<u64>,
    metrics_flushed: AtomicBool,
}

fn native_live_current(frontier: &dyn LiveNeuronScopeFrontierV1, key: &MicrobatchKeyV1) -> bool {
    check_live_scope(frontier, key).is_ok()
}

/// Reconstruct only the bounded Current request to revalidate its V2 domain.
/// This does not import the historical V1 signing domain or alter the sealed
/// immutable queue payload; the Current backend separately accounts V1 Vecs.
fn native_binding_with_slice(
    worker_id: &str,
    key: &MicrobatchKeyV1,
    request: &NeuronFeatureRequest,
    features: &[i64],
) -> Result<FinalUseBinding, BatchWorkerErrorV1> {
    let mut restored = request.clone();
    restored.feature_vector_q24 = features.to_vec();
    neuron_batch_final_use_binding_v1(worker_id, key, &restored)
}

impl<D: NeuronFeatureBatchDriver> NativeProductionNeuronMicrobatchWorkerV1<D> {
    pub fn new(
        worker: InferenceWorker<D>,
        authority: FinalUseAuthority,
        limits: MicrobatchLimitsV1,
        frontier: Arc<dyn LiveNeuronScopeFrontierV1>,
    ) -> Result<Self, BatchWorkerErrorV1> {
        // The existing Current native backend admits at most 32 rows.
        if limits.max_batch_size > 32 {
            return Err(BatchWorkerErrorV1::Scheduler(
                SchedulerErrorV1::InvalidLimits,
            ));
        }
        Ok(Self {
            inner: AuthenticatedNeuronMicrobatchWorkerV1::new(worker, authority, limits)?,
            frontier,
            activity_started: false,
            queue_clock_anchor: None,
            last_caller_now_ms: None,
            metrics_flushed: AtomicBool::new(false),
        })
    }

    pub fn with_metric_sink(mut self, sink: Arc<dyn PhaseMetricSinkV1>) -> Self {
        let _ = self.bind_metric_sink(sink);
        self
    }

    /// Retain the original Evidence owner even when a replacement is rejected.
    /// Poisoned telemetry cannot turn an already-entered effect into a retry.
    pub fn bind_metric_sink(
        &mut self,
        sink: Arc<dyn PhaseMetricSinkV1>,
    ) -> Result<(), BatchWorkerErrorV1> {
        if self.inner.metric_sink.is_some()
            || self.activity_started
            || self.inner.failed_metrics.load(Ordering::Acquire) != 0
        {
            self.inner.failed_metrics.fetch_add(1, Ordering::Release);
            return Err(BatchWorkerErrorV1::MetricsUnavailable);
        }
        self.inner.metric_sink = Some(sink);
        self.metrics_flushed.store(false, Ordering::Release);
        Ok(())
    }

    fn metrics_available_for_effect(&self) -> bool {
        self.inner.production_metrics_ready()
    }

    pub fn production_metrics_ready(&self) -> bool {
        self.metrics_flushed.load(Ordering::Acquire) && self.metrics_available_for_effect()
    }

    pub fn flush_production_metrics(&self) -> bool {
        if !self.inner.flush_production_metrics() {
            self.metrics_flushed.store(false, Ordering::Release);
            return false;
        }
        self.metrics_flushed.store(true, Ordering::Release);
        self.production_metrics_ready()
    }

    pub fn pending(&self) -> usize {
        self.inner.pending()
    }

    /// Keep the Current explicit monotonic local fence in addition to the
    /// independently supplied live reader. Missing scopes never default open.
    pub fn fence_scope(
        &mut self,
        scope: &StableId,
        generation: Generation,
        fence: u64,
        authority_epoch: u64,
    ) -> Result<Vec<StableId>, BatchWorkerErrorV1> {
        self.inner
            .fence_scope(scope, generation, fence, authority_epoch)
    }

    fn binding_current(&self, key: &MicrobatchKeyV1) -> bool {
        self.inner.binding_current(key) && native_live_current(self.frontier.as_ref(), key)
    }

    fn validate_caller_now_ms(&self, observed_ms: u64) -> Result<(), BatchWorkerErrorV1> {
        if self
            .last_caller_now_ms
            .is_some_and(|last| observed_ms < last)
        {
            return Err(BatchWorkerErrorV1::Scheduler(
                SchedulerErrorV1::ClockRegressed,
            ));
        }
        Ok(())
    }

    fn queue_effective_now_ms(&self, observed_ms: u64) -> u64 {
        let Some((anchored_ms, anchored_at)) = self.queue_clock_anchor else {
            return observed_ms;
        };
        observed_ms.max(elapsed_now_ms(anchored_ms, anchored_at))
    }

    pub fn enqueue(
        &mut self,
        now_ms: u64,
        model_id: String,
        request: NeuronFeatureRequest,
        key: MicrobatchKeyV1,
        signed: SignedFinalUseGrant,
    ) -> Result<(), BatchWorkerErrorV1> {
        self.activity_started = true;
        let started = Instant::now();
        let caller_now_ms = now_ms;
        let now_ms = self.queue_effective_now_ms(now_ms);
        let scope_digest = Digest32::of_bytes(key.scope_id.as_str().as_bytes());
        let operation_digest = Digest32::of_bytes(request.authorization.request_id.as_bytes());
        let result = (|| {
            self.validate_caller_now_ms(caller_now_ms)?;
            if !self.metrics_available_for_effect() {
                return Err(BatchWorkerErrorV1::MetricsUnavailable);
            }
            if !self
                .inner
                .worker
                .model_matches_digest(&model_id, key.model_digest)
            {
                return Err(BatchWorkerErrorV1::InvalidBinding);
            }
            check_live_scope(self.frontier.as_ref(), &key)?;
            let id = StableId::new(request.authorization.request_id.clone())
                .map_err(|_| BatchWorkerErrorV1::InvalidRequest)?;
            // Reuse all Current generation, epoch, cancellation, local fence,
            // request-ceiling, exact V2 binding and bounded queue checks.
            self.inner
                .enqueue_inner(now_ms, model_id, request, key, signed, id)
        })();
        let queued = result.is_ok();
        if queued {
            self.last_caller_now_ms = Some(caller_now_ms);
            if self.queue_clock_anchor.is_none() {
                self.queue_clock_anchor = Some((now_ms, started));
            }
        }
        if let Some(sink) = &self.inner.metric_sink {
            self.metrics_flushed.store(false, Ordering::Release);
            if sink
                .record(PhaseMetricEventV1 {
                    scope_digest,
                    operation_digest,
                    phase: PhaseMetricKindV1::Admission,
                    latency_micros: u64::try_from(started.elapsed().as_micros())
                        .unwrap_or(u64::MAX),
                    succeeded: queued,
                })
                .is_err()
            {
                self.inner.failed_metrics.fetch_add(1, Ordering::Release);
                if queued {
                    return Err(BatchWorkerErrorV1::AdmissionTelemetryIndeterminate);
                }
            }
        }
        result
    }

    pub fn poll_and_execute(
        &mut self,
        now_ms: u64,
    ) -> Result<BatchWorkerPollV1, BatchWorkerErrorV1> {
        self.activity_started = true;
        // Fail before dequeue if Admission telemetry poisoned this owner.
        // Keep admitted queue identities available in this original owner;
        // this local scheduler is not a durable intent or replay ledger.
        // Never invoke or retry a backend after telemetry becomes unavailable.
        if !self.metrics_available_for_effect() {
            return Err(BatchWorkerErrorV1::MetricsUnavailable);
        }
        // A fresh poll-local Instant alone cannot account for time spent in
        // the queue if a caller resubmits a stale but nonregressing clock.
        // Reject raw regressions *before* the anchored max() can hide them.
        self.validate_caller_now_ms(now_ms)?;
        let caller_now_ms = now_ms;
        let now_ms = self.queue_effective_now_ms(now_ms);
        let started = Instant::now();
        let poll = self
            .inner
            .scheduler
            .poll_physically_compatible(now_ms)
            .map_err(BatchWorkerErrorV1::Scheduler)?;
        self.last_caller_now_ms = Some(caller_now_ms);
        // Carry only small immutable request identity/fence metadata across
        // execution. No Q24 feature vector or model payload is copied.
        // Final receipt publication rechecks every original member AFTER
        // the Evidence writer has confirmed the durable flush.
        let publication_checks: BTreeMap<StableId, (MicrobatchKeyV1, u64)> = poll
            .batch
            .as_ref()
            .map(|batch| {
                batch
                    .requests
                    .iter()
                    .map(|intent| {
                        (
                            intent.request_id.clone(),
                            (intent.key.clone(), intent.deadline_ms),
                        )
                    })
                    .collect()
            })
            .unwrap_or_default();
        if let (Some(sink), Some(batch)) = (&self.inner.metric_sink, &poll.batch) {
            self.metrics_flushed.store(false, Ordering::Release);
            // One phase sample per admitted request, not just the first
            // member of a batch (which would silently undercount throughput).
            for intent in &batch.requests {
                let metric_result = sink.record(PhaseMetricEventV1 {
                    scope_digest: Digest32::of_bytes(intent.key.scope_id.as_str().as_bytes()),
                    operation_digest: Digest32::of_bytes(intent.request_id.as_str().as_bytes()),
                    phase: PhaseMetricKindV1::Microbatch,
                    latency_micros: u64::try_from(started.elapsed().as_micros())
                        .unwrap_or(u64::MAX),
                    succeeded: true,
                });
                if metric_result.is_err() {
                    self.inner.failed_metrics.fetch_add(1, Ordering::Release);
                }
            }
        }
        for id in &poll.expired_request_ids {
            self.inner.pending.remove(id);
            self.inner.retired.insert(terminal_request_fingerprint(id));
        }
        let mut outcomes = Vec::new();
        if let Some(batch) = poll.batch {
            if !self.metrics_available_for_effect() {
                // An Evidence record failed *after* dequeue but before any
                // Final-use claim. Deny all members explicitly and retire
                // their queue identities without entering the driver.
                for intent in batch.requests {
                    let id = intent.request_id;
                    self.inner.pending.remove(&id);
                    self.inner.retired.insert(terminal_request_fingerprint(&id));
                    outcomes.push(BatchWorkerItemOutcomeV1 {
                        request_id: id,
                        result: Err(BatchWorkerErrorV1::MetricsUnavailable),
                    });
                }
                return Ok(BatchWorkerPollV1 {
                    expired: poll.expired_request_ids,
                    outcomes,
                    scanned_lanes: poll.scanned_lanes,
                    pending: self.inner.pending.len(),
                });
            }
            if batch.requests.len() > 1 {
                outcomes.extend(self.execute_native_batch(
                    now_ms,
                    started,
                    &batch.key,
                    batch.requests,
                ));
            } else {
                for intent in batch.requests {
                    let id = intent.request_id;
                    self.inner.retired.insert(terminal_request_fingerprint(&id));
                    let outcome = match self.inner.pending.remove(&id) {
                        None => Err(BatchWorkerErrorV1::NoAdmission),
                        Some(mut pending) => {
                            if !self.metrics_available_for_effect() {
                                Err(BatchWorkerErrorV1::MetricsUnavailable)
                            } else if intent.deadline_ms <= elapsed_now_ms(now_ms, started) {
                                Err(BatchWorkerErrorV1::DeadlineExpired)
                            } else if pending.feature.digest() != intent.feature_digest
                                || pending.signed.grant.authority_epoch
                                    != intent.key.authority_epoch
                                || !self.binding_current(&intent.key)
                            {
                                Err(BatchWorkerErrorV1::InvalidBinding)
                            } else {
                                pending.request.feature_vector_q24 =
                                    pending.feature.as_slice().to_vec();
                                let start = Instant::now();
                                let frontier = self.frontier.clone();
                                let key = intent.key;
                                let deadline_ms = intent.deadline_ms;
                                let mut result = claim_final_use(
                                    &self.inner.authority,
                                    &pending.signed,
                                    &pending.binding,
                                )
                                .map_err(|_| BatchWorkerErrorV1::Authority)
                                .and_then(|token| {
                                    self.inner
                                        .authority
                                        .with_verified_effect(token, &pending.binding, || {
                                            if !native_live_current(frontier.as_ref(), &key) {
                                                return Err(BatchWorkerErrorV1::InvalidBinding);
                                            }
                                            let effect_now_ms = elapsed_now_ms(now_ms, started);
                                            if effect_now_ms >= deadline_ms {
                                                return Err(BatchWorkerErrorV1::DeadlineExpired);
                                            }
                                            let result = self
                                                .inner
                                                .worker
                                                .run_neuron_features_receipt(
                                                    effect_now_ms,
                                                    &pending.model_id,
                                                    pending.request,
                                                )
                                                .map_err(|_| BatchWorkerErrorV1::Worker);
                                            if !native_live_current(frontier.as_ref(), &key)
                                                || elapsed_now_ms(now_ms, started) >= deadline_ms
                                            {
                                                return Err(BatchWorkerErrorV1::StaleAfterEffect);
                                            }
                                            result
                                        })
                                        .map_err(|_| BatchWorkerErrorV1::Authority)?
                                });
                                if let Some(sink) = &self.inner.metric_sink {
                                    self.metrics_flushed.store(false, Ordering::Release);
                                    let metric_result = sink.record(PhaseMetricEventV1 {
                                        scope_digest: Digest32::of_bytes(
                                            batch.key.scope_id.as_str().as_bytes(),
                                        ),
                                        operation_digest: Digest32::of_bytes(
                                            id.as_str().as_bytes(),
                                        ),
                                        phase: PhaseMetricKindV1::NeuronFeature,
                                        latency_micros: u64::try_from(start.elapsed().as_micros())
                                            .unwrap_or(u64::MAX),
                                        succeeded: matches!(
                                            &result,
                                            Ok(receipt) if receipt.status
                                                == NeuronFeatureTerminalStatusV1::Succeeded
                                        ),
                                    });
                                    if metric_result.is_err() {
                                        self.inner.failed_metrics.fetch_add(1, Ordering::Release);
                                        // The signed effect cannot be undone. Do not publish
                                        // a successful receipt without its terminal Evidence.
                                        if result.is_ok() {
                                            result = Err(
                                                BatchWorkerErrorV1::TerminalTelemetryIndeterminate,
                                            );
                                        }
                                    }
                                }
                                result
                            }
                        }
                    };
                    outcomes.push(BatchWorkerItemOutcomeV1 {
                        request_id: id,
                        result: outcome,
                    });
                }
            }
        }
        // An accepted async Evidence record is not an fsynced WAL row.
        // Publish no successful signed effect while its terminal evidence
        // remains in the writer queue. Flush outside all Final-use fences,
        // after the original backend and its terminal records have settled.
        if self.inner.metric_sink.is_some() && outcomes.iter().any(|item| item.result.is_ok()) {
            if !self.flush_production_metrics() {
                // The physical effect has already happened. The original
                // durable nonce/identity remains consumed; a failure to
                // confirm the group commit can never authorize a retry.
                for item in &mut outcomes {
                    if item.result.is_ok() {
                        item.result = Err(BatchWorkerErrorV1::TerminalTelemetryIndeterminate);
                    }
                }
            } else {
                // A real fsync may block while Control moves the CNS route
                // or an individual member crosses its deadline. The batch
                // is not partly publishable even after durable Evidence.
                // Complete every successful member's live readback before
                // sampling time: an external reader may itself block.
                let mut stale = false;
                for item in &outcomes {
                    if item.result.is_ok() {
                        match publication_checks.get(&item.request_id) {
                            Some((key, _)) => {
                                if !self.binding_current(key) {
                                    stale = true;
                                }
                            }
                            None => stale = true,
                        }
                    }
                }
                let after_live_reads_ms = elapsed_now_ms(now_ms, started);
                for item in &outcomes {
                    if item.result.is_ok()
                        && publication_checks
                            .get(&item.request_id)
                            .is_none_or(|(_, deadline)| *deadline <= after_live_reads_ms)
                    {
                        stale = true;
                    }
                }
                if stale {
                    for item in &mut outcomes {
                        if item.result.is_ok() {
                            item.result = Err(BatchWorkerErrorV1::StaleAfterEffect);
                        }
                    }
                }
            }
        }
        Ok(BatchWorkerPollV1 {
            expired: poll.expired_request_ids,
            outcomes,
            scanned_lanes: poll.scanned_lanes,
            pending: self.inner.pending.len(),
        })
    }

    fn execute_native_batch(
        &mut self,
        now_ms: u64,
        dispatch_started: Instant,
        key: &MicrobatchKeyV1,
        intents: Vec<InferenceIntentV1>,
    ) -> Vec<BatchWorkerItemOutcomeV1> {
        let started = Instant::now();
        let mut items = Vec::with_capacity(intents.len());
        for intent in intents {
            self.inner
                .retired
                .insert(terminal_request_fingerprint(&intent.request_id));
            let pending = self.inner.pending.remove(&intent.request_id);
            items.push((intent, pending));
        }

        let executed = (|| -> Result<Vec<NeuronFeatureReceiptV1>, BatchWorkerErrorV1> {
            let mut model_id: Option<&str> = None;
            for (intent, pending) in &items {
                let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                if intent.deadline_ms <= elapsed_now_ms(now_ms, dispatch_started) {
                    return Err(BatchWorkerErrorV1::DeadlineExpired);
                }
                if pending.feature.digest() != intent.feature_digest
                    || !intent.key.physical_compatible_with(key)
                    || !self.binding_current(&intent.key)
                    || pending.signed.grant.authority_epoch != intent.key.authority_epoch
                    || pending.request.authorization.request_id != intent.request_id.as_str()
                {
                    return Err(BatchWorkerErrorV1::InvalidBinding);
                }
                if let Some(previous) = model_id {
                    if previous != pending.model_id {
                        return Err(BatchWorkerErrorV1::InvalidBinding);
                    }
                } else {
                    // The native trait is required by this owner's type.
                    // Confirm the actual loaded model before any nonce burn.
                    if !self
                        .inner
                        .worker
                        .model_matches_digest(&pending.model_id, intent.key.model_digest)
                    {
                        return Err(BatchWorkerErrorV1::InvalidBinding);
                    }
                    model_id = Some(&pending.model_id);
                }
                if native_binding_with_slice(
                    self.inner.worker.worker_id(),
                    &intent.key,
                    &pending.request,
                    pending.feature.as_slice(),
                )? != pending.binding
                {
                    return Err(BatchWorkerErrorV1::InvalidBinding);
                }
            }
            let model_id = model_id.ok_or(BatchWorkerErrorV1::NoAdmission)?.to_owned();
            // Prevalidate all members before one durable nonce-group claim.
            // A denied member never causes a partially dispatched model batch.
            let entries = items
                .iter()
                .map(|(_, pending)| {
                    let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    Ok((&pending.signed, &pending.binding))
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            let tokens =
                codex_hepta_contracts::claim_final_use_batch(&self.inner.authority, &entries)
                    .map_err(|_| BatchWorkerErrorV1::Authority)?;
            let claimed = tokens
                .into_iter()
                .zip(items.iter())
                .map(|(token, (_, pending))| {
                    let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    Ok((token, pending.binding.clone()))
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            // Every Current V2 binding was checked before the group claim.
            // Materialize the bounded V1 vectors for the existing checked
            // backend; it retains its complete input/output memory accounting.
            let requests = items
                .iter_mut()
                .map(|(_, pending)| {
                    let pending = pending.take().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    let mut request = pending.request;
                    request.feature_vector_q24 = pending.feature.as_slice().to_vec();
                    Ok(request)
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            // Re-read every original Scope/fence before and after the single
            // physical backend call; the representative batch key grants none
            // of its other members authority. A raced effect is unresolved.
            let frontier = self.frontier.clone();
            let scope_keys = items
                .iter()
                .map(|(intent, _)| intent.key.clone())
                .collect::<Vec<_>>();
            let deadlines = items
                .iter()
                .map(|(intent, _)| intent.deadline_ms)
                .collect::<Vec<_>>();
            let mut stale_before_effect = false;
            let mut deadline_before_effect = false;
            let mut stale_after_effect = false;
            let executed = FinalUseAuthority::with_verified_effect_batch(
                &self.inner.authority,
                claimed,
                || {
                    if scope_keys
                        .iter()
                        .any(|key| !native_live_current(frontier.as_ref(), key))
                    {
                        stale_before_effect = true;
                        return Err(crate::model_worker::Error::FeatureContract);
                    }
                    let effect_now_ms = elapsed_now_ms(now_ms, dispatch_started);
                    if deadlines.iter().any(|deadline| *deadline <= effect_now_ms) {
                        deadline_before_effect = true;
                        return Err(crate::model_worker::Error::DeadlineExpired);
                    }
                    let result = self.inner.worker.run_neuron_features_batch_receipts(
                        effect_now_ms,
                        &model_id,
                        requests,
                    );
                    if scope_keys
                        .iter()
                        .any(|key| !native_live_current(frontier.as_ref(), key))
                        || deadlines
                            .iter()
                            .any(|deadline| *deadline <= elapsed_now_ms(now_ms, dispatch_started))
                    {
                        stale_after_effect = true;
                    }
                    result
                },
            );
            if stale_after_effect {
                return Err(BatchWorkerErrorV1::StaleAfterEffect);
            }
            if deadline_before_effect {
                return Err(BatchWorkerErrorV1::DeadlineExpired);
            }
            if stale_before_effect {
                return Err(BatchWorkerErrorV1::InvalidBinding);
            }
            executed
                .map_err(|_| BatchWorkerErrorV1::Authority)?
                .map_err(|_| BatchWorkerErrorV1::Worker)
        })();

        let mut results = match executed {
            Ok(receipts) if receipts.len() == items.len() => {
                receipts.into_iter().map(Ok).collect::<Vec<_>>()
            }
            Ok(_) => vec![Err(BatchWorkerErrorV1::Worker); items.len()],
            Err(error) => vec![Err(error); items.len()],
        };
        let mut outcomes = Vec::with_capacity(items.len());
        let mut lost_terminal_evidence = false;
        for ((intent, _), result) in items.into_iter().zip(results.drain(..)) {
            if let Some(sink) = &self.inner.metric_sink {
                self.metrics_flushed.store(false, Ordering::Release);
                let metric_result = sink.record(PhaseMetricEventV1 {
                    scope_digest: Digest32::of_bytes(intent.key.scope_id.as_str().as_bytes()),
                    operation_digest: Digest32::of_bytes(intent.request_id.as_str().as_bytes()),
                    phase: PhaseMetricKindV1::NeuronFeature,
                    latency_micros: u64::try_from(started.elapsed().as_micros())
                        .unwrap_or(u64::MAX),
                    succeeded: matches!(
                        &result,
                        Ok(receipt) if receipt.status
                            == NeuronFeatureTerminalStatusV1::Succeeded
                    ),
                });
                if metric_result.is_err() {
                    self.inner.failed_metrics.fetch_add(1, Ordering::Release);
                    lost_terminal_evidence = true;
                }
            }
            outcomes.push(BatchWorkerItemOutcomeV1 {
                request_id: intent.request_id,
                result,
            });
        }
        if lost_terminal_evidence {
            // The original physical batch already ran. Failure of even one
            // member's terminal Evidence means the group cannot publish a
            // partially certified set of successful results. Preserve real
            // effect/nonce histories; never dispatch or claim another grant.
            for outcome in &mut outcomes {
                if outcome.result.is_ok() {
                    outcome.result = Err(BatchWorkerErrorV1::TerminalTelemetryIndeterminate);
                }
            }
        }
        outcomes
    }
}

#[cfg(test)]
#[path = "native_batched_neuron_tests.rs"]
mod tests;
