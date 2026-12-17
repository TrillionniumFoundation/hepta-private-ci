use super::*;
use pretty_assertions::assert_eq;

#[test]
fn stage_failure_classes_remain_separate() {
    let telemetry = AgentdIntelligenceTelemetryV1::new(/*worker_slots*/ 4);
    telemetry.record_stage_latency(
        CanonicalStageV1::UtilityEvaluated,
        /*elapsed_micros*/ 17,
    );
    for class in [
        CanonicalPortFailureClassV1::Rejected,
        CanonicalPortFailureClassV1::Unavailable,
        CanonicalPortFailureClassV1::TimedOut,
        CanonicalPortFailureClassV1::Quarantined,
        CanonicalPortFailureClassV1::Indeterminate,
    ] {
        telemetry.record_stage_failure(CanonicalStageV1::UtilityEvaluated, class);
    }
    let snapshot = telemetry.snapshot_at(/*observed_at_ms*/ 1);
    let stage = &snapshot.stages[1];
    assert_eq!(stage.latency_observations, 1);
    assert_eq!(stage.latency_total_micros, 17);
    assert_eq!(stage.rejected, 1);
    assert_eq!(stage.unavailable, 1);
    assert_eq!(stage.timed_out, 1);
    assert_eq!(stage.quarantined, 1);
    assert_eq!(stage.indeterminate, 1);
    assert_eq!(snapshot.stages[0].latency_observations, 0);
}

#[test]
fn ratios_candidate_counts_and_manifest_age_are_bounded() {
    let telemetry = AgentdIntelligenceTelemetryV1::new(/*worker_slots*/ 4);
    assert_eq!(
        telemetry.snapshot_at(/*observed_at_ms*/ 1).ready_ratio_ppm,
        0
    );
    telemetry.record_ready();
    telemetry.record_abstained();
    telemetry.record_slow_path();
    telemetry.record_candidate_count(/*count*/ 3);
    telemetry.record_candidate_count(/*count*/ 7);
    telemetry.record_authority_manifest(
        /*authority_epoch*/ 9, /*observed_at_ms*/ 100, /*verification_micros*/ 17,
    );
    let snapshot = telemetry.snapshot_at(/*observed_at_ms*/ 125);
    assert_eq!(snapshot.ready_ratio_ppm, 333_333);
    assert_eq!(snapshot.abstained_ratio_ppm, 333_333);
    assert_eq!(snapshot.slow_path_ratio_ppm, 333_333);
    assert_eq!(snapshot.candidate_count_observations, 2);
    assert_eq!(snapshot.candidate_count_total, 10);
    assert_eq!(snapshot.candidate_count_max, 7);
    assert_eq!(snapshot.authority_snapshot_age_ms, Some(25));
    assert_eq!(snapshot.manifest_verification_total_micros, 17);
    assert_eq!(snapshot.authority_manifest_reads, 1);
}

#[test]
fn aggregate_and_worker_snapshots_share_lifecycle_hard_timeout_and_queue_counters() {
    let telemetry = AgentdIntelligenceTelemetryV1::new(/*worker_slots*/ 1);
    let guard = telemetry.worker.worker_started();
    let timeout = guard.timeout_state();
    telemetry.worker.record_queue_wait(/*elapsed_micros*/ 19);
    timeout.record_hard_timeout_trip();
    assert_eq!(telemetry.worker.snapshot().hard_timeout_trips, 1);
    let snapshot = telemetry.snapshot_at(/*observed_at_ms*/ 1);
    assert_eq!(snapshot.active_workers, 1);
    assert_eq!(snapshot.hard_timeout_trips, 1);
    assert_eq!(snapshot.queue_wait_observations, 1);
    assert_eq!(snapshot.queue_wait_total_micros, 19);
    assert_eq!(snapshot.queue_wait_max_micros, 19);
    drop(guard);
    assert_eq!(telemetry.snapshot().active_workers, 0);
    assert_eq!(telemetry.snapshot().permit_hold_observations, 1);
}

#[test]
fn canonical_rejection_does_not_double_count_a_port_failure() {
    use codex_hepta_intelligence::CanonicalIntelligenceError;
    let telemetry = AgentdIntelligenceTelemetryV1::new(/*worker_slots*/ 1);
    telemetry.record_stage_failure(
        CanonicalStageV1::UtilityEvaluated,
        CanonicalPortFailureClassV1::Rejected,
    );
    telemetry.record_canonical_error(&CanonicalIntelligenceError::PortFailure {
        stage: CanonicalStageV1::UtilityEvaluated,
        class: CanonicalPortFailureClassV1::Rejected,
        evidence_digest: codex_hepta_types::Digest32::of_bytes(b"failure"),
    });
    telemetry.record_canonical_error(&CanonicalIntelligenceError::ContinuationDeadline(
        CanonicalStageV1::ContextCompiled,
    ));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.canonical_rejections, 2);
    assert_eq!(snapshot.stages[1].rejected, 1);
    assert_eq!(snapshot.stages[5].timed_out, 1);
}
