//! Exercise the actual B7 writers at the SQLite handle-shutdown boundary.

use super::*;

use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::task::Poll;
use std::time::Duration;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use sqlx::Connection;
use tokio::sync::Notify;
use tokio::sync::oneshot;

const DEADLINE: Duration = Duration::from_secs(/*secs*/ 2);

#[derive(Clone, Copy, Debug)]
enum LocalWrite {
    Witness,
    CompactIntent,
}

struct AcquirePause {
    enabled: AtomicBool,
    entered: Notify,
    release: Notify,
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
async fn cancelled_witness_close_waits_for_its_sqlite_worker()
-> Result<(), Box<dyn std::error::Error>> {
    cancelled_write_waits_for_shutdown(LocalWrite::Witness).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_compact_close_waits_for_its_sqlite_worker()
-> Result<(), Box<dyn std::error::Error>> {
    cancelled_write_waits_for_shutdown(LocalWrite::CompactIntent).await
}

async fn cancelled_write_waits_for_shutdown(
    operation: LocalWrite,
) -> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 98);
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
                // Preserve the original State transaction-depth admission.
                Ok(!connection.is_in_transaction())
            })
        });
    let database_url = format!("sqlite://{}", store.path().display());
    store.pool.close().await;
    store.pool =
        codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(&database_url, options)?;
    let current_fence = fence();
    let lease = match store
        .acquire_local_lease_bound(
            "lease:e16",
            current_fence.authority_epoch,
            current_fence.owner_epoch,
            /*generation*/ 1,
            current_fence.fencing_token.clone(),
            SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs() + 3600,
        )
        .await?
    {
        LocalLeaseAcquire::Acquired(lease) | LocalLeaseAcquire::Replay(lease) => lease,
    };
    let executor = store
        .open_local_compact_executor_bound("journal:e16", current_fence.clone(), &lease)
        .await?;
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence);
    executor
        .append_intent("operation:e16", &checkpoint, &current)
        .await?;
    executor
        .commit_checkpoint("operation:e16", &checkpoint_digest(&checkpoint)?)
        .await?;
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
    // Drive both inline and task-owned acquisition to the same observable pause.
    let request_store = store.clone();
    let mut pending = tokio::spawn(async move {
        match operation {
            LocalWrite::Witness => {
                request_store
                    .write_local_rehydration_witness(
                        &lease,
                        &executor,
                        "operation:e16",
                        &checkpoint,
                        /*expected_revision*/ 0,
                    )
                    .await
                    .map_err(|error| error.to_string())?;
            }
            LocalWrite::CompactIntent => {
                executor
                    .append_intent("cancelled-intent", &checkpoint, &current)
                    .await
                    .map_err(|error| error.to_string())?;
            }
        }
        Ok::<(), String>(())
    });
    tokio::time::timeout(DEADLINE, async {
        tokio::select! {
            result = &mut pending => {
                panic!("{operation:?} completed before the acquisition pause: {result:?}")
            }
            () = pause.entered.notified() => {}
        }
    })
    .await
    .map_err(|error| format!("{operation:?} acquisition pause: {error}"))?;
    pending.abort();
    tokio::time::timeout(DEADLINE, async {
        while store.commit_gate.commit_allowed() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .map_err(|error| format!("{operation:?} cancellation fence: {error}"))?;
    assert!(!store.commit_gate.commit_allowed());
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
                panic!("{operation:?} close skipped the blocked SQLite handle: {result:?}")
            }
            entered = drop_entered => Ok::<_, Box<dyn std::error::Error>>(entered??),
        }
    })
    .await
    .map_err(|error| format!("{operation:?} handle destructor: {error}"))??;
    assert_ne!(drop_thread, observer);
    eprintln!(
        "B7 close probe: operation={operation:?}, observer={observer:?}, worker={worker:?}, destructor={drop_thread:?}"
    );
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    if drop_thread == worker {
        assert!(worker.exists(), "the SQLite worker still owns its handle");
    } else {
        // SQLx can release its last handle Arc on the owning Tokio task.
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
        "close must still own the blocked SQLite handle"
    );
    release.send(())?;
    tokio::time::timeout(DEADLINE, closing)
        .await
        .map_err(|error| format!("{operation:?} close acknowledgement: {error}"))??;
    let cancelled = tokio::time::timeout(DEADLINE, pending)
        .await
        .map_err(|error| format!("{operation:?} caller cancellation acknowledgement: {error}"))?;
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
