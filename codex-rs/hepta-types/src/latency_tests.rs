use super::*;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[test]
fn histogram_retains_failures_without_global_lock() {
    let histogram = PhaseLatencyHistogramV1::default();
    histogram.observe(Duration::from_micros(/*micros*/ 1), /*succeeded*/ true);
    histogram.observe(
        Duration::from_micros(/*micros*/ 7),
        /*succeeded*/ false,
    );
    let observation = histogram.snapshot();
    assert_eq!(observation.observations, 2);
    assert_eq!(observation.failures, 1);
    assert_eq!(observation.max_micros, 7);
    assert!(observation.p50_bound_micros >= 1);
    assert!(observation.p95_bound_micros >= 7);
    assert!(observation.p99_bound_micros >= 7);
}

#[test]
fn timed_owner_result_preserves_failure_and_value() {
    let histogram = PhaseLatencyHistogramV1::default();
    let success = histogram.time_value(|| 9_u64);
    assert_eq!(success, 9);
    let failure = histogram.time_result(|| Err::<(), &str>("fenced"));
    assert_eq!(failure, Err("fenced"));
    assert_eq!(histogram.snapshot().observations, 2);
    assert_eq!(histogram.snapshot().failures, 1);
}

#[test]
fn percentile_bounds_retain_rank_at_u64_maximum() {
    let observations = u64::MAX;
    let third = observations / 3;
    let hundredth = observations / 100;
    let cases = [
        ([third, third, observations - 2 * third], (3, 7, 7)),
        (
            [
                60 * hundredth,
                37 * hundredth,
                observations - 97 * hundredth,
            ],
            (1, 3, 7),
        ),
        (
            [97 * hundredth, observations - 98 * hundredth, hundredth],
            (1, 1, 3),
        ),
    ];
    for (bucket_counts, expected) in cases {
        let histogram = PhaseLatencyHistogramV1::default();
        histogram.count.store(observations, Ordering::Relaxed);
        for (bucket, count) in histogram.buckets.iter().zip(bucket_counts) {
            bucket.store(count, Ordering::Relaxed);
        }
        let snapshot = histogram.snapshot();
        assert_eq!(snapshot.observations, observations);
        assert_eq!(
            (
                snapshot.p50_bound_micros,
                snapshot.p95_bound_micros,
                snapshot.p99_bound_micros,
            ),
            expected
        );
    }
}
