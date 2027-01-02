use std::sync::mpsc;
use std::time::Duration;

use super::*;

#[tokio::test]
async fn cancelled_wait_keeps_the_actual_shadow_worker_charged() {
    let executor = Arc::new(RetrievalExecutor::new());
    let (entered_tx, entered_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let running = Arc::clone(&executor);
    let task = tokio::spawn(async move {
        let request = running.begin(RetrievalWorkClass::Shadow);
        running
            .run(&request, RetrievalBlockingKind::Core, move |control| {
                entered_tx.send(()).unwrap();
                release_rx.recv_timeout(Duration::from_secs(5)).unwrap();
                control.checkpoint().map_err(|error| error.to_string())
            })
            .await
    });
    tokio::task::spawn_blocking(move || entered_rx.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    task.abort();
    let _ = task.await;
    assert_eq!(executor.shadow.available_permits(), 0);
    let request = executor.begin(RetrievalWorkClass::Shadow);
    assert!(
        executor
            .run(&request, RetrievalBlockingKind::Core, |_| Ok(()))
            .await
            .is_err()
    );
    // The delivery lane is independent of a blocked shadow worker.
    let delivery = executor.begin(RetrievalWorkClass::Delivery);
    assert_eq!(
        executor
            .run(&delivery, RetrievalBlockingKind::Core, |_| Ok(17))
            .await
            .unwrap(),
        17
    );
    release_tx.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(5), async {
        loop {
            if executor.shadow.available_permits() == 1 {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
}

#[tokio::test]
async fn timeout_cannot_return_late_success_or_extend_the_request_budget() {
    let executor = RetrievalExecutor::new();
    let request = executor.begin(RetrievalWorkClass::Shadow);
    let result = executor
        .run(&request, RetrievalBlockingKind::Core, |control| {
            loop {
                match control.checkpoint() {
                    Ok(()) => std::thread::sleep(Duration::from_millis(1)),
                    Err(error) => return Err::<(), String>(error.to_string()),
                }
            }
        })
        .await;
    assert!(result.is_err());
    assert!(
        executor
            .run(&request, RetrievalBlockingKind::Core, |_| Ok(()))
            .await
            .is_err()
    );
}

#[tokio::test]
async fn cancelled_shadow_preserves_baseline_delivery() {
    let executor = RetrievalExecutor::new();
    let delivery = executor.begin(RetrievalWorkClass::Delivery);
    let shadow = executor.begin_shadow(&delivery);
    shadow.control.cancel();
    assert!(executor.run_async(&shadow, async { 1 }).await.is_err());
    assert_eq!(
        executor
            .run(&delivery, RetrievalBlockingKind::Core, |_| Ok(2))
            .await
            .unwrap(),
        2
    );
    assert_eq!(executor.run_async(&delivery, async { 3 }).await.unwrap(), 3);
}

#[tokio::test]
async fn shadow_cannot_renew_an_expired_parent_deadline() {
    let executor = RetrievalExecutor::new();
    let mut parent = executor.begin(RetrievalWorkClass::Delivery);
    parent.deadline = Instant::now();
    let child = executor.begin_shadow(&parent);
    assert!(child.deadline <= parent.deadline);
    assert!(executor.run_async(&child, async { 1 }).await.is_err());
}

#[tokio::test]
async fn async_timeout_retains_capacity_until_owner_exits() {
    let executor = RetrievalExecutor::new();
    let request = executor.begin(RetrievalWorkClass::Shadow);
    let (release_tx, release_rx) = tokio::sync::oneshot::channel::<()>();
    assert!(
        executor
            .run_async(&request, async move {
                let _ = release_rx.await;
                17
            })
            .await
            .is_err()
    );
    assert_eq!(executor.shadow.available_permits(), 0);
    let other = executor.begin(RetrievalWorkClass::Shadow);
    assert!(executor.run_async(&other, async { 18 }).await.is_err());
    let delivery = executor.begin(RetrievalWorkClass::Delivery);
    assert_eq!(
        executor.run_async(&delivery, async { 19 }).await.unwrap(),
        19
    );
    release_tx.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(5), async {
        while executor.shadow.available_permits() != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert!(executor.run_async(&request, async { 20 }).await.is_err());
}

#[tokio::test]
async fn cancelled_async_wait_keeps_the_owner_operation_charged() {
    let executor = Arc::new(RetrievalExecutor::new());
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = tokio::sync::oneshot::channel::<()>();
    let running = Arc::clone(&executor);
    let waiter = tokio::spawn(async move {
        let request = running.begin(RetrievalWorkClass::Delivery);
        running
            .run_async(&request, async move {
                let _ = entered_tx.send(());
                let _ = release_rx.await;
                1
            })
            .await
    });
    entered_rx.await.unwrap();
    waiter.abort();
    let _ = waiter.await;
    assert_eq!(executor.delivery.available_permits(), 1);
    release_tx.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(5), async {
        while executor.delivery.available_permits() != 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
}

#[test]
fn actual_worker_exit_and_abandonment_are_monotonic_observations() {
    let activity = Arc::new(WorkerActivity {
        id: 1,
        class: RetrievalWorkClass::Delivery,
        started: Instant::now(),
        state: AtomicU8::new(0),
    });
    let exit = WorkerExit(Arc::clone(&activity));
    let control = RecallWorkControlV1::bounded(Instant::now() + Duration::from_secs(1), 10);
    drop(CancelOnDrop {
        control,
        activity: Arc::clone(&activity),
        armed: true,
    });
    assert_eq!(activity.state.load(Ordering::Acquire), 1);
    drop(exit);
    assert_eq!(activity.state.load(Ordering::Acquire), 2);
    let control = RecallWorkControlV1::bounded(Instant::now() + Duration::from_secs(1), 10);
    drop(CancelOnDrop {
        control,
        activity: Arc::clone(&activity),
        armed: true,
    });
    assert_eq!(activity.state.load(Ordering::Acquire), 2);
}

#[tokio::test]
async fn abandoned_auxiliary_worker_retains_its_pool_but_not_all_delivery_slots() {
    let executor = Arc::new(RetrievalExecutor::new());
    for kind in [RetrievalBlockingKind::Ranker, RetrievalBlockingKind::Ledger] {
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let running = Arc::clone(&executor);
        let waiter = tokio::spawn(async move {
            let request = running.begin(RetrievalWorkClass::Delivery);
            running
                .run(&request, kind, move |_| {
                    let _ = entered_tx.send(());
                    release_rx
                        .recv_timeout(Duration::from_secs(5))
                        .map_err(|error| error.to_string())?;
                    Ok(1)
                })
                .await
        });
        entered_rx.await.unwrap();
        waiter.abort();
        let _ = waiter.await;
        let other = executor.begin(RetrievalWorkClass::Delivery);
        assert!(executor.run(&other, kind, |_| Ok(2)).await.is_err());
        assert_eq!(
            executor
                .run(&other, RetrievalBlockingKind::Core, |_| Ok(3))
                .await
                .unwrap(),
            3
        );
        release_tx.send(()).unwrap();
        tokio::time::timeout(Duration::from_secs(5), async {
            while executor.delivery.available_permits() != 2 {
                tokio::task::yield_now().await;
            }
        })
        .await
        .unwrap();
        let fresh = executor.begin(RetrievalWorkClass::Delivery);
        assert_eq!(executor.run(&fresh, kind, |_| Ok(4)).await.unwrap(), 4);
    }
}

#[tokio::test]
async fn original_caller_deadline_cannot_be_renewed_by_delivery_or_shadow() {
    let executor = RetrievalExecutor::new();
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        Instant::now() - Duration::from_millis(1),
        tokio_util::sync::CancellationToken::new(),
    );
    let request = executor.begin_with_execution(RetrievalWorkClass::Delivery, &execution);
    let shadow = executor.begin_shadow(&request);
    assert!(request.deadline() <= execution.deadline());
    assert!(shadow.deadline() <= request.deadline());
    assert!(
        executor
            .run(&request, RetrievalBlockingKind::Ledger, |_| Ok(1))
            .await
            .is_err()
    );
    assert!(executor.run_async(&shadow, async { 2 }).await.is_err());
    assert_eq!(executor.delivery.available_permits(), 2);
    assert_eq!(executor.shadow.available_permits(), 1);
    assert_eq!(executor.ledger.available_permits(), 1);
}

#[tokio::test]
async fn original_caller_cancel_keeps_started_ledger_worker_and_capacity_until_exit() {
    let executor = Arc::new(RetrievalExecutor::new());
    let cancellation = tokio_util::sync::CancellationToken::new();
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        Instant::now() + Duration::from_secs(5),
        cancellation.clone(),
    );
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let running = Arc::clone(&executor);
    let waiter = tokio::spawn(async move {
        let request = running.begin_with_execution(RetrievalWorkClass::Delivery, &execution);
        running
            .run(&request, RetrievalBlockingKind::Ledger, move |_| {
                let _ = entered_tx.send(());
                release_rx
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|error| error.to_string())?;
                Ok(17)
            })
            .await
    });
    entered_rx.await.unwrap();
    cancellation.cancel();
    assert!(
        tokio::time::timeout(Duration::from_secs(5), waiter)
            .await
            .unwrap()
            .unwrap()
            .is_err()
    );
    assert_eq!(executor.ledger.available_permits(), 0);
    assert_eq!(executor.delivery.available_permits(), 1);
    let independent = executor.begin(RetrievalWorkClass::Delivery);
    assert!(
        executor
            .run(&independent, RetrievalBlockingKind::Ledger, |_| Ok(18))
            .await
            .is_err()
    );
    assert_eq!(
        executor
            .run(&independent, RetrievalBlockingKind::Core, |_| Ok(19))
            .await
            .unwrap(),
        19
    );
    release_tx.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(5), async {
        while executor.delivery.available_permits() != 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert_eq!(executor.ledger.available_permits(), 1);
}

#[tokio::test]
async fn original_caller_cancel_keeps_async_owner_alive_until_original_completion() {
    let executor = Arc::new(RetrievalExecutor::new());
    let cancellation = tokio_util::sync::CancellationToken::new();
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        Instant::now() + Duration::from_secs(5),
        cancellation.clone(),
    );
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = tokio::sync::oneshot::channel();
    let running = Arc::clone(&executor);
    let waiter = tokio::spawn(async move {
        let request = running.begin_with_execution(RetrievalWorkClass::Delivery, &execution);
        running
            .run_async(&request, async move {
                let _ = entered_tx.send(());
                release_rx.await.unwrap();
                23
            })
            .await
    });
    entered_rx.await.unwrap();
    cancellation.cancel();
    assert!(
        tokio::time::timeout(Duration::from_secs(5), waiter)
            .await
            .unwrap()
            .unwrap()
            .is_err()
    );
    assert_eq!(executor.delivery.available_permits(), 1);
    release_tx.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(5), async {
        while executor.delivery.available_permits() != 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
}

#[tokio::test]
async fn owner_guard_observes_original_permits_released_after_actual_worker_exit() {
    struct OwnerExit {
        executor: Arc<RetrievalExecutor>,
        completed: Option<tokio::sync::oneshot::Sender<(usize, usize)>>,
    }
    impl Drop for OwnerExit {
        fn drop(&mut self) {
            if let Some(completed) = self.completed.take() {
                let _ = completed.send((
                    self.executor.delivery.available_permits(),
                    self.executor.ledger.available_permits(),
                ));
            }
        }
    }

    let executor = Arc::new(RetrievalExecutor::new());
    let (completed, observed) = tokio::sync::oneshot::channel();
    let guard = OwnerExit {
        executor: Arc::clone(&executor),
        completed: Some(completed),
    };
    let request = executor.begin(RetrievalWorkClass::Delivery);
    assert_eq!(
        executor
            .run_with_owner_guard(&request, RetrievalBlockingKind::Ledger, guard, |_| Ok(17))
            .await
            .unwrap(),
        17,
    );
    assert_eq!(observed.await.unwrap(), (2, 1));
}
