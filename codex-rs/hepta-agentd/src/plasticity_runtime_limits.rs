//! Resource charges and observations for the governed proposal scheduler.

use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PlasticityRuntimeLimitsV1 {
    pub queue_capacity_per_kind: usize,
    /// Conservative request charges, including every variable-size collection.
    /// This excludes caller-owned allocations before admission, spare capacity,
    /// and temporary work performed by the product owner; it is not a peak-RSS bound.
    pub maximum_inflight_accounted_bytes: usize,
    pub maximum_inflight_work_units: usize,
    pub default_queue_deadline_seconds: u64,
}
impl PlasticityRuntimeLimitsV1 {
    pub fn validate(self) -> Result<Self, AgentdError> {
        if !(1..=MAX_PLASTICITY_RUNTIME_QUEUE).contains(&self.queue_capacity_per_kind) {
            return Err(AgentdError::Invalid(format!(
                "plasticity queue capacity must be within 1..={MAX_PLASTICITY_RUNTIME_QUEUE}"
            )));
        }
        if !(1..=MAX_PLASTICITY_RUNTIME_BYTES).contains(&self.maximum_inflight_accounted_bytes) {
            return Err(AgentdError::Invalid(format!(
                "plasticity byte budget must be within 1..={MAX_PLASTICITY_RUNTIME_BYTES}"
            )));
        }
        if !(1..=MAX_PLASTICITY_RUNTIME_WORK_UNITS).contains(&self.maximum_inflight_work_units) {
            return Err(AgentdError::Invalid(format!(
                "plasticity work budget must be within 1..={MAX_PLASTICITY_RUNTIME_WORK_UNITS}"
            )));
        }
        if self.default_queue_deadline_seconds == 0 || self.default_queue_deadline_seconds > 3_600 {
            return Err(AgentdError::Invalid(
                "plasticity default queue deadline must be within 1..=3600 seconds".to_string(),
            ));
        }
        Ok(self)
    }
}
impl Default for PlasticityRuntimeLimitsV1 {
    fn default() -> Self {
        Self {
            queue_capacity_per_kind: MAX_PLASTICITY_RUNTIME_QUEUE,
            maximum_inflight_accounted_bytes: DEFAULT_INFLIGHT_BYTES,
            maximum_inflight_work_units: DEFAULT_INFLIGHT_WORK_UNITS,
            default_queue_deadline_seconds: DEFAULT_QUEUE_DEADLINE_SECONDS,
        }
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct PlasticityRuntimeMetricsV1 {
    pub parameter_enqueued: u64,
    pub topology_enqueued: u64,
    pub completed: u64,
    pub failed: u64,
    pub deadline_rejected: u64,
    pub cancelled_before_start: u64,
    pub unavailable: u64,
    pub byte_budget_rejected: u64,
    pub work_budget_rejected: u64,
    pub queue_wait_micros_total: u64,
    pub queue_wait_micros_max: u64,
    pub service_micros_total: u64,
    pub service_micros_max: u64,
    /// Cumulative duration of successful terminal-journal append/sync calls.
    /// Includes idempotent append returns; failed calls do not advance it.
    pub terminal_commit_micros: u64,
}

#[derive(Default)]
pub(super) struct PlasticityRuntimeMetricsInnerV1 {
    pub(super) parameter_enqueued: AtomicU64,
    pub(super) topology_enqueued: AtomicU64,
    pub(super) completed: AtomicU64,
    pub(super) failed: AtomicU64,
    pub(super) deadline_rejected: AtomicU64,
    pub(super) cancelled_before_start: AtomicU64,
    pub(super) unavailable: AtomicU64,
    pub(super) byte_budget_rejected: AtomicU64,
    pub(super) work_budget_rejected: AtomicU64,
    pub(super) queue_wait_micros_total: AtomicU64,
    pub(super) queue_wait_micros_max: AtomicU64,
    pub(super) service_micros_total: AtomicU64,
    pub(super) service_micros_max: AtomicU64,
    pub(super) terminal_commit_micros: AtomicU64,
}
impl PlasticityRuntimeMetricsInnerV1 {
    pub(super) fn snapshot(&self) -> PlasticityRuntimeMetricsV1 {
        let load = |value: &AtomicU64| value.load(Ordering::Relaxed);
        PlasticityRuntimeMetricsV1 {
            parameter_enqueued: load(&self.parameter_enqueued),
            topology_enqueued: load(&self.topology_enqueued),
            completed: load(&self.completed),
            failed: load(&self.failed),
            deadline_rejected: load(&self.deadline_rejected),
            cancelled_before_start: load(&self.cancelled_before_start),
            unavailable: load(&self.unavailable),
            byte_budget_rejected: load(&self.byte_budget_rejected),
            work_budget_rejected: load(&self.work_budget_rejected),
            queue_wait_micros_total: load(&self.queue_wait_micros_total),
            queue_wait_micros_max: load(&self.queue_wait_micros_max),
            service_micros_total: load(&self.service_micros_total),
            service_micros_max: load(&self.service_micros_max),
            terminal_commit_micros: load(&self.terminal_commit_micros),
        }
    }
    pub(super) fn observe_queue_wait(&self, elapsed: Duration) {
        observe_duration(
            &self.queue_wait_micros_total,
            &self.queue_wait_micros_max,
            elapsed,
        );
    }
    pub(super) fn observe_terminal_commit(&self, elapsed: Duration) {
        let micros = u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX);
        self.terminal_commit_micros
            .fetch_add(micros, Ordering::Relaxed);
    }
    pub(super) fn observe_service(&self, elapsed: Duration) {
        observe_duration(
            &self.service_micros_total,
            &self.service_micros_max,
            elapsed,
        );
    }
}

fn observe_duration(total: &AtomicU64, maximum: &AtomicU64, elapsed: Duration) {
    let micros = u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX);
    total.fetch_add(micros, Ordering::Relaxed);
    maximum.fetch_max(micros, Ordering::Relaxed);
}
