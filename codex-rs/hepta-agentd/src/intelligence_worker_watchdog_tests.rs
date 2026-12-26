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
        HardExitPolicyV1::ObserveOnly,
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
        HardExitPolicyV1::ObserveOnly,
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

#[test]
fn completion_between_timeout_and_final_decision_disarms_hard_timeout() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    let completed = Arc::new((Mutex::new(false), Condvar::new()));
    let observer_state = Arc::clone(&completed);
    let (timed_out, timeout_observed) = std::sync::mpsc::channel();
    let (resume, resume_observer) = std::sync::mpsc::channel();
    let observer = std::thread::spawn(move || {
        assert!(!wait_until_complete(&observer_state, Instant::now()));
        timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog);
        timed_out.send(()).expect("publish elapsed hard wait");
        resume_observer
            .recv_timeout(Duration::from_secs(2))
            .expect("resume final decision after actual completion");
        on_incomplete_hard_timeout(&observer_state, || {
            timeout_state.record_hard_timeout_trip();
        });
    });
    let completion = WorkerCompletionV1 {
        completed: Arc::clone(&completed),
        observer: Some(observer),
    };
    timeout_observed
        .recv_timeout(Duration::from_secs(2))
        .expect("observer reached elapsed wait");
    let completing_worker = std::thread::spawn(move || drop(completion));

    // The real completion Drop publishes and notifies before joining the
    // observer. Wait on its actual Condvar, then release the final decision.
    assert!(wait_until_complete(
        &completed,
        Instant::now() + Duration::from_secs(2)
    ));
    resume.send(()).expect("release observer");
    completing_worker
        .join()
        .expect("completion joined observer");
    drop(guard);
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.hard_timeout_trips, 0);
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.late_worker_completions, 1);
    assert_eq!(snapshot.active_workers, 0);
}

#[test]
fn hard_timeout_decision_serializes_with_actual_completion_drop() {
    let telemetry = Arc::new(AgentdIntelligenceWorkerTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let guard = telemetry.worker_started();
    let timeout_state = guard.timeout_state();
    let completed = Arc::new((Mutex::new(false), Condvar::new()));
    let observer_state = Arc::clone(&completed);
    let (entered, decision_entered) = std::sync::mpsc::channel();
    let (release, release_decision) = std::sync::mpsc::channel();
    let observer = std::thread::spawn(move || {
        assert!(!wait_until_complete(&observer_state, Instant::now()));
        timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog);
        on_incomplete_hard_timeout(&observer_state, || {
            timeout_state.record_hard_timeout_trip();
            entered.send(()).expect("entered fatal action");
            // The process action never returns in production. This bounded
            // probe keeps that same decision lock held while completion races.
            release_decision
                .recv_timeout(Duration::from_secs(2))
                .expect("release decision probe");
        });
    });
    let completion = WorkerCompletionV1 {
        completed: Arc::clone(&completed),
        observer: Some(observer),
    };
    decision_entered
        .recv_timeout(Duration::from_secs(2))
        .expect("observer entered decision");
    let (attempted, completion_attempted) = std::sync::mpsc::channel();
    let (finished, completion_finished) = std::sync::mpsc::channel();
    let completing_worker = std::thread::spawn(move || {
        attempted.send(()).expect("completion attempted");
        drop(completion);
        finished.send(()).expect("completion returned");
    });
    completion_attempted
        .recv_timeout(Duration::from_secs(2))
        .expect("worker attempting completion");
    assert!(matches!(
        completed.0.try_lock(),
        Err(std::sync::TryLockError::WouldBlock)
    ));
    assert!(matches!(
        completion_finished.try_recv(),
        Err(std::sync::mpsc::TryRecvError::Empty)
    ));
    release.send(()).expect("release decision probe");
    completion_finished
        .recv_timeout(Duration::from_secs(2))
        .expect("completion returned after decision released lock");
    completing_worker
        .join()
        .expect("completion joined observer");
    drop(guard);
    assert!(*completed.0.lock().expect("completed state"));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.hard_timeout_trips, 1);
    assert_eq!(snapshot.request_timeouts, 1);
    assert_eq!(snapshot.late_worker_completions, 1);
    assert_eq!(snapshot.active_workers, 0);
}
