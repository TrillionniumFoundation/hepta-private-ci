use super::LatencyHistogramV1;
use crate::ArtifactOwnerStageV1;
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;

#[test]
fn saturated_sample_count_preserves_percentile_rank_boundaries() {
    for (first_bucket_samples, expected_percentiles) in [
        (9_223_372_036_854_775_807u64, (2, 4, 4)),
        (17_524_406_870_024_074_034u64, (1, 2, 4)),
        (18_262_276_632_972_456_098u64, (1, 1, 2)),
    ] {
        let histogram = LatencyHistogramV1::default();
        histogram.samples.store(u64::MAX, Ordering::Relaxed);
        histogram.total_micros.store(u64::MAX, Ordering::Relaxed);
        histogram.maximum_micros.store(/*val*/ 4, Ordering::Relaxed);
        histogram.buckets[0].store(first_bucket_samples, Ordering::Relaxed);
        histogram.buckets[1].store(/*val*/ 1, Ordering::Relaxed);
        histogram.buckets[2].store(
            u64::MAX
                .saturating_sub(first_bucket_samples)
                .saturating_sub(/*rhs*/ 1),
            Ordering::Relaxed,
        );

        let snapshot = histogram.snapshot(ArtifactOwnerStageV1::PayloadEncodeHash);
        assert_eq!(snapshot.samples, u64::MAX);
        assert_eq!(
            (
                snapshot.p50_upper_micros,
                snapshot.p95_upper_micros,
                snapshot.p99_upper_micros,
            ),
            expected_percentiles
        );
    }
}
