use super::*;
use pretty_assertions::assert_eq;

#[test]
fn snapshot_distinguishes_held_unknown_from_terminal_missing_usage() {
    let metrics = NativeMetrics::default();
    let request = "metrics-test";
    let before = metrics.snapshot(100);
    metrics.record(request, false, false, 100);
    let unknown = metrics.snapshot(101);
    assert_eq!(
        unknown.indeterminate_current,
        before.indeterminate_current + 1
    );
    metrics.record(request, true, false, 102);
    let terminal = metrics.snapshot(102);
    assert_eq!(terminal.indeterminate_current, before.indeterminate_current);
    assert!(terminal.missing_usage_current >= before.missing_usage_current + 1);
    metrics.record(request, true, true, 103);
    assert_eq!(metrics.snapshot(104).missing_usage_current, 0);
}

#[test]
fn bounded_tracking_reports_saturation_and_never_grows_past_its_limit() {
    let metrics = NativeMetrics::default();
    for index in 0..MAX_TRACKED_REQUESTS {
        metrics.record(&format!("request.{index}"), false, false, 100);
    }
    metrics.record("overflow", false, false, 200);
    let saturated = metrics.snapshot(201);
    assert_eq!(saturated.indeterminate_current, MAX_TRACKED_REQUESTS);
    assert_eq!(saturated.dropped_request_observations, 1);
    assert_eq!(saturated.oldest_indeterminate_age_ms, Some(101));
    metrics.record("request.0", true, true, 202);
    metrics.record("overflow", false, false, 203);
    let recovered = metrics.snapshot(204);
    assert_eq!(recovered.indeterminate_current, MAX_TRACKED_REQUESTS);
    assert_eq!(recovered.dropped_request_observations, 1);
    metrics.record(
        &"x".repeat(MAX_TRACKED_REQUEST_ID_BYTES + 1),
        false,
        false,
        205,
    );
    assert_eq!(metrics.snapshot(206).dropped_request_observations, 2);
}

#[test]
fn diagnostic_counters_saturate_without_changing_control_state() {
    let counter = AtomicU64::new(u64::MAX);
    increment(&counter);
    assert_eq!(counter.load(Ordering::Relaxed), u64::MAX);
    assert_eq!(
        NativeMetrics::default().snapshot(0),
        NativeMetricsSnapshot::default()
    );
}
