//! Worker lifecycle counters for the canonical owner runner.
//!
//! These observations do not grant authority or certify owner-stage success.
//! Counters are sampled independently; a snapshot is not an atomic transaction.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize)]
pub struct AgentdIntelligenceWorkerSnapshotV1 {
    pub worker_slots: u64,
    pub active_workers: u64,
    pub peak_active_workers: u64,
    pub timed_out_active_workers: u64,
    pub busy_rejections: u64,
    pub request_timeouts: u64,
    pub late_worker_completions: u64,
    pub worker_crashes: u64,
    pub hard_timeout_trips: u64,
    pub queue_wait_observations: u64,
    pub queue_wait_total_micros: u64,
    pub queue_wait_max_micros: u64,
    pub permit_hold_observations: u64,
    pub permit_hold_total_micros: u64,
    pub permit_hold_max_micros: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum AgentdIntelligenceTimeoutSourceV1 {
    Request,
    Watchdog,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum AgentdIntelligenceWorkerLifecycleV1 {
    Running,
    TimedOut,
    Finished,
}

#[derive(Debug)]
struct AgentdIntelligenceWorkerTimeoutInnerV1 {
    lifecycle: AgentdIntelligenceWorkerLifecycleV1,
    timed_out: bool,
    request_timeout_counted: bool,
    active_timeout_counted: bool,
}

pub(crate) struct AgentdIntelligenceWorkerTimeoutStateV1 {
    telemetry: Arc<AgentdIntelligenceWorkerTelemetryV1>,
    inner: Mutex<AgentdIntelligenceWorkerTimeoutInnerV1>,
}

impl AgentdIntelligenceWorkerTimeoutStateV1 {
    fn new(telemetry: Arc<AgentdIntelligenceWorkerTelemetryV1>) -> Self {
        Self {
            telemetry,
            inner: Mutex::new(AgentdIntelligenceWorkerTimeoutInnerV1 {
                lifecycle: AgentdIntelligenceWorkerLifecycleV1::Running,
                timed_out: false,
                request_timeout_counted: false,
                active_timeout_counted: false,
            }),
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, AgentdIntelligenceWorkerTimeoutInnerV1> {
        self.inner
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    /// Count one winning timeout transition while the worker is still active.
    /// A caller timeout observed after worker completion does not increment
    /// this counter; request and watchdog observers share this same state.
    pub(crate) fn observe_timeout(&self, _source: AgentdIntelligenceTimeoutSourceV1) -> bool {
        let mut state = self.lock();
        if state.lifecycle == AgentdIntelligenceWorkerLifecycleV1::Finished || state.timed_out {
            return false;
        }
        state.lifecycle = AgentdIntelligenceWorkerLifecycleV1::TimedOut;
        state.timed_out = true;
        if !state.request_timeout_counted {
            state.request_timeout_counted = true;
            saturating_increment(&self.telemetry.request_timeouts);
        }
        if !state.active_timeout_counted {
            state.active_timeout_counted = true;
            saturating_increment(&self.telemetry.timed_out_active_workers);
        }
        true
    }

    pub(crate) fn finish(&self) {
        let mut state = self.lock();
        if state.lifecycle == AgentdIntelligenceWorkerLifecycleV1::Finished {
            return;
        }
        let timed_out = state.timed_out;
        state.lifecycle = AgentdIntelligenceWorkerLifecycleV1::Finished;
        if state.active_timeout_counted {
            state.active_timeout_counted = false;
            decrement_nonzero(&self.telemetry.timed_out_active_workers);
        }
        if timed_out {
            saturating_increment(&self.telemetry.late_worker_completions);
        }
    }

    pub(crate) fn record_hard_timeout_trip(&self) {
        self.telemetry.record_hard_timeout_trip();
    }

    #[cfg(test)]
    #[must_use]
    pub(crate) fn is_timed_out(&self) -> bool {
        self.lock().timed_out
    }

    #[cfg(test)]
    #[must_use]
    pub(crate) fn is_finished(&self) -> bool {
        self.lock().lifecycle == AgentdIntelligenceWorkerLifecycleV1::Finished
    }
}

pub(crate) struct AgentdIntelligenceWorkerTelemetryV1 {
    worker_slots: u64,
    active_workers: AtomicU64,
    peak_active_workers: AtomicU64,
    timed_out_active_workers: AtomicU64,
    busy_rejections: AtomicU64,
    request_timeouts: AtomicU64,
    late_worker_completions: AtomicU64,
    worker_crashes: AtomicU64,
    hard_timeout_trips: AtomicU64,
    queue_wait_observations: AtomicU64,
    queue_wait_total_micros: AtomicU64,
    queue_wait_max_micros: AtomicU64,
    permit_hold_observations: AtomicU64,
    permit_hold_total_micros: AtomicU64,
    permit_hold_max_micros: AtomicU64,
}

impl AgentdIntelligenceWorkerTelemetryV1 {
    pub(crate) fn new(worker_slots: usize) -> Self {
        Self {
            worker_slots: u64::try_from(worker_slots).unwrap_or(u64::MAX),
            active_workers: AtomicU64::new(0),
            peak_active_workers: AtomicU64::new(0),
            timed_out_active_workers: AtomicU64::new(0),
            busy_rejections: AtomicU64::new(0),
            request_timeouts: AtomicU64::new(0),
            late_worker_completions: AtomicU64::new(0),
            worker_crashes: AtomicU64::new(0),
            hard_timeout_trips: AtomicU64::new(0),
            queue_wait_observations: AtomicU64::new(0),
            queue_wait_total_micros: AtomicU64::new(0),
            queue_wait_max_micros: AtomicU64::new(0),
            permit_hold_observations: AtomicU64::new(0),
            permit_hold_total_micros: AtomicU64::new(0),
            permit_hold_max_micros: AtomicU64::new(0),
        }
    }

    pub(crate) fn snapshot(&self) -> AgentdIntelligenceWorkerSnapshotV1 {
        AgentdIntelligenceWorkerSnapshotV1 {
            worker_slots: self.worker_slots,
            active_workers: self.active_workers.load(Ordering::Acquire),
            peak_active_workers: self.peak_active_workers.load(Ordering::Acquire),
            timed_out_active_workers: self.timed_out_active_workers.load(Ordering::Acquire),
            busy_rejections: self.busy_rejections.load(Ordering::Acquire),
            request_timeouts: self.request_timeouts.load(Ordering::Acquire),
            late_worker_completions: self.late_worker_completions.load(Ordering::Acquire),
            worker_crashes: self.worker_crashes.load(Ordering::Acquire),
            hard_timeout_trips: self.hard_timeout_trips.load(Ordering::Acquire),
            queue_wait_observations: self.queue_wait_observations.load(Ordering::Acquire),
            queue_wait_total_micros: self.queue_wait_total_micros.load(Ordering::Acquire),
            queue_wait_max_micros: self.queue_wait_max_micros.load(Ordering::Acquire),
            permit_hold_observations: self.permit_hold_observations.load(Ordering::Acquire),
            permit_hold_total_micros: self.permit_hold_total_micros.load(Ordering::Acquire),
            permit_hold_max_micros: self.permit_hold_max_micros.load(Ordering::Acquire),
        }
    }

    pub(crate) fn worker_started(self: &Arc<Self>) -> AgentdIntelligenceWorkerGuardV1 {
        let active = saturating_increment(&self.active_workers);
        self.peak_active_workers.fetch_max(active, Ordering::AcqRel);
        AgentdIntelligenceWorkerGuardV1 {
            telemetry: Arc::clone(self),
            timeout_state: Arc::new(AgentdIntelligenceWorkerTimeoutStateV1::new(Arc::clone(
                self,
            ))),
            permit_started: Instant::now(),
        }
    }

    pub(crate) fn record_busy(&self) {
        saturating_increment(&self.busy_rejections);
    }

    pub(crate) fn record_worker_crash(&self) {
        saturating_increment(&self.worker_crashes);
    }

    pub(crate) fn record_hard_timeout_trip(&self) {
        saturating_increment(&self.hard_timeout_trips);
    }

    /// Measures the existing nonblocking admission attempt; it never waits for capacity.
    pub(crate) fn record_queue_wait(&self, elapsed_micros: u64) {
        record_duration(
            &self.queue_wait_observations,
            &self.queue_wait_total_micros,
            &self.queue_wait_max_micros,
            elapsed_micros,
        );
    }
}

pub(crate) struct AgentdIntelligenceWorkerGuardV1 {
    telemetry: Arc<AgentdIntelligenceWorkerTelemetryV1>,
    timeout_state: Arc<AgentdIntelligenceWorkerTimeoutStateV1>,
    permit_started: Instant,
}

impl AgentdIntelligenceWorkerGuardV1 {
    pub(crate) fn timeout_state(&self) -> Arc<AgentdIntelligenceWorkerTimeoutStateV1> {
        Arc::clone(&self.timeout_state)
    }
}

impl Drop for AgentdIntelligenceWorkerGuardV1 {
    fn drop(&mut self) {
        self.timeout_state.finish();
        let elapsed_micros =
            u64::try_from(self.permit_started.elapsed().as_micros()).unwrap_or(u64::MAX);
        saturating_increment(&self.telemetry.permit_hold_observations);
        saturating_add(&self.telemetry.permit_hold_total_micros, elapsed_micros);
        self.telemetry
            .permit_hold_max_micros
            .fetch_max(elapsed_micros, Ordering::AcqRel);
        decrement_nonzero(&self.telemetry.active_workers);
    }
}

fn record_duration(
    observations: &AtomicU64,
    total: &AtomicU64,
    maximum: &AtomicU64,
    elapsed_micros: u64,
) {
    saturating_increment(observations);
    saturating_add(total, elapsed_micros);
    maximum.fetch_max(elapsed_micros, Ordering::AcqRel);
}

fn saturating_increment(value: &AtomicU64) -> u64 {
    let mut current = value.load(Ordering::Acquire);
    loop {
        let next = current.saturating_add(1);
        match value.compare_exchange_weak(current, next, Ordering::AcqRel, Ordering::Acquire) {
            Ok(_) => return next,
            Err(observed) => current = observed,
        }
    }
}

fn saturating_add(value: &AtomicU64, amount: u64) {
    let mut current = value.load(Ordering::Acquire);
    loop {
        let next = current.saturating_add(amount);
        match value.compare_exchange_weak(current, next, Ordering::AcqRel, Ordering::Acquire) {
            Ok(_) => return,
            Err(observed) => current = observed,
        }
    }
}

fn decrement_nonzero(value: &AtomicU64) {
    let mut current = value.load(Ordering::Acquire);
    while current != 0 {
        match value.compare_exchange_weak(current, current - 1, Ordering::AcqRel, Ordering::Acquire)
        {
            Ok(_) => return,
            Err(observed) => current = observed,
        }
    }
}

#[cfg(test)]
#[path = "intelligence_observability_tests.rs"]
mod tests;

#[path = "intelligence_observability_dwell.rs"]
mod dwell;
#[path = "intelligence_observability_metrics.rs"]
mod metrics;
#[path = "intelligence_observability_types.rs"]
mod types;

pub use dwell::AgentdIntelligenceRunDwellSnapshotV1;
pub use dwell::AgentdIntelligenceRunPhaseDurationV1;
pub use metrics::AgentdIntelligenceTelemetryV1;
pub use types::AgentdIntelligenceStageTelemetrySnapshotV1;
pub use types::AgentdIntelligenceTelemetrySnapshotV1;
