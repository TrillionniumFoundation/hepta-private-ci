use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;
use tokio::sync::Semaphore;
use tokio::sync::oneshot;

use super::observe;

#[tokio::test(flavor = "current_thread")]
async fn cancelled_observation_keeps_capacity_until_its_read_finishes() -> anyhow::Result<()> {
    let capacity = 1;
    let permits = Arc::new(Semaphore::new(capacity));
    let applied = Arc::new(AtomicBool::default());
    let (started_tx, started_rx) = oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let worker_permits = Arc::clone(&permits);
    let applied_after_wait = Arc::clone(&applied);
    let waiter = tokio::spawn(async move {
        let result = observe(worker_permits, move || {
            let _ = started_tx.send(());
            release_rx.recv()
        })
        .await;
        applied_after_wait.store(/*val*/ true, Ordering::Release);
        result
    });
    started_rx.await?;
    assert_eq!(permits.available_permits(), 0);
    waiter.abort();
    match waiter.await {
        Err(error) => assert!(error.is_cancelled()),
        Ok(_) => anyhow::bail!("cancelled observer must not return a value"),
    }
    assert_eq!(permits.available_permits(), 0);
    assert!(!applied.load(Ordering::Acquire));
    release_tx.send(())?;
    let returned = Arc::clone(&permits).acquire_owned().await?;
    assert!(!applied.load(Ordering::Acquire));
    drop(returned);
    assert_eq!(permits.available_permits(), capacity);
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn waiting_for_observation_capacity_does_not_start_another_read() -> anyhow::Result<()> {
    let capacity = 1;
    let permits = Arc::new(Semaphore::new(capacity));
    let held = Arc::clone(&permits).acquire_owned().await?;
    let read_started = Arc::new(AtomicBool::default());
    let observed = Arc::clone(&read_started);
    let read_permits = Arc::clone(&permits);
    let (waiting_tx, waiting_rx) = oneshot::channel();
    let waiter = tokio::spawn(async move {
        let _ = waiting_tx.send(());
        observe(read_permits, move || {
            observed.store(/*val*/ true, Ordering::Release);
        })
        .await
    });
    waiting_rx.await?;
    assert!(!read_started.load(Ordering::Acquire));
    waiter.abort();
    match waiter.await {
        Err(error) => assert!(error.is_cancelled()),
        Ok(_) => anyhow::bail!("capacity waiter must be cancelled"),
    }
    drop(held);
    assert!(!read_started.load(Ordering::Acquire));
    assert_eq!(permits.available_permits(), capacity);
    Ok(())
}
