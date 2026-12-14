use super::*;

use pretty_assertions::assert_eq;

#[test]
fn rolling_timing_window_retains_only_recent_completed_operations() {
    let mut window = TimingWindow(VecDeque::new());
    let abandoned = TimingSample {
        queue_wait: Duration::MAX,
        end_to_end: Duration::MAX,
        succeeded: false,
    };
    window.record(abandoned);
    for index in 1..=MAX_TIMING_SAMPLES as u64 {
        window.record(TimingSample {
            queue_wait: Duration::from_micros(index),
            end_to_end: Duration::from_micros(index * 2),
            succeeded: index.is_multiple_of(/*rhs*/ 2),
        });
    }
    let summary = summarize_timings(window.0);
    assert_eq!(summary.sample_count, 512);
    assert_eq!(summary.successful_operations, 256);
    assert_eq!(summary.failed_operations, 256);
    assert_eq!(
        summary.queue_wait,
        CompactEngineLatencySummaryV1 {
            p50_micros: 256,
            p95_micros: 487,
            p99_micros: 507,
            maximum_micros: 512,
        }
    );
    assert_eq!(summary.end_to_end.maximum_micros, 1024);
}
