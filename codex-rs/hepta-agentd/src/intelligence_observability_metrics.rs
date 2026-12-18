//! Aggregate actual owner work and authenticated manifest reads without caching authority.

use std::array;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use super::AgentdIntelligenceWorkerTelemetryV1;
use super::record_duration;
use super::saturating_add;
use super::saturating_increment;
use super::types::AgentdIntelligenceStageTelemetrySnapshotV1;
use super::types::AgentdIntelligenceTelemetrySnapshotV1;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalStageV1;

const STAGE_COUNT: usize = 7;

#[derive(Default)]
struct StageCounters {
    latency_observations: AtomicU64,
    latency_total_micros: AtomicU64,
    latency_max_micros: AtomicU64,
    rejected: AtomicU64,
    unavailable: AtomicU64,
    timed_out: AtomicU64,
    quarantined: AtomicU64,
    indeterminate: AtomicU64,
}

pub struct AgentdIntelligenceTelemetryV1 {
    pub(crate) worker: Arc<AgentdIntelligenceWorkerTelemetryV1>,
    dwell: super::dwell::RunDwellTracker,
    provider_configured: AtomicBool,
    run_identity_rejections: AtomicU64,
    currentness_rejections: AtomicU64,
    canonical_rejections: AtomicU64,
    ready_runs: AtomicU64,
    abstained_runs: AtomicU64,
    slow_path_runs: AtomicU64,
    candidate_count_observations: AtomicU64,
    candidate_count_total: AtomicU64,
    candidate_count_max: AtomicU64,
    last_authority_epoch: AtomicU64,
    authority_manifest_reads: AtomicU64,
    authority_manifest_observed_at_ms: AtomicU64,
    manifest_verification_observations: AtomicU64,
    manifest_verification_total_micros: AtomicU64,
    manifest_verification_max_micros: AtomicU64,
    stages: [StageCounters; STAGE_COUNT],
}

impl AgentdIntelligenceTelemetryV1 {
    #[must_use]
    pub fn new(worker_slots: usize) -> Self {
        Self {
            worker: Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(worker_slots)),
            dwell: super::dwell::RunDwellTracker::default(),
            provider_configured: AtomicBool::new(false),
            run_identity_rejections: AtomicU64::new(0),
            currentness_rejections: AtomicU64::new(0),
            canonical_rejections: AtomicU64::new(0),
            ready_runs: AtomicU64::new(0),
            abstained_runs: AtomicU64::new(0),
            slow_path_runs: AtomicU64::new(0),
            candidate_count_observations: AtomicU64::new(0),
            candidate_count_total: AtomicU64::new(0),
            candidate_count_max: AtomicU64::new(0),
            last_authority_epoch: AtomicU64::new(0),
            authority_manifest_reads: AtomicU64::new(0),
            authority_manifest_observed_at_ms: AtomicU64::new(0),
            manifest_verification_observations: AtomicU64::new(0),
            manifest_verification_total_micros: AtomicU64::new(0),
            manifest_verification_max_micros: AtomicU64::new(0),
            stages: array::from_fn(|_| StageCounters::default()),
        }
    }

    pub fn set_provider_configured(&self, configured: bool) {
        self.provider_configured
            .store(configured, Ordering::Release);
    }

    pub(crate) fn record_run_identity_rejection(&self) {
        saturating_increment(&self.run_identity_rejections);
    }

    pub(crate) fn record_currentness_rejection(&self) {
        saturating_increment(&self.currentness_rejections);
    }

    pub(crate) fn record_canonical_error(
        &self,
        error: &codex_hepta_intelligence::CanonicalIntelligenceError,
    ) {
        use codex_hepta_intelligence::CanonicalIntelligenceError;
        self.record_canonical_rejection();
        match error {
            CanonicalIntelligenceError::FreshnessUnavailable(_)
            | CanonicalIntelligenceError::StaleOwner(_)
            | CanonicalIntelligenceError::KeyDrift(_)
            | CanonicalIntelligenceError::AuthorityEpochDrift(_)
            | CanonicalIntelligenceError::RevocationFrontierDrift(_) => {
                self.record_currentness_rejection()
            }
            CanonicalIntelligenceError::ContinuationDeadline(stage) => {
                self.record_stage_failure(*stage, CanonicalPortFailureClassV1::TimedOut);
            }
            // Actual port failures were already observed at the delegating boundary.
            _ => {}
        }
    }

    pub(crate) fn record_canonical_rejection(&self) {
        saturating_increment(&self.canonical_rejections);
    }

    pub(crate) fn record_ready(&self) {
        saturating_increment(&self.ready_runs);
    }

    pub(crate) fn record_abstained(&self) {
        saturating_increment(&self.abstained_runs);
    }

    pub(crate) fn record_slow_path(&self) {
        saturating_increment(&self.slow_path_runs);
    }

    pub(crate) fn record_candidate_count(&self, count: usize) {
        let count = u64::try_from(count).unwrap_or(u64::MAX);
        saturating_increment(&self.candidate_count_observations);
        saturating_add(&self.candidate_count_total, count);
        self.candidate_count_max.fetch_max(count, Ordering::AcqRel);
    }

    pub(crate) fn record_authority_manifest(
        &self,
        authority_epoch: u64,
        observed_at_ms: u64,
        verification_micros: u64,
    ) {
        self.last_authority_epoch
            .fetch_max(authority_epoch, Ordering::AcqRel);
        saturating_increment(&self.authority_manifest_reads);
        self.authority_manifest_observed_at_ms
            .store(observed_at_ms, Ordering::Release);
        record_duration(
            &self.manifest_verification_observations,
            &self.manifest_verification_total_micros,
            &self.manifest_verification_max_micros,
            verification_micros,
        );
    }

    pub(crate) fn record_stage_latency(&self, stage: CanonicalStageV1, elapsed_micros: u64) {
        let counters = &self.stages[stage_index(stage)];
        record_duration(
            &counters.latency_observations,
            &counters.latency_total_micros,
            &counters.latency_max_micros,
            elapsed_micros,
        );
    }

    pub(crate) fn record_stage_failure(
        &self,
        stage: CanonicalStageV1,
        class: CanonicalPortFailureClassV1,
    ) {
        let counters = &self.stages[stage_index(stage)];
        match class {
            CanonicalPortFailureClassV1::Rejected => saturating_increment(&counters.rejected),
            CanonicalPortFailureClassV1::Unavailable => saturating_increment(&counters.unavailable),
            CanonicalPortFailureClassV1::TimedOut => saturating_increment(&counters.timed_out),
            CanonicalPortFailureClassV1::Quarantined => saturating_increment(&counters.quarantined),
            CanonicalPortFailureClassV1::Indeterminate => {
                saturating_increment(&counters.indeterminate)
            }
        };
    }

    /// Record only a receipt returned by the lifecycle owner. Telemetry never authorizes it.
    pub fn observe_run_receipt(&self, receipt: &crate::RunReceipt, observed_at_ms: u64) {
        self.dwell.observe(receipt, observed_at_ms);
    }

    #[must_use]
    pub fn tracks_run(&self, run_id: &str) -> bool {
        self.dwell.tracks(run_id)
    }

    pub(crate) fn tracked_run_ids(&self) -> Vec<String> {
        self.dwell.tracked_run_ids()
    }

    #[must_use]
    pub fn run_phase_dwell_snapshot(
        &self,
        run_id: &str,
        observed_at_ms: u64,
    ) -> Option<super::dwell::AgentdIntelligenceRunDwellSnapshotV1> {
        self.dwell.snapshot(run_id, observed_at_ms)
    }

    #[must_use]
    pub fn snapshot(&self) -> AgentdIntelligenceTelemetrySnapshotV1 {
        self.snapshot_at(wall_clock_ms().unwrap_or(0))
    }

    #[must_use]
    pub fn snapshot_at(&self, observed_at_ms: u64) -> AgentdIntelligenceTelemetrySnapshotV1 {
        let worker = self.worker.snapshot();
        let (tracked_run_dwell, run_dwell_evictions) = self.dwell.counts();
        let ready_runs = self.ready_runs.load(Ordering::Acquire);
        let abstained_runs = self.abstained_runs.load(Ordering::Acquire);
        let slow_path_runs = self.slow_path_runs.load(Ordering::Acquire);
        let decision_observations = ready_runs
            .saturating_add(abstained_runs)
            .saturating_add(slow_path_runs);
        let authority_manifest_observed_at_ms = nonzero(
            self.authority_manifest_observed_at_ms
                .load(Ordering::Acquire),
        );
        AgentdIntelligenceTelemetrySnapshotV1 {
            provider_configured: self.provider_configured.load(Ordering::Acquire),
            active_workers: worker.active_workers,
            peak_active_workers: worker.peak_active_workers,
            timed_out_active_workers: worker.timed_out_active_workers,
            worker_slots: worker.worker_slots,
            busy_rejections: worker.busy_rejections,
            request_timeouts: worker.request_timeouts,
            late_worker_completions: worker.late_worker_completions,
            hard_timeout_trips: worker.hard_timeout_trips,
            worker_crashes: worker.worker_crashes,
            queue_wait_observations: worker.queue_wait_observations,
            queue_wait_total_micros: worker.queue_wait_total_micros,
            queue_wait_max_micros: worker.queue_wait_max_micros,
            permit_hold_observations: worker.permit_hold_observations,
            permit_hold_total_micros: worker.permit_hold_total_micros,
            permit_hold_max_micros: worker.permit_hold_max_micros,
            run_identity_rejections: self.run_identity_rejections.load(Ordering::Acquire),
            currentness_rejections: self.currentness_rejections.load(Ordering::Acquire),
            canonical_rejections: self.canonical_rejections.load(Ordering::Acquire),
            ready_runs,
            abstained_runs,
            slow_path_runs,
            ready_ratio_ppm: ratio_ppm(ready_runs, decision_observations),
            abstained_ratio_ppm: ratio_ppm(abstained_runs, decision_observations),
            slow_path_ratio_ppm: ratio_ppm(slow_path_runs, decision_observations),
            candidate_count_observations: self.candidate_count_observations.load(Ordering::Acquire),
            candidate_count_total: self.candidate_count_total.load(Ordering::Acquire),
            candidate_count_max: self.candidate_count_max.load(Ordering::Acquire),
            last_authority_epoch: self.last_authority_epoch.load(Ordering::Acquire),
            authority_manifest_reads: self.authority_manifest_reads.load(Ordering::Acquire),
            authority_manifest_observed_at_ms,
            authority_snapshot_age_ms: authority_manifest_observed_at_ms
                .map(|value| observed_at_ms.saturating_sub(value)),
            manifest_verification_observations: self
                .manifest_verification_observations
                .load(Ordering::Acquire),
            manifest_verification_total_micros: self
                .manifest_verification_total_micros
                .load(Ordering::Acquire),
            manifest_verification_max_micros: self
                .manifest_verification_max_micros
                .load(Ordering::Acquire),
            tracked_run_dwell,
            run_dwell_evictions,
            stages: stage_order()
                .into_iter()
                .map(|stage| {
                    let counters = &self.stages[stage_index(stage)];
                    AgentdIntelligenceStageTelemetrySnapshotV1 {
                        stage,
                        latency_observations: counters.latency_observations.load(Ordering::Acquire),
                        latency_total_micros: counters.latency_total_micros.load(Ordering::Acquire),
                        latency_max_micros: counters.latency_max_micros.load(Ordering::Acquire),
                        rejected: counters.rejected.load(Ordering::Acquire),
                        unavailable: counters.unavailable.load(Ordering::Acquire),
                        timed_out: counters.timed_out.load(Ordering::Acquire),
                        quarantined: counters.quarantined.load(Ordering::Acquire),
                        indeterminate: counters.indeterminate.load(Ordering::Acquire),
                    }
                })
                .collect(),
        }
    }
}

fn stage_order() -> [CanonicalStageV1; STAGE_COUNT] {
    [
        CanonicalStageV1::ObjectiveValidated,
        CanonicalStageV1::UtilityEvaluated,
        CanonicalStageV1::NeuralSignalCollected,
        CanonicalStageV1::PromptPortfolioBuilt,
        CanonicalStageV1::IntuitionDecided,
        CanonicalStageV1::ContextCompiled,
        CanonicalStageV1::EvaluationAdmitted,
    ]
}

const fn stage_index(stage: CanonicalStageV1) -> usize {
    match stage {
        CanonicalStageV1::ObjectiveValidated => 0,
        CanonicalStageV1::UtilityEvaluated => 1,
        CanonicalStageV1::NeuralSignalCollected => 2,
        CanonicalStageV1::PromptPortfolioBuilt => 3,
        CanonicalStageV1::IntuitionDecided => 4,
        CanonicalStageV1::ContextCompiled => 5,
        CanonicalStageV1::EvaluationAdmitted => 6,
    }
}

fn wall_clock_ms() -> Option<u64> {
    let value = SystemTime::now().duration_since(UNIX_EPOCH).ok()?;
    u64::try_from(value.as_millis()).ok()
}

const fn nonzero(value: u64) -> Option<u64> {
    if value == 0 { None } else { Some(value) }
}

fn ratio_ppm(value: u64, total: u64) -> u32 {
    if total == 0 {
        return 0;
    }
    let scaled = u128::from(value).saturating_mul(u128::from(1_000_000_u64)) / u128::from(total);
    u32::try_from(scaled).unwrap_or(u32::MAX)
}

#[cfg(test)]
#[path = "intelligence_observability_metrics_tests.rs"]
mod tests;
