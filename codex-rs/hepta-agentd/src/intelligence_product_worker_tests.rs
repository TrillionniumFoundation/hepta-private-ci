use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn dropped_owner_result_retains_supervision_and_capacity() {
    let temp = authority_test_directory().expect("tempdir");
    let runner =
        fixture_runner(temp.path().join("authority.json"), authority_verifier()).expect("runner");
    let (started, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
    let worker = runner
        .spawn_owner_work_until(Instant::now() + Duration::from_millis(20), move || {
            started.send(()).expect("announce worker start");
            finish
                .recv_timeout(Duration::from_secs(5))
                .expect("test releases worker");
        })
        .expect("bounded admission");
    timeout(Duration::from_secs(5), ready)
        .await
        .expect("worker starts")
        .expect("start acknowledgement");
    drop(worker);
    timeout(Duration::from_secs(5), async {
        while runner.worker_telemetry().timed_out_active_workers == 0 {
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
    })
    .await
    .expect("independent watchdog observes timeout");
    let active = runner.worker_telemetry();
    assert_eq!(active.active_workers, 1);
    assert_eq!(active.timed_out_active_workers, 1);
    assert_eq!(active.request_timeouts, 1);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.send(()).expect("release worker");
    timeout(Duration::from_secs(5), async {
        while runner.worker_telemetry().active_workers != 0
            || runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS
        {
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
    })
    .await
    .expect("worker counters and actual permit settle");
    let finished = runner.worker_telemetry();
    assert_eq!(finished.active_workers, 0);
    assert_eq!(finished.timed_out_active_workers, 0);
    assert_eq!(finished.request_timeouts, 1);
    assert_eq!(finished.late_worker_completions, 1);
    assert_eq!(finished.permit_hold_observations, 1);
}

#[path = "intelligence_hard_timeout_tests.rs"]
mod hard_timeout;
