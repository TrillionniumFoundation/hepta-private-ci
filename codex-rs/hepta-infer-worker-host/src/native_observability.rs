//! Bounded, process-local compatibility diagnostics for hosted recovery.
//!
//! These observations do not replace the existing durable control metrics or
//! its readiness owner. Counts are incomplete after restart or saturation and
//! must never release capacity, authorize work, or qualify execution success.

use std::collections::BTreeMap;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

const MAX_TRACKED_REQUESTS: usize = 4_096;
const MAX_TRACKED_REQUEST_ID_BYTES: usize = 256;

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct NativeMetricsSnapshot {
    pub indeterminate_total: u64,
    pub indeterminate_current: usize,
    pub oldest_indeterminate_age_ms: Option<u64>,
    /// Process-local observed unknowns, not the authoritative WAL capacity.
    pub held_reservations: usize,
    pub reconciliation_attempts: u64,
    pub reconciliation_successes: u64,
    pub reconciliation_failures: u64,
    pub missing_usage_total: u64,
    pub missing_usage_current: usize,
    pub authority_denials: u64,
    pub cancellation_to_interrupt_last_micros: Option<u64>,
    pub journal_capacity_rejections: u64,
    pub provider_receipt_resolutions: u64,
    /// Nonzero means live counts are lower bounds until reconciled with the WAL.
    pub dropped_request_observations: u64,
}

#[derive(Clone, Copy)]
enum RequestObservation {
    Indeterminate { since_ms: u64 },
    MissingUsage,
}

#[derive(Default)]
struct NativeMetrics {
    indeterminate_total: AtomicU64,
    reconciliation_attempts: AtomicU64,
    reconciliation_successes: AtomicU64,
    reconciliation_failures: AtomicU64,
    missing_usage_total: AtomicU64,
    authority_denials: AtomicU64,
    cancellation_to_interrupt_last_micros: AtomicU64,
    journal_capacity_rejections: AtomicU64,
    provider_receipt_resolutions: AtomicU64,
    dropped_request_observations: AtomicU64,
    live: Mutex<BTreeMap<String, RequestObservation>>,
}

impl NativeMetrics {
    fn snapshot(&self, now_ms: u64) -> NativeMetricsSnapshot {
        let live = self
            .live
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let mut unknown = 0;
        let mut missing_usage = 0;
        let mut oldest = None;
        for observation in live.values() {
            match observation {
                RequestObservation::Indeterminate { since_ms } => {
                    unknown += 1;
                    oldest = Some(oldest.map_or(*since_ms, |value: u64| value.min(*since_ms)));
                }
                RequestObservation::MissingUsage => missing_usage += 1,
            }
        }
        let interrupt = self
            .cancellation_to_interrupt_last_micros
            .load(Ordering::Relaxed);
        NativeMetricsSnapshot {
            indeterminate_total: self.indeterminate_total.load(Ordering::Relaxed),
            indeterminate_current: unknown,
            oldest_indeterminate_age_ms: oldest.map(|first| now_ms.saturating_sub(first)),
            held_reservations: unknown,
            reconciliation_attempts: self.reconciliation_attempts.load(Ordering::Relaxed),
            reconciliation_successes: self.reconciliation_successes.load(Ordering::Relaxed),
            reconciliation_failures: self.reconciliation_failures.load(Ordering::Relaxed),
            missing_usage_total: self.missing_usage_total.load(Ordering::Relaxed),
            missing_usage_current: missing_usage,
            authority_denials: self.authority_denials.load(Ordering::Relaxed),
            cancellation_to_interrupt_last_micros: (interrupt != 0).then_some(interrupt),
            journal_capacity_rejections: self.journal_capacity_rejections.load(Ordering::Relaxed),
            provider_receipt_resolutions: self.provider_receipt_resolutions.load(Ordering::Relaxed),
            dropped_request_observations: self.dropped_request_observations.load(Ordering::Relaxed),
        }
    }

    fn record(&self, request_id: &str, terminal: bool, usage_known: bool, now_ms: u64) {
        let mut live = self
            .live
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if terminal && usage_known {
            live.remove(request_id);
            return;
        }
        if request_id.is_empty()
            || request_id.len() > MAX_TRACKED_REQUEST_ID_BYTES
            || (!live.contains_key(request_id) && live.len() >= MAX_TRACKED_REQUESTS)
        {
            increment(&self.dropped_request_observations);
            return;
        }
        if terminal {
            if !matches!(live.get(request_id), Some(RequestObservation::MissingUsage)) {
                increment(&self.missing_usage_total);
            }
            live.insert(request_id.to_string(), RequestObservation::MissingUsage);
        } else if !matches!(
            live.get(request_id),
            Some(RequestObservation::Indeterminate { .. })
        ) {
            increment(&self.indeterminate_total);
            live.insert(
                request_id.to_string(),
                RequestObservation::Indeterminate { since_ms: now_ms },
            );
        }
    }
}

static METRICS: OnceLock<NativeMetrics> = OnceLock::new();

fn metrics() -> &'static NativeMetrics {
    METRICS.get_or_init(NativeMetrics::default)
}

pub fn native_metrics_snapshot() -> NativeMetricsSnapshot {
    metrics().snapshot(wall_clock_ms())
}

pub(crate) fn record_output(request_id: &str, output: &crate::native_app_server::NativeRunOutput) {
    metrics().record(
        request_id,
        output.terminal_observed,
        output.observed_output_tokens.is_some(),
        wall_clock_ms(),
    );
}

/// An explicit denial from the independently operated final-use authority.
pub fn record_authority_denial() {
    increment(&metrics().authority_denials);
}

/// An observed cancellation-to-interrupt latency, not an inferred completion.
pub fn record_cancellation_to_interrupt_latency(micros: u64) {
    metrics()
        .cancellation_to_interrupt_last_micros
        .store(micros.max(1), Ordering::Relaxed);
}

/// A caller's actual journal-capacity refusal, not a capacity override.
pub fn record_journal_capacity_rejection() {
    increment(&metrics().journal_capacity_rejections);
}

pub(crate) struct ReconciliationAttempt {
    successful: bool,
}

impl ReconciliationAttempt {
    pub(crate) fn begin() -> Self {
        increment(&metrics().reconciliation_attempts);
        Self { successful: false }
    }

    pub(crate) fn complete(
        mut self,
        request_id: &str,
        output: &crate::native_app_server::NativeRunOutput,
        provider_receipt: bool,
    ) {
        record_output(request_id, output);
        increment(&metrics().reconciliation_successes);
        if provider_receipt {
            increment(&metrics().provider_receipt_resolutions);
        }
        self.successful = true;
    }
}

impl Drop for ReconciliationAttempt {
    fn drop(&mut self) {
        if !self.successful {
            increment(&metrics().reconciliation_failures);
        }
    }
}

fn increment(counter: &AtomicU64) {
    let _ = counter.fetch_update(Ordering::Relaxed, Ordering::Relaxed, |current| {
        Some(current.saturating_add(1))
    });
}

fn wall_clock_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .ok()
        .and_then(|duration| u64::try_from(duration.as_millis()).ok())
        .unwrap_or(0)
}

#[cfg(test)]
#[path = "native_observability_tests.rs"]
mod tests;
