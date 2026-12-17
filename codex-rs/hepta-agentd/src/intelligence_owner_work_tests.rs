use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[tokio::test(flavor = "current_thread")]
async fn bounded_owner_work_keeps_event_loop_and_actual_capacity_after_timeout() {
    let temp = authority_test_directory().expect("tempdir");
    let runner = Arc::new(
        fixture_runner(temp.path().join("authority.json"), authority_verifier()).expect("runner"),
    );
    let (started, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
    let worker_runner = Arc::clone(&runner);
    let started_at = Instant::now();
    let deadline = started_at + Duration::from_secs(2);
    let task = tokio::spawn(async move {
        worker_runner
            .run_owner_work_until(deadline, move || {
                started
                    .send(())
                    .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
                finish
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|_| AgentdIntelligenceProductError::WorkerCrashed)?;
                Ok(())
            })
            .await
    });
    timeout(Duration::from_secs(3), ready)
        .await
        .expect("worker starts")
        .expect("start acknowledgement");
    tokio::time::sleep(Duration::from_millis(10)).await;
    assert!(
        started_at.elapsed() < Duration::from_secs(1),
        "current-thread timer must run during blocking work"
    );
    let outcome = timeout(Duration::from_secs(3), task)
        .await
        .expect("absolute cutoff returns")
        .expect("task joins");
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(runner.worker_telemetry().active_workers, 1);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).expect("release actual worker");
    timeout(Duration::from_secs(3), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("actual completion releases capacity");
    assert_eq!(runner.worker_telemetry().active_workers, 0);
    assert_eq!(runner.worker_telemetry().timed_out_active_workers, 0);
    assert_eq!(runner.worker_telemetry().request_timeouts, 1);
    assert_eq!(runner.worker_telemetry().late_worker_completions, 1);
}

#[tokio::test(flavor = "current_thread")]
async fn later_owner_stage_cannot_restart_the_first_absolute_window() {
    let temp = authority_test_directory().expect("tempdir");
    let runner =
        fixture_runner(temp.path().join("authority.json"), authority_verifier()).expect("runner");
    let deadline = Instant::now() + Duration::from_secs(1);
    let first = runner
        .run_owner_work_until(deadline, || Ok(7_u32))
        .await
        .expect("first stage completes");
    assert_eq!(first, 7);
    tokio::time::sleep_until(tokio::time::Instant::from_std(deadline)).await;
    let called = Arc::new(AtomicBool::new(false));
    let worker_called = Arc::clone(&called);
    let outcome = runner
        .run_owner_work_until(deadline, move || {
            worker_called.store(true, Ordering::Release);
            Ok(())
        })
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert!(!called.load(Ordering::Acquire));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    // No worker exists for an expired admission, so it is not an active-worker timeout.
    assert_eq!(runner.worker_telemetry().request_timeouts, 0);
    assert!(matches!(
        runner
            .run_owner_work_until(Instant::now() + Duration::from_secs(2), || {
                Err::<(), _>(AgentdIntelligenceProductError::CandidateSetMismatch)
            })
            .await,
        Err(AgentdIntelligenceProductError::CandidateSetMismatch),
    ));
}

#[tokio::test(flavor = "current_thread")]
async fn owner_reported_timeout_is_recorded_before_worker_completion() {
    let temp = authority_test_directory().expect("tempdir");
    let runner =
        fixture_runner(temp.path().join("authority.json"), authority_verifier()).expect("runner");
    let outcome = runner
        .run_owner_work_until(Instant::now() + Duration::from_secs(2), || {
            Err::<(), _>(AgentdIntelligenceProductError::TimedOut)
        })
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    let finished = runner.worker_telemetry();
    assert_eq!(finished.request_timeouts, 1);
    assert_eq!(finished.late_worker_completions, 1);
    assert_eq!(finished.active_workers, 0);
    assert_eq!(finished.timed_out_active_workers, 0);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}
