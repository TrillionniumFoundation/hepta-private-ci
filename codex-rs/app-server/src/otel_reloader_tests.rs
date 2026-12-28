use super::drain_provider_shutdowns;
use anyhow::Context;
use anyhow::Result;
use std::future::Future;
use std::future::poll_fn;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::task::Poll;
use tokio::sync::oneshot;
use tokio::task::JoinSet;

#[tokio::test]
async fn shutdown_waits_for_retired_provider_after_current_provider_finishes() -> Result<()> {
    let mut shutdowns = JoinSet::new();
    let (started, started_rx) = oneshot::channel();
    let (release, release_rx) = mpsc::channel();
    let completed = Arc::new(AtomicBool::default());
    let retired_completed = Arc::clone(&completed);
    shutdowns.spawn_blocking(move || {
        let _ = started.send(());
        // Dropping the sender also releases the worker if an assertion fails.
        let _ = release_rx.recv();
        retired_completed.store(/*val*/ true, Ordering::Release);
    });
    started_rx.await?;

    // The current provider finishes first; the retired exporter is still live.
    shutdowns.spawn_blocking(|| {});
    shutdowns
        .join_next()
        .await
        .context("current provider shutdown was not retained")??;

    let mut drain = std::pin::pin!(drain_provider_shutdowns(shutdowns));
    let still_pending =
        poll_fn(|context| Poll::Ready(drain.as_mut().poll(context).is_pending())).await;
    assert!(
        still_pending,
        "shutdown returned while a retired exporter still needed the runtime"
    );
    release.send(())?;
    drain.await;
    assert!(completed.load(Ordering::Acquire));
    Ok(())
}

#[tokio::test]
async fn failed_retired_provider_is_not_a_successful_shutdown() {
    let mut shutdowns = JoinSet::new();
    shutdowns.spawn(async {
        panic!("retired provider shutdown failed");
    });
    assert!(!drain_provider_shutdowns(shutdowns).await);
}
