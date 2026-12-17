use super::*;
use crate::intelligence_observability::AgentdIntelligenceWorkerTelemetryV1;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[test]
fn completion_disarms_and_joins_watchdog() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    let completion = WorkerCompletionV1::supervise(
        Instant::now() + Duration::from_secs(2),
        Arc::clone(&timeout_state),
    )
    .expect("watchdog");
    drop(completion);
    drop(guard);
    assert!(!timeout_state.is_timed_out());
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 0);
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 0);
}

#[test]
fn independent_watchdog_observes_detached_work() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    let completion = WorkerCompletionV1::supervise(
        Instant::now() + Duration::from_millis(10),
        Arc::clone(&timeout_state),
    )
    .expect("watchdog");
    let (release, wait) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || {
        let _guard = guard;
        let _completion = completion;
        let _ = wait.recv_timeout(Duration::from_secs(5));
    });
    let deadline = Instant::now() + Duration::from_secs(2);
    while !timeout_state.is_timed_out() && Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(1));
    }
    assert!(timeout_state.is_timed_out());
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.timed_out_active_workers, 1);
    assert_eq!(snapshot.active_workers, 1);
    let _ = release.send(());
    worker.join().expect("worker exited");
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 1);
}
