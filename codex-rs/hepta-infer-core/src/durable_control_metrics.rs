//! WAL phase observations use the concrete Evidence writer. Their failure
//! never changes an already completed WAL result or authorizes an effect.

use super::DurableInferenceControl;
#[cfg(unix)]
use super::production::ProductionMetricsOwner;
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Instant;

#[derive(Debug, Default)]
pub(super) struct WalMetrics {
    sink: Option<Arc<DurablePhaseMetricSinkV1>>,
    failed: AtomicBool,
    #[cfg(unix)]
    production_owner: Option<ProductionMetricsOwner>,
}

impl DurableInferenceControl {
    /// Attach the actual Evidence writer once. Attaching a different writer
    /// fences telemetry readiness and retains the original writer; it cannot
    /// erase a previous loss or turn telemetry into dispatch authority.
    pub fn with_metrics_sink(mut self, sink: Arc<DurablePhaseMetricSinkV1>) -> Self {
        match &self.metrics.sink {
            Some(current) if !Arc::ptr_eq(current, &sink) => {
                self.metrics.failed.store(/*val*/ true, Ordering::Release);
            }
            Some(_) => {}
            None => self.metrics.sink = Some(sink),
        }
        self
    }

    #[cfg(unix)]
    pub(super) fn bind_production_metrics_owner(&mut self, owner: ProductionMetricsOwner) {
        if self.metrics.production_owner.is_some() {
            self.metrics.failed.store(/*val*/ true, Ordering::Release);
        } else {
            self.metrics.production_owner = Some(owner);
        }
    }

    /// This reports telemetry health only. A durable flush and the caller's
    /// independent authorization checks are still required for qualification.
    pub fn production_metrics_ready(&self) -> bool {
        if self.poisoned {
            return false;
        }
        let Some(sink) = &self.metrics.sink else {
            return false;
        };
        #[cfg(unix)]
        {
            if self
                .production_owner
                .as_ref()
                .is_some_and(|owner| owner.validate(&self.file).is_err())
                || self
                    .metrics
                    .production_owner
                    .as_ref()
                    .is_some_and(|owner| owner.validate().is_err())
            {
                self.metrics.failed.store(/*val*/ true, Ordering::Release);
            }
        }
        if !sink.healthy() {
            self.metrics.failed.store(/*val*/ true, Ordering::Release);
        }
        !self.metrics.failed.load(Ordering::Acquire)
    }

    pub fn flush_production_metrics(&self) -> bool {
        if !self.production_metrics_ready() {
            return false;
        }
        let Some(sink) = &self.metrics.sink else {
            return false;
        };
        if sink.flush().is_err() {
            self.metrics.failed.store(/*val*/ true, Ordering::Release);
        }
        self.production_metrics_ready()
    }
}

impl WalMetrics {
    pub(super) fn record(&self, path: &Path, encoded: &str, started: Instant, succeeded: bool) {
        #[cfg(test)]
        super::metrics_panic_tests::panic_if_armed();
        if let Some(sink) = &self.sink
            && sink
                .record(PhaseMetricEventV1 {
                    scope_digest: Digest32::of_bytes(path.to_string_lossy().as_bytes()),
                    operation_digest: Digest32::of_bytes(encoded.as_bytes()),
                    phase: PhaseMetricKindV1::Wal,
                    latency_micros: u64::try_from(started.elapsed().as_micros())
                        .unwrap_or(u64::MAX),
                    succeeded,
                })
                .is_err()
        {
            self.failed.store(/*val*/ true, Ordering::Release);
        }
    }
}
