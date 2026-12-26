use super::*;
use crate::LearningArtifactOwnerServiceError;
use pretty_assertions::assert_eq;

#[test]
fn stage_histogram_reports_bounded_percentiles() {
    let metrics = ArtifactOwnerOperationalMetricsV1::default();
    metrics.record_stage(
        ArtifactOwnerStageV1::PayloadEncodeHash,
        Duration::from_micros(/*micros*/ 3),
    );
    metrics.record_stage(
        ArtifactOwnerStageV1::PayloadEncodeHash,
        Duration::from_micros(/*micros*/ 900),
    );
    let snapshot = metrics.snapshot(/*now*/ 10);
    let latency = snapshot.stage_latencies[ArtifactOwnerStageV1::PayloadEncodeHash.index()];
    assert_eq!(latency.samples, 2);
    assert_eq!(latency.maximum_micros, 900);
    assert!(latency.p50_upper_micros >= 3);
    assert!(latency.p99_upper_micros >= 900);
}

#[test]
fn pinned_and_erasure_bytes_are_not_reported_released_early() {
    let metrics = Arc::new(ArtifactOwnerOperationalMetricsV1::default());
    let lease = match metrics.track_pinned_bytes(/*bytes*/ 128) {
        Ok(lease) => lease,
        Err(error) => panic!("pin accounting failed: {error:?}"),
    };
    assert_eq!(metrics.reserve_erasure_bytes(/*bytes*/ 64), Ok(()));
    let snapshot = metrics.snapshot(/*now*/ 10);
    assert_eq!(snapshot.current_pinned_bytes, 128);
    assert_eq!(snapshot.peak_pinned_bytes, 128);
    assert_eq!(snapshot.pending_erasure_bytes, 64);
    assert_eq!(
        metrics.complete_erasure_bytes(/*bytes*/ 65),
        Err(ArtifactByteAccountingError::Underflow)
    );
    assert_eq!(lease.release(), Ok(()));
    assert_eq!(metrics.complete_erasure_bytes(/*bytes*/ 64), Ok(()));
    let snapshot = metrics.snapshot(/*now*/ 10);
    assert_eq!(snapshot.current_pinned_bytes, 0);
    assert_eq!(snapshot.pending_erasure_bytes, 0);
}

#[test]
fn operational_ages_answer_why_the_owner_is_blocked() {
    let metrics = ArtifactOwnerOperationalMetricsV1::default();
    metrics.mark_pending_attempt(/*started_at*/ 10);
    metrics.note_withdrawal_epoch_conflict(/*now*/ 12);
    metrics.begin_drain(/*started_at*/ 14);
    let snapshot = metrics.snapshot(/*now*/ 20);
    assert_eq!(snapshot.oldest_pending_attempt_age_seconds, Some(10));
    assert_eq!(snapshot.withdrawal_block_duration_seconds, Some(8));
    assert_eq!(snapshot.drain_duration_seconds, Some(6));
    assert_eq!(snapshot.withdrawal_epoch_conflicts, 1);
}

#[test]
fn service_errors_have_stable_actionable_classes() {
    assert_eq!(
        LearningArtifactOwnerServiceError::RequestMismatch.stable_code(),
        "identity_conflict"
    );
    assert_eq!(
        LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown.stable_code(),
        "persistence_unknown"
    );
    assert_eq!(
        LearningArtifactOwnerServiceError::ShuttingDown.stable_code(),
        "draining"
    );
}

#[test]
fn every_action_maps_to_one_bounded_stage() {
    use crate::ArtifactOwnerActionV1;

    for action in [
        ArtifactOwnerActionV1::Health,
        ArtifactOwnerActionV1::Ready,
        ArtifactOwnerActionV1::Status,
        ArtifactOwnerActionV1::Metrics,
        ArtifactOwnerActionV1::Publish,
        ArtifactOwnerActionV1::RecoverPublish,
        ArtifactOwnerActionV1::InstallWithdrawalFrontier,
        ArtifactOwnerActionV1::ReloadAuthz,
        ArtifactOwnerActionV1::Backup,
        ArtifactOwnerActionV1::Shutdown,
    ] {
        assert!(ArtifactOwnerStageV1::ALL.contains(&stage_for_artifact_owner_action(action)));
    }
}

#[test]
fn current_typed_failures_drive_actionable_counters() {
    use crate::ArtifactOwnerHostError;
    use crate::ArtifactStorageError;

    let metrics = ArtifactOwnerOperationalMetricsV1::default();
    let capacity = LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Capacity);
    assert_eq!(
        capacity.failure_class(),
        ArtifactOwnerFailureClassV1::Capacity
    );
    metrics.observe_failure(capacity.failure_class(), /*now*/ 20);
    let uncertain = LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Storage(
        ArtifactStorageError::Indeterminate,
    ));
    assert_eq!(
        uncertain.failure_class(),
        ArtifactOwnerFailureClassV1::PersistenceUnknown
    );
    metrics.observe_failure(uncertain.failure_class(), /*now*/ 20);
    let snapshot = metrics.snapshot(/*now*/ 20);
    assert_eq!(snapshot.capacity_rejections, 1);
    assert_eq!(snapshot.persistence_unknown_events, 1);
}

#[test]
fn clock_failures_keep_existing_diagnostic_classes_and_metric_semantics() {
    let metrics = ArtifactOwnerOperationalMetricsV1::default();
    let before = metrics.snapshot(/*now*/ 20);
    let unavailable = LearningArtifactOwnerServiceError::ClockUnavailable;
    assert_eq!(
        unavailable.failure_class(),
        ArtifactOwnerFailureClassV1::NotReady
    );
    assert_eq!(unavailable.stable_code(), "not_ready");
    metrics.observe_failure(unavailable.failure_class(), /*now*/ 20);
    assert_eq!(metrics.snapshot(/*now*/ 20), before);

    let regression = LearningArtifactOwnerServiceError::ClockRegression;
    assert_eq!(
        regression.failure_class(),
        LearningArtifactOwnerServiceError::NonMonotonicTime.failure_class()
    );
    assert_eq!(
        regression.failure_class(),
        ArtifactOwnerFailureClassV1::IdentityConflict
    );
    assert_eq!(regression.stable_code(), "identity_conflict");
    metrics.observe_failure(regression.failure_class(), /*now*/ 20);
    let mut expected = before;
    expected.identity_conflicts = 1;
    assert_eq!(metrics.snapshot(/*now*/ 20), expected);
}
