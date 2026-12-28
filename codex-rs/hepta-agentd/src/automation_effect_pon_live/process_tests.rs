//! Occupy the real Tokio blocking pool, cancel a queued live adapter call, and
//! check that no late native runner entry or second admission occurs.

use super::*;
use std::future::Future;
use std::sync::mpsc;
use std::task::Poll;
use std::time::Duration;

type Blocker = tokio::task::JoinHandle<Result<(), mpsc::RecvTimeoutError>>;

async fn occupy_only_blocking_worker() -> anyhow::Result<(mpsc::Sender<()>, Blocker)> {
    let (started_tx, started_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let blocker = tokio::task::spawn_blocking(move || {
        let _ = started_tx.send(());
        release_rx.recv_timeout(Duration::from_secs(5))
    });
    started_rx.await?;
    Ok((release_tx, blocker))
}

#[test]
fn live_queue_cancellation_and_expiry_hold_permit_until_cleanup() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .max_blocking_threads(1)
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let directory = tempfile::tempdir()?;
        let config = super::super::test_support::configuration(&directory.path().canonicalize()?)?;
        let profile = LiveNativeProfile::open(config)?;
        let (release, blocker) = occupy_only_blocking_worker().await?;
        let mut cancelled = Box::pin(invoke_before(
            Arc::clone(&profile),
            Operation::Submit,
            Vec::new(),
            Instant::now() + Duration::from_secs(2),
        ));
        assert!(
            std::future::poll_fn(|cx| Poll::Ready(cancelled.as_mut().poll(cx)))
                .await
                .is_pending()
        );
        assert_eq!(profile.gate.available_permits(), 0);
        drop(cancelled);
        for _ in 0..32 {
            let mut rejected = Box::pin(invoke_before(
                Arc::clone(&profile),
                Operation::Submit,
                Vec::new(),
                Instant::now() + Duration::from_secs(2),
            ));
            assert!(matches!(
                std::future::poll_fn(|cx| Poll::Ready(rejected.as_mut().poll(cx))).await,
                Poll::Ready(None)
            ));
        }
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 0);
        assert_eq!(profile.gate.available_permits(), 0);
        release.send(())?;
        blocker.await??;
        let permit = tokio::time::timeout(
            Duration::from_secs(2),
            Arc::clone(&profile.gate).acquire_owned(),
        )
        .await??;
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 0);
        drop(permit);
        let capture = invoke_before(
            Arc::clone(&profile),
            Operation::Status,
            Vec::new(),
            Instant::now() + Duration::from_secs(2),
        )
        .await;
        // This is only successful process transport with empty output. It is
        // never passed to an acceptance or native-observation assertion.
        assert!(capture.is_some_and(|value| value.success && value.stdout.is_empty()));
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 1);

        let (release, blocker) = occupy_only_blocking_worker().await?;
        let deadline = Instant::now() + Duration::from_millis(100);
        let mut expired = Box::pin(invoke_before(
            Arc::clone(&profile),
            Operation::Submit,
            Vec::new(),
            deadline,
        ));
        assert!(
            std::future::poll_fn(|cx| Poll::Ready(expired.as_mut().poll(cx)))
                .await
                .is_pending()
        );
        tokio::time::sleep_until(tokio::time::Instant::from_std(
            deadline + Duration::from_millis(5),
        ))
        .await;
        release.send(())?;
        blocker.await??;
        assert!(expired.await.is_none());
        assert_eq!(profile.run_entries.load(Ordering::Relaxed), 1);
        assert_eq!(profile.gate.available_permits(), 1);
        Ok::<(), anyhow::Error>(())
    })
}
