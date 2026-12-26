use super::*;
use pretty_assertions::assert_eq;

#[test]
fn request_and_watchdog_barrier_race_counts_once() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 4,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    let barrier = Arc::new(std::sync::Barrier::new(/*n*/ 3));

    let request_state = Arc::clone(&timeout_state);
    let request_barrier = Arc::clone(&barrier);
    let request = std::thread::spawn(move || {
        request_barrier.wait();
        request_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request)
    });

    let watchdog_state = Arc::clone(&timeout_state);
    let watchdog_barrier = Arc::clone(&barrier);
    let watchdog = std::thread::spawn(move || {
        watchdog_barrier.wait();
        watchdog_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog)
    });

    barrier.wait();
    let request_won = request.join().expect("request observer");
    let watchdog_won = watchdog.join().expect("watchdog observer");
    assert_ne!(request_won, watchdog_won);

    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.timed_out_active_workers, 1);
    drop(guard);
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 1);
}

#[test]
fn request_timeout_wins_race_and_counts_once() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 4,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    assert!(timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request));
    assert!(!timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.timed_out_active_workers, 1);
    drop(guard);
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 1);
}

#[test]
fn watchdog_timeout_wins_race_and_counts_once() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 4,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    assert!(timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog));
    assert!(!timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.timed_out_active_workers, 1);
    drop(guard);
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 1);
}

#[test]
fn worker_completion_wins_deadline_race_without_timeout() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 4,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    drop(guard);
    assert!(!timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.request_timeouts, 0);
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.late_worker_completions, 0);
}

#[test]
fn worker_timeout_is_visible_while_active_and_after_late_completion() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 4,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    assert!(timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request));
    assert_eq!(telemetry.snapshot().timed_out_active_workers, 1);
    drop(guard);
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.active_workers, 0);
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.peak_active_workers, 1);
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.late_worker_completions, 1);
    assert_eq!(snapshot.permit_hold_observations, 1);
}

#[test]
fn worker_finish_and_timeout_barrier_race_leaves_no_active_timeout() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let guard = telemetry.worker_started();
    let state = guard.timeout_state();
    let barrier = Arc::new(std::sync::Barrier::new(/*n*/ 3));
    let finish_barrier = Arc::clone(&barrier);
    let finish = std::thread::spawn(move || {
        finish_barrier.wait();
        drop(guard);
    });
    let observer_barrier = Arc::clone(&barrier);
    let observer_state = Arc::clone(&state);
    let observer = std::thread::spawn(move || {
        observer_barrier.wait();
        observer_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Request)
    });
    barrier.wait();
    finish.join().expect("worker finishes");
    let timed_out = observer.join().expect("timeout observer");
    assert!(state.is_finished());
    assert_eq!(state.is_timed_out(), timed_out);
    assert!(!state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.active_workers, 0);
    assert_eq!(snapshot.timed_out_active_workers, 0);
    assert_eq!(snapshot.request_timeouts, u64::from(timed_out));
    assert_eq!(snapshot.late_worker_completions, u64::from(timed_out));
    assert_eq!(snapshot.permit_hold_observations, 1);
}
