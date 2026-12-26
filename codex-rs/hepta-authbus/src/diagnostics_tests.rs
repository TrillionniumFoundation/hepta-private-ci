use std::time::Duration;

use pretty_assertions::assert_eq;

use super::LatencyDistribution;

#[test]
fn histogram_reports_bounds_and_no_fabricated_overflow() {
    let mut latency = LatencyDistribution::default();
    assert_eq!(
        latency.percentile_upper_bound_micros(/*percentile*/ 50),
        None
    );
    for micros in [1, 2, 100, 1_001, 70_000_000] {
        latency.observe(Duration::from_micros(micros));
    }
    assert_eq!(
        latency.percentile_upper_bound_micros(/*percentile*/ 50),
        Some(100)
    );
    assert_eq!(
        latency.percentile_upper_bound_micros(/*percentile*/ 95),
        None
    );
    assert_eq!(latency.samples, 5);
    assert_eq!(latency.buckets.iter().sum::<u64>(), 5);
}
