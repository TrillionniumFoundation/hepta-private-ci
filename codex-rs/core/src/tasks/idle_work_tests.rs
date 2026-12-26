use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn deferred_idle_contributors_wait_for_fence_and_preserve_registration_order() {
    let queue = DeferredIdleWork::default();
    let (fence_tx, fence_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let (started_tx, mut started_rx) = oneshot::channel();
    let (second_tx, mut second_rx) = oneshot::channel();
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(async { fence_rx.await.expect("terminalizer should finish") }),
            async move {
                started_tx.send(()).expect("first observer");
                release_rx.await.expect("first dispatch should settle");
            },
            std::future::pending(),
        )
        .expect("first contributor");
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(async {}),
            async move {
                second_tx.send(()).expect("second observer");
            },
            std::future::pending(),
        )
        .expect("second contributor");
    tokio::task::yield_now().await;
    assert_eq!(
        started_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );
    assert_eq!(
        second_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );
    fence_tx.send(()).expect("release exact fence");
    started_rx.await.expect("first contributor should start");
    assert_eq!(
        second_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );
    release_tx.send(()).expect("settle first dispatch");
    second_rx.await.expect("second contributor should run");
}

#[tokio::test]
async fn deferred_idle_work_rejects_capacity_overflow() {
    let queue = DeferredIdleWork::default();
    for _ in 0..32 {
        queue
            .defer(
                IdleWorkPriority::QueuedInput,
                Box::pin(std::future::pending()),
                async {},
                std::future::pending(),
            )
            .expect("bounded pending contributor");
    }
    assert!(
        queue
            .defer(
                IdleWorkPriority::AutomaticContinuation,
                Box::pin(async {}),
                async {},
                std::future::pending()
            )
            .is_err()
    );
}

#[tokio::test]
async fn later_queued_input_precedes_automatic_work_observing_the_same_fence() {
    let queue = DeferredIdleWork::default();
    let (fence_tx, fence_rx) = oneshot::channel();
    let fence = async move { fence_rx.await.expect("terminalizer should finish") }
        .boxed()
        .shared();
    let order = Arc::new(Mutex::new(Vec::new()));
    let (queued_tx, queued_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let (finished_tx, finished_rx) = oneshot::channel();
    let automatic_order = Arc::clone(&order);
    queue
        .defer(
            IdleWorkPriority::AutomaticContinuation,
            Box::pin(fence.clone()),
            async move { automatic_order.lock().unwrap().push("automatic-1") },
            std::future::pending(),
        )
        .expect("an older notification registers automatic work first");
    let queued_order = Arc::clone(&order);
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(fence.clone()),
            async move {
                queued_order.lock().unwrap().push("queued-1");
                queued_tx.send(()).expect("queued observer");
                release_rx.await.expect("queued admission should settle");
            },
            std::future::pending(),
        )
        .expect("the terminalizer registers queued input later");
    let automatic_order = Arc::clone(&order);
    queue
        .defer(
            IdleWorkPriority::AutomaticContinuation,
            Box::pin(fence.clone()),
            async move {
                automatic_order.lock().unwrap().push("automatic-2");
                finished_tx.send(()).expect("automatic observer");
            },
            std::future::pending(),
        )
        .expect("automatic registration order is retained");
    let queued_order = Arc::clone(&order);
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(fence),
            async move { queued_order.lock().unwrap().push("queued-2") },
            std::future::pending(),
        )
        .expect("queued registration order is retained");

    fence_tx.send(()).expect("all idle callbacks have returned");
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), queued_rx)
        .await
        .expect("queue must not wait for earlier automatic work")
        .expect("queue should start");
    assert_eq!(*order.lock().unwrap(), vec!["queued-1"]);
    release_tx.send(()).expect("settle queued admission");
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), finished_rx)
        .await
        .expect("automatic work should follow queued input")
        .expect("automatic work should finish");
    assert_eq!(
        *order.lock().unwrap(),
        vec!["queued-1", "queued-2", "automatic-1", "automatic-2"]
    );
}

#[tokio::test]
async fn thread_termination_cancels_waiting_idle_work_without_running_it() {
    let queue = DeferredIdleWork::default();
    let (terminated_tx, terminated_rx) = oneshot::channel();
    let terminated = async move { terminated_rx.await.expect("termination observer") }
        .boxed()
        .shared();
    let mut observers = Vec::new();
    for index in 0..32 {
        let (ran_tx, ran_rx) = oneshot::channel();
        observers.push(ran_rx);
        let priority = if index % 2 == 0 {
            IdleWorkPriority::AutomaticContinuation
        } else {
            IdleWorkPriority::QueuedInput
        };
        queue
            .defer(
                priority,
                Box::pin(std::future::pending()),
                async move { ran_tx.send(()).expect("work observer") },
                terminated.clone(),
            )
            .expect("defer pending work in both priority chains");
    }
    terminated_tx.send(()).expect("terminate thread");
    for observer in observers {
        assert!(observer.await.is_err());
    }
    assert_eq!(queue.capacity.available_permits(), 32);
}

#[tokio::test]
async fn automatic_backlog_preserves_a_queue_slot_and_keeps_queued_input_first() {
    let queue = DeferredIdleWork::default();
    let (fence_tx, fence_rx) = oneshot::channel();
    let fence = async move { fence_rx.await.expect("terminalizer should finish") }
        .boxed()
        .shared();
    let mut automatic_observers = Vec::new();
    for _ in 0..31 {
        let (ran_tx, ran_rx) = oneshot::channel();
        automatic_observers.push(ran_rx);
        queue
            .defer(
                IdleWorkPriority::AutomaticContinuation,
                Box::pin(fence.clone()),
                async move { ran_tx.send(()).expect("automatic observer") },
                std::future::pending(),
            )
            .expect("automatic backlog should fit before the reserved queue slot");
    }
    assert!(
        queue
            .defer(
                IdleWorkPriority::AutomaticContinuation,
                Box::pin(fence.clone()),
                async {},
                std::future::pending(),
            )
            .is_err(),
        "automatic work must not consume Queue's remaining slot"
    );

    let (started_tx, started_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(fence),
            async move {
                started_tx.send(()).expect("queued observer");
                release_rx.await.expect("queued admission should settle");
            },
            std::future::pending(),
        )
        .expect("Queue must retain capacity behind automatic backlog");
    assert_eq!(queue.capacity.available_permits(), 0);
    assert!(
        queue
            .defer(
                IdleWorkPriority::QueuedInput,
                Box::pin(async {}),
                async {},
                std::future::pending(),
            )
            .is_err(),
        "reserving a Queue slot must not exceed the total bound of 32"
    );

    fence_tx.send(()).expect("release exact fence");
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), started_rx)
        .await
        .expect("Queue should proceed before automatic work")
        .expect("queued work should start");
    for observer in &mut automatic_observers {
        assert_eq!(
            observer.try_recv(),
            Err(oneshot::error::TryRecvError::Empty)
        );
    }
    release_tx.send(()).expect("settle queued admission");
    for observer in automatic_observers {
        observer.await.expect("automatic work should follow Queue");
    }
    assert_eq!(queue.capacity.available_permits(), 32);
}

#[tokio::test]
async fn cancelled_idle_fence_releases_followers_without_bypassing_their_fence() {
    let queue = DeferredIdleWork::default();
    let (cancel_tx, cancel_rx) = oneshot::channel::<()>();
    let (first_tx, first_rx) = oneshot::channel();
    let (follower_fence_tx, follower_fence_rx) = oneshot::channel();
    let (entered_tx, entered_rx) = oneshot::channel();
    let (follower_tx, mut follower_rx) = oneshot::channel();
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(async move { cancel_rx.await.expect("cancelled predecessor fence") }),
            async move {
                first_tx.send(()).expect("first observer");
            },
            std::future::pending(),
        )
        .expect("first contributor");
    queue
        .defer(
            IdleWorkPriority::QueuedInput,
            Box::pin(async move {
                entered_tx.send(()).expect("follower entered completion");
                follower_fence_rx.await.expect("follower's own fence")
            }),
            async move {
                follower_tx.send(()).expect("follower observer");
            },
            std::future::pending(),
        )
        .expect("second contributor");
    drop(cancel_tx);
    assert!(first_rx.await.is_err());
    entered_rx.await.expect("follower must await its own fence");
    assert_eq!(
        follower_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );
    follower_fence_tx
        .send(())
        .expect("release follower's fence");
    follower_rx.await.expect("follower should complete");
}
