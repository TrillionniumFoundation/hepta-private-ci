//! The real read API must retain a cancelled acquisition until close can drain it.

use std::future::Future;
use std::path::PathBuf;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::task::Context;
use std::task::Poll;
use std::time::Duration;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use sqlx::Connection;
use tempfile::TempDir;
use tokio::sync::Notify;
use tokio::sync::oneshot;

use crate::CognitiveStore;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

const DEADLINE: Duration = Duration::from_secs(/*secs*/ 2);

struct AcquirePause {
    enabled: AtomicBool,
    entered: Notify,
    release: Notify,
}

struct CancellationNotice(Arc<Notify>);

impl Drop for CancellationNotice {
    fn drop(&mut self) {
        self.0.notify_one();
    }
}

struct ObservedRequest<F> {
    // Fields drop in declaration order. Observe cancellation before disposing
    // the real future, which can itself enter a blocked SQLite destructor.
    _cancellation: CancellationNotice,
    future: Pin<Box<F>>,
}

impl<F: Future> Future for ObservedRequest<F> {
    type Output = F::Output;

    fn poll(self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        self.get_mut().future.as_mut().poll(context)
    }
}

struct BeforeHandleDrop {
    entered: Option<oneshot::Sender<std::io::Result<PathBuf>>>,
    release: mpsc::Receiver<()>,
    released: Arc<AtomicBool>,
}

impl Drop for BeforeHandleDrop {
    fn drop(&mut self) {
        if let Some(entered) = self.entered.take() {
            let _ = entered.send(std::fs::canonicalize("/proc/thread-self"));
        }
        self.released.store(
            self.release.recv_timeout(DEADLINE).is_ok(),
            Ordering::SeqCst,
        );
    }
}

struct ReleaseOnDrop(mpsc::Sender<()>);

impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        let _ = self.0.send(());
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_anchor_close_waits_for_its_sqlite_worker()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 173);
    let owner_layout = layout(&temp, &owner);
    let mut store = CognitiveStore::open(&owner_layout).await?;
    let pause = Arc::new(AcquirePause {
        enabled: AtomicBool::new(/*v*/ false),
        entered: Notify::new(),
        release: Notify::new(),
    });
    let callback_pause = Arc::clone(&pause);
    let options = store
        .pool
        .options()
        .clone()
        .max_connections(/*max*/ 1)
        .before_acquire(move |connection, _metadata| {
            let pause = Arc::clone(&callback_pause);
            Box::pin(async move {
                if pause.enabled.load(Ordering::SeqCst) {
                    pause.entered.notify_one();
                    pause.release.notified().await;
                }
                Ok(!connection.is_in_transaction())
            })
        });
    let database_url = format!("sqlite://{}", store.path().display());
    store.pool.close().await;
    store.pool =
        codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(&database_url, options)?;
    let before = store.recovery_anchor().await?;
    let mut connection = store.pool.acquire().await?;
    let (entered, drop_entered) = oneshot::channel();
    let (release, release_rx) = mpsc::channel();
    let _release_on_failure = ReleaseOnDrop(release.clone());
    let released = Arc::new(AtomicBool::new(/*v*/ false));
    let probe = BeforeHandleDrop {
        entered: Some(entered),
        release: release_rx,
        released: Arc::clone(&released),
    };
    let (worker_tx, worker_rx) = oneshot::channel();
    let mut worker_tx = Some(worker_tx);
    connection
        .lock_handle()
        .await?
        .set_progress_handler(/*num_ops*/ 1, move || {
            let _keep_alive = &probe;
            if let Some(worker_tx) = worker_tx.take() {
                let _ = worker_tx.send(std::fs::canonicalize("/proc/thread-self"));
            }
            true
        });
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    let worker = tokio::time::timeout(DEADLINE, worker_rx).await???;
    connection.return_to_pool().await;
    drop(connection);
    pause.enabled.store(/*val*/ true, Ordering::SeqCst);
    let cancellation = Arc::new(Notify::new());
    let request_store = store.clone();
    let mut pending = tokio::spawn(ObservedRequest {
        _cancellation: CancellationNotice(Arc::clone(&cancellation)),
        future: Box::pin(async move { request_store.recovery_anchor().await }),
    });
    tokio::time::timeout(DEADLINE, async {
        tokio::select! {
            result = &mut pending => {
                panic!("anchor completed before the acquisition pause: {result:?}")
            }
            () = pause.entered.notified() => {}
        }
    })
    .await
    .map_err(|error| format!("anchor acquisition pause: {error}"))?;
    pending.abort();
    tokio::time::timeout(DEADLINE, cancellation.notified())
        .await
        .map_err(|error| format!("anchor caller disposal: {error}"))?;
    assert!(store.commit_gate.commit_allowed());
    let observer = std::fs::canonicalize("/proc/thread-self")?;
    let mut closing = Box::pin(tokio::spawn(store.close()));
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    pause.release.notify_one();
    let drop_thread = tokio::time::timeout(DEADLINE, async {
        tokio::select! {
            result = &mut closing => {
                panic!("anchor close skipped the blocked SQLite handle: {result:?}")
            }
            entered = drop_entered => Ok::<_, Box<dyn std::error::Error>>(entered??),
        }
    })
    .await
    .map_err(|error| format!("anchor handle destructor: {error}"))??;
    assert_ne!(drop_thread, observer);
    eprintln!(
        "Anchor close probe: observer={observer:?}, worker={worker:?}, destructor={drop_thread:?}"
    );
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    if drop_thread == worker {
        assert!(worker.exists(), "the SQLite worker still owns its handle");
    } else {
        tokio::time::timeout(DEADLINE, async {
            while worker.exists() {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        assert!(drop_thread.exists(), "the owner still retains the handle");
    }
    assert!(
        !closing.is_finished(),
        "anchor close must still own the blocked SQLite handle"
    );
    release.send(())?;
    tokio::time::timeout(DEADLINE, closing)
        .await
        .map_err(|error| format!("anchor close acknowledgement: {error}"))??;
    let cancelled = tokio::time::timeout(DEADLINE, pending)
        .await
        .map_err(|error| format!("anchor caller cancellation acknowledgement: {error}"))?;
    assert!(matches!(cancelled, Err(error) if error.is_cancelled()));
    assert!(released.load(Ordering::SeqCst));
    tokio::time::timeout(DEADLINE, async {
        while worker.exists() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}
