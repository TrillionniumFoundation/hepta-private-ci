use pretty_assertions::assert_eq;
use std::time::Duration;

use super::*;

#[test]
fn histogram_quantiles_are_bounded_and_monotone() {
    let histogram = Histogram::new();
    for nanos in [1_u64, 2, 3, 8, 13, 21, 34, 55, 89, 144] {
        histogram.record(Duration::from_nanos(nanos));
    }
    let snapshot = histogram.snapshot();
    assert_eq!(snapshot.count, 10);
    assert!(snapshot.p50_upper_bound_nanos <= snapshot.p95_upper_bound_nanos);
    assert!(snapshot.p95_upper_bound_nanos <= snapshot.p99_upper_bound_nanos);
    assert!(snapshot.max_nanos >= 144);
}

#[tokio::test]
async fn guard_records_wait_and_hold_for_each_class() {
    let mutex = InstrumentedMutex::new(/*value*/ 0_u64);
    {
        let mut guard = mutex.lock(SupervisorLockClass::Mutation).await;
        *guard += 1;
        tokio::time::sleep(Duration::from_millis(1)).await;
    }
    let snapshot = mutex.snapshot();
    assert_eq!(snapshot.mutation.wait.count, 1);
    assert_eq!(snapshot.mutation.hold.count, 1);
    assert!(snapshot.mutation.hold.max_nanos > 0);
}
