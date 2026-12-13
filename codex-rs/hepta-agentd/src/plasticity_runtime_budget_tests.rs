use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn isolated_handle() -> PlasticityRuntimeHandleV1 {
    let (parameter_sender, _parameter_receiver) = mpsc::channel(1);
    let (topology_sender, _topology_receiver) = mpsc::channel(1);
    PlasticityRuntimeHandleV1 {
        parameter_sender,
        topology_sender,
        byte_budget: Arc::new(Semaphore::new(16)),
        work_budget: Arc::new(Semaphore::new(4)),
        limits: PlasticityRuntimeLimitsV1 {
            queue_capacity_per_kind: 1,
            maximum_inflight_accounted_bytes: 16,
            maximum_inflight_work_units: 4,
            default_queue_deadline_seconds: 30,
        },
        metrics: Arc::new(PlasticityRuntimeMetricsInnerV1::default()),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn aborted_waiter_keeps_budgets_and_process_lease_until_work_finishes() -> TestResult {
    let handle = isolated_handle();
    let permits = handle
        .acquire_budgets(
            /*bytes*/ 16,
            /*work*/ 4,
            Instant::now() + Duration::from_secs(5),
        )
        .await?;
    let root = tempfile::tempdir()?;
    let lock_path = root.path().join("writer.lock");
    let writer_lock = std::fs::OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&lock_path)?;
    writer_lock.try_lock()?;
    let observer = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&lock_path)?;
    let lifetime = RuntimeExecutionLifetimeV1 {
        cancellation: CancellationToken::new(),
        service_clock: RuntimeServiceClockV1::Fixture(Arc::new(|| Ok(50))),
        _process_writer_lock: Some(Arc::new(writer_lock)),
    };
    let (started, started_receiver) = oneshot::channel();
    let (release, release_receiver) = std::sync::mpsc::channel();
    let (finished, finished_receiver) = oneshot::channel();
    let waiter = tokio::spawn(run_reserved_blocking(permits, lifetime, move || {
        let _ = started.send(());
        let released = release_receiver
            .recv_timeout(Duration::from_secs(5))
            .is_ok();
        let _ = finished.send(released);
    }));
    tokio::time::timeout(Duration::from_secs(5), started_receiver).await??;
    waiter.abort();
    assert!(waiter.await.is_err_and(|error| error.is_cancelled()));
    assert_eq!(handle.byte_budget.available_permits(), 0);
    assert_eq!(handle.work_budget.available_permits(), 0);
    assert!(matches!(
        observer.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    release.send(())?;
    assert!(tokio::time::timeout(Duration::from_secs(5), finished_receiver).await??);
    tokio::time::timeout(Duration::from_secs(5), async {
        while handle.byte_budget.available_permits() != 16
            || handle.work_budget.available_permits() != 4
        {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    observer.try_lock()?;
    Ok(())
}

#[tokio::test]
async fn closed_second_budget_returns_the_first_reservation() -> TestResult {
    let handle = isolated_handle();
    handle.work_budget.close();
    let result = handle
        .acquire_budgets(
            /*bytes*/ 16,
            /*work*/ 4,
            Instant::now() + Duration::from_secs(5),
        )
        .await;
    assert!(matches!(result, Err(PlasticityRuntimeCallErrorV1::Closed)));
    assert_eq!(handle.byte_budget.available_permits(), 16);
    Ok(())
}

#[tokio::test]
async fn budget_rejections_do_not_reserve_resources_or_enqueue() -> TestResult {
    let handle = isolated_handle();
    let deadline = Instant::now() + Duration::from_secs(5);
    assert!(matches!(
        handle
            .acquire_budgets(/*bytes*/ 17, /*work*/ 1, deadline)
            .await,
        Err(PlasticityRuntimeCallErrorV1::RequestTooLarge)
    ));
    assert!(matches!(
        handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 5, deadline)
            .await,
        Err(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)
    ));
    assert_eq!(handle.byte_budget.available_permits(), 16);
    assert_eq!(handle.work_budget.available_permits(), 4);
    let metrics = handle.metrics();
    assert_eq!(metrics.byte_budget_rejected, 1);
    assert_eq!(metrics.work_budget_rejected, 1);
    assert_eq!(metrics.parameter_enqueued, 0);
    assert_eq!(metrics.topology_enqueued, 0);
    Ok(())
}

#[test]
fn runtime_queue_capacity_is_bounded() {
    for capacity in [1, MAX_PLASTICITY_RUNTIME_QUEUE] {
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: capacity,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_ok()
        );
    }
    for capacity in [0, MAX_PLASTICITY_RUNTIME_QUEUE + 1] {
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: capacity,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_err()
        );
    }
}
