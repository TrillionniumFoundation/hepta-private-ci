//! Advisory snapshots; independently sampled counters are not an authority cut.

use codex_hepta_intelligence::CanonicalStageV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceStageTelemetrySnapshotV1 {
    pub stage: CanonicalStageV1,
    pub latency_observations: u64,
    pub latency_total_micros: u64,
    pub latency_max_micros: u64,
    pub rejected: u64,
    pub unavailable: u64,
    pub timed_out: u64,
    pub quarantined: u64,
    pub indeterminate: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligenceTelemetrySnapshotV1 {
    pub provider_configured: bool,
    pub active_workers: u64,
    pub peak_active_workers: u64,
    pub timed_out_active_workers: u64,
    pub worker_slots: u64,
    pub busy_rejections: u64,
    pub request_timeouts: u64,
    pub late_worker_completions: u64,
    pub hard_timeout_trips: u64,
    pub worker_crashes: u64,
    pub queue_wait_observations: u64,
    pub queue_wait_total_micros: u64,
    pub queue_wait_max_micros: u64,
    pub permit_hold_observations: u64,
    pub permit_hold_total_micros: u64,
    pub permit_hold_max_micros: u64,
    pub run_identity_rejections: u64,
    pub currentness_rejections: u64,
    pub canonical_rejections: u64,
    pub ready_runs: u64,
    pub abstained_runs: u64,
    pub slow_path_runs: u64,
    pub ready_ratio_ppm: u32,
    pub abstained_ratio_ppm: u32,
    pub slow_path_ratio_ppm: u32,
    pub candidate_count_observations: u64,
    pub candidate_count_total: u64,
    pub candidate_count_max: u64,
    pub last_authority_epoch: u64,
    pub authority_manifest_reads: u64,
    pub authority_manifest_observed_at_ms: Option<u64>,
    pub authority_snapshot_age_ms: Option<u64>,
    pub manifest_verification_observations: u64,
    pub manifest_verification_total_micros: u64,
    pub manifest_verification_max_micros: u64,
    pub tracked_run_dwell: u64,
    pub run_dwell_evictions: u64,
    pub stages: Vec<AgentdIntelligenceStageTelemetrySnapshotV1>,
}
