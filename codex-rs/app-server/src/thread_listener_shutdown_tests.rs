use super::ThreadState;
use super::ThreadStateManager;
use codex_protocol::ThreadId;
use pretty_assertions::assert_eq;
use std::future::Future;
use std::future::pending;
use std::pin::Pin;
use std::sync::Arc;
use std::task::Context;
use std::task::Poll;
use std::task::Waker;
use std::time::Duration;
use tokio::sync::OwnedMutexGuard;
use tokio::sync::oneshot;
use tokio::sync::oneshot::error::TryRecvError;

// Model an in-flight handler that owns thread state until its future is dropped.
// Polling never completes, so a shutdown must cancel and join the actual task.
struct ListenerWithLockedState {
    _owner: Arc<()>,
    _held_state: OwnedMutexGuard<ThreadState>,
    started: Option<oneshot::Sender<()>>,
}

impl Future for ListenerWithLockedState {
    type Output = ();

    fn poll(self: Pin<&mut Self>, _cx: &mut Context<'_>) -> Poll<Self::Output> {
        if let Some(started) = self.get_mut().started.take() {
            started.send(()).expect("listener entered its handler");
        }
        Poll::Pending
    }
}

#[tokio::test]
async fn shutdown_joins_a_listener_waiting_with_thread_state_locked() {
    let (manager, _owner) = ThreadStateManager::with_listener_task_owner();
    let state = manager.thread_state(ThreadId::new()).await;
    let (cancel_tx, mut cancel_rx) = oneshot::channel();
    state.lock().await.cancel_tx = Some(cancel_tx);
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    let listener = ListenerWithLockedState {
        _owner: owner,
        _held_state: Arc::clone(&state).lock_owned().await,
        started: Some(started_tx),
    };
    assert!(manager.spawn_listener_task(listener));
    started_rx.await.expect("listener handler started");

    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        manager.clear_all_listeners(),
    )
    .await
    .expect("shutdown releases the handler lock and joins its task");

    assert_eq!(cancel_rx.try_recv(), Ok(()));
    assert!(owner_after_drop.upgrade().is_none());
    assert!(state.lock().await.cancel_tx.is_none());
}

#[tokio::test]
async fn shutdown_joins_listener_tasks_after_their_thread_entry_is_removed() {
    let (manager, _owner) = ThreadStateManager::with_listener_task_owner();
    let thread_id = ThreadId::new();
    let state = manager.thread_state(thread_id).await;
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    for _ in 0..2 {
        let owner = Arc::clone(&owner);
        let state = Arc::clone(&state);
        let (started_tx, started_rx) = oneshot::channel();
        let listener = async move {
            let _owner = owner;
            let _state = state;
            started_tx.send(()).expect("retained listener started");
            pending::<()>().await;
        };
        assert!(manager.spawn_listener_task(listener));
        started_rx
            .await
            .expect("listener entered an awaited handler");
    }
    drop(owner);
    manager.remove_thread_state(thread_id).await;
    assert!(manager.state.lock().await.threads.is_empty());
    assert!(owner_after_drop.upgrade().is_some());

    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        manager.clear_all_listeners(),
    )
    .await
    .expect("removed-thread listeners are still owned and joined");

    assert!(owner_after_drop.upgrade().is_none());
}

#[tokio::test]
async fn shutdown_rejects_late_listener_registration_without_polling_it() {
    let (manager, _owner) = ThreadStateManager::with_listener_task_owner();
    manager.clear_all_listeners().await;
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (polled_tx, mut polled_rx) = oneshot::channel();
    let listener = async move {
        let _owner = owner;
        let _ = polled_tx.send(());
        pending::<()>().await;
    };

    assert!(!manager.spawn_listener_task(listener));

    assert_eq!(polled_rx.try_recv(), Err(TryRecvError::Closed));
    assert!(owner_after_drop.upgrade().is_none());
    manager.clear_all_listeners().await;
}

#[tokio::test(flavor = "current_thread")]
async fn shutdown_cancellation_keeps_the_drain_and_later_waiters_join_it() {
    let (manager, _owner) = ThreadStateManager::with_listener_task_owner();
    let state = manager.thread_state(ThreadId::new()).await;
    let (cancel_tx, cancel_rx) = oneshot::channel();
    state.lock().await.cancel_tx = Some(cancel_tx);
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    assert!(manager.spawn_listener_task(ListenerWithLockedState {
        _owner: owner,
        _held_state: state.lock_owned().await,
        started: Some(started_tx),
    }));
    started_rx.await.expect("listener handler started");

    let mut first_waiter = Box::pin(manager.clear_all_listeners());
    let mut second_waiter = Box::pin(manager.clear_all_listeners());
    {
        // No other task runs between these polls on this current-thread runtime.
        // The first suspension must already leave the sole drain owning all joins.
        let mut context = Context::from_waker(Waker::noop());
        assert_eq!(first_waiter.as_mut().poll(&mut context), Poll::Pending);
        drop(first_waiter);
        assert!(owner_after_drop.upgrade().is_some());
        assert_eq!(second_waiter.as_mut().poll(&mut context), Poll::Pending);
        assert!(owner_after_drop.upgrade().is_some());
    }

    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        // Neither shutdown waiter is polled while the drain releases this state.
        cancel_rx
            .await
            .expect("the drain progresses without a waiter");
        second_waiter.await;
    })
    .await
    .expect("a cancelled waiter cannot detach joins or complete a later waiter early");

    assert!(owner_after_drop.upgrade().is_none());
    manager.clear_all_listeners().await;
}

#[tokio::test]
async fn clearing_listeners_keeps_a_prior_panic_as_a_failed_drain() {
    let (manager, _owner) = ThreadStateManager::with_listener_task_owner();
    let (started_tx, started_rx) = oneshot::channel();
    assert!(manager.spawn_listener_task(async move {
        let _ = started_tx.send(());
        panic!("listener failed before explicit cleanup");
    }));
    started_rx.await.expect("listener was polled");
    tokio::time::timeout(Duration::from_secs(5), manager.clear_all_listeners())
        .await
        .expect("cleanup did not join the failed listener");
    assert!(
        !manager.drain_listener_tasks().await,
        "cleanup must retain the original listener failure"
    );
}

#[tokio::test]
async fn clearing_live_listeners_acknowledges_joined_owner_requested_cancellation() {
    let (manager, _task_owner) = ThreadStateManager::with_listener_task_owner();
    let state = manager.thread_state(ThreadId::new()).await;
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    assert!(manager.spawn_listener_task(ListenerWithLockedState {
        _owner: owner,
        _held_state: Arc::clone(&state).lock_owned().await,
        started: Some(started_tx),
    }));
    started_rx.await.expect("listener owns the state lock");
    tokio::time::timeout(Duration::from_secs(5), manager.clear_all_listeners())
        .await
        .expect("explicit cleanup joins the requested cancellation");
    assert!(owner_after_drop.upgrade().is_none());
    assert!(state.try_lock().is_ok());
    assert!(
        manager.drain_listener_tasks().await,
        "normal owner-requested cleanup must acknowledge completed release"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn clearing_listeners_preserves_an_earlier_forced_abort_failure() {
    let (manager, _task_owner) = ThreadStateManager::with_listener_task_owner();
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    assert!(manager.spawn_listener_task(async move {
        let _owner = owner;
        started_tx.send(()).expect("listener entered");
        pending::<()>().await;
    }));
    started_rx.await.expect("listener is live");
    manager.abort_listener_tasks();
    {
        // No task can observe the abort on this current-thread runtime before
        // this synchronous check. Cleanup must keep the explicit failure latch
        // even though try_join_next cannot yet report the pending cancellation.
        let registry = manager.listener_tasks.upgrade().expect("live task owner");
        let mut listeners = registry.lock().expect("listener registry");
        assert!(listeners.failed);
        assert!(!listeners.tasks.is_empty());
        assert!(listeners.tasks.try_join_next().is_none());
    }
    tokio::time::timeout(Duration::from_secs(5), manager.clear_all_listeners())
        .await
        .expect("cleanup can join an earlier forced cancellation");
    assert!(owner_after_drop.upgrade().is_none());
    assert!(
        !manager.drain_listener_tasks().await,
        "explicit cleanup must not reclassify a prior forced-abort failure"
    );
}

struct ListenerOwnerRelease {
    owner: Option<Arc<()>>,
    released: Option<oneshot::Sender<()>>,
}

impl Drop for ListenerOwnerRelease {
    fn drop(&mut self) {
        drop(self.owner.take());
        if let Some(released) = self.released.take() {
            let _ = released.send(());
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn clearing_listeners_reports_closed_drain_to_all_waiters() {
    let (manager, _task_owner) = ThreadStateManager::with_listener_task_owner();
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (released_tx, released_rx) = oneshot::channel();
    let (started_tx, started_rx) = oneshot::channel();
    let release = ListenerOwnerRelease {
        owner: Some(owner),
        released: Some(released_tx),
    };
    assert!(manager.spawn_listener_task(async move {
        let _release = release;
        started_tx.send(()).expect("listener entered");
        pending::<()>().await;
    }));
    started_rx.await.expect("listener is live");

    // Prevent the independent drainer from completing normally. Both waiters
    // must keep observing the same task after an explicit forced abort.
    let blocked_state = manager.state.lock().await;
    let mut first_waiter = Box::pin(manager.clear_all_listeners());
    let mut second_waiter = Box::pin(manager.clear_all_listeners());
    {
        let mut context = Context::from_waker(Waker::noop());
        assert_eq!(first_waiter.as_mut().poll(&mut context), Poll::Pending);
        assert_eq!(second_waiter.as_mut().poll(&mut context), Poll::Pending);
    }
    manager.abort_listener_tasks();
    drop(blocked_state);
    let cleared = tokio::time::timeout(Duration::from_secs(5), async {
        tokio::join!(first_waiter, second_waiter)
    })
    .await
    .expect("a closed notification wakes every waiter");
    assert_eq!(cleared, (false, false));
    assert!(
        !manager.drain_listener_tasks().await,
        "the aborted independent drainer must remain a failed join"
    );
    tokio::time::timeout(Duration::from_secs(5), released_rx)
        .await
        .expect("forced cleanup disposes the listener owner")
        .expect("listener release was observed");
    assert!(owner_after_drop.upgrade().is_none());
    let registry = manager.listener_tasks.upgrade().expect("live task owner");
    let listeners = registry.lock().expect("listener registry");
    assert!(listeners.failed);
    assert!(listeners.shutdown_task.is_none());
}

#[tokio::test]
async fn clearing_listeners_reports_notification_before_successful_join() {
    let (manager, _task_owner) = ThreadStateManager::with_listener_task_owner();
    let state = manager.thread_state(ThreadId::new()).await;
    let owner = Arc::new(());
    let owner_after_drop = Arc::downgrade(&owner);
    let (started_tx, started_rx) = oneshot::channel();
    assert!(manager.spawn_listener_task(ListenerWithLockedState {
        _owner: owner,
        _held_state: state.lock_owned().await,
        started: Some(started_tx),
    }));
    started_rx.await.expect("listener owns the state lock");
    assert!(
        tokio::time::timeout(Duration::from_secs(5), manager.clear_all_listeners())
            .await
            .expect("normal cleanup sends its notification")
    );
    assert!(owner_after_drop.upgrade().is_none());
    assert!(manager.drain_listener_tasks().await);
}
