use pretty_assertions::assert_eq;

use super::*;

#[test]
fn nearest_rank_percentiles_and_window_are_bounded() {
    let mut window = LatencyWindow::default();
    assert_eq!(window.summary(), NativeLatencySummary::default());
    for value in 1..=512 {
        window.observe(Duration::from_micros(value));
    }
    assert_eq!(
        window.summary(),
        NativeLatencySummary {
            observed: 512,
            samples: 256,
            p50_micros: 384,
            p95_micros: 500,
            p99_micros: 510,
            maximum_micros: 512,
        }
    );
}
