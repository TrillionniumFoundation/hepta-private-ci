use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use super::CognitiveStoreError;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

#[tokio::test]
async fn closed_pool_before_begin_keeps_the_original_error_without_an_unknown_fence()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 170);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    store.pool.close().await;
    let expected = super::unavailable(sqlx::Error::PoolClosed).to_string();
    for _ in 0..2 {
        let Err(error) = store.begin_write_transaction().await else {
            return Err("closed pool unexpectedly admitted BEGIN".into());
        };
        assert_eq!(error.to_string(), expected);
        assert!(matches!(error, CognitiveStoreError::Unavailable(_)));
        assert!(store.commit_gate.commit_allowed());
    }
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn unpolled_close_retains_recovery_fence_without_shutdown_acknowledgement()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 175);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let pool = store.pool.clone();
    let mut connection = pool.acquire().await?;

    // Construct and cancel the close operation before its first poll.
    drop(store.close());
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    let remained_fenced =
        super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err();

    // Always finish the real SQLite worker, including on the old failing path.
    connection.close().await?;
    pool.close().await;
    assert!(
        remained_fenced,
        "an unpolled close must not admit a recovered generation"
    );
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err(),
        "separate pool cleanup cannot acknowledge the cancelled close owner"
    );
    Ok(())
}

#[tokio::test]
async fn cancelled_close_retains_recovery_fence_until_checked_out_connection_closes()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 173);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let before = store.recovery_anchor().await?;
    let pool = store.pool.clone();
    let mut connection = pool.acquire().await?;
    let mut closing = Box::pin(store.close());
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        while !pool.is_closed() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    drop(closing);

    // Pool shutdown is pending: this is still a live SQLite connection.
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err(),
        "cancelling the close waiter must not admit a recovered generation"
    );
    connection.close().await?;
    let exclusive = tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        loop {
            if let Ok(exclusive) =
                super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root())
            {
                break exclusive;
            }
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(pool.size(), 0);
    drop(exclusive);
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}

#[test]
fn cancelled_close_retains_recovery_fence_after_runtime_shutdown()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 174);
    let owner_layout = layout(&temp, &owner);
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let (pool, connection) = runtime.block_on(async {
        let store = CognitiveStore::open(&owner_layout).await?;
        let pool = store.pool.clone();
        let connection = pool.acquire().await?;
        let mut closing = Box::pin(store.close());
        std::future::poll_fn(|context| {
            assert!(closing.as_mut().poll(context).is_pending());
            std::task::Poll::Ready(())
        })
        .await;
        tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
            while !pool.is_closed() {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        drop(closing);
        Ok::<_, Box<dyn std::error::Error>>((pool, connection))
    })?;
    drop(runtime);
    let remained_fenced =
        super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err();

    // Explicitly clean up the real worker even when the old implementation
    // released its fence. A new runtime is not the lost shutdown owner's ACK.
    let cleanup = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    cleanup.block_on(async {
        connection.close().await?;
        pool.close().await;
        Ok::<_, sqlx::Error>(())
    })?;
    assert!(
        remained_fenced,
        "a lost shutdown owner must retain its fence"
    );
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err(),
        "unrelated cleanup cannot acknowledge the lost shutdown owner"
    );
    Ok(())
}

#[cfg(target_os = "linux")]
mod linux {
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
    use tempfile::TempDir;
    use tokio::sync::Notify;
    use tokio::sync::oneshot;

    use super::CognitiveStore;
    use super::agent_id;
    use super::layout;

    const DEADLINE: Duration = Duration::from_secs(/*secs*/ 2);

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
    async fn cancelled_acquisition_keeps_its_owner_until_worker_shutdown_ack()
    -> Result<(), Box<dyn std::error::Error>> {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 171);
        let owner_layout = layout(&temp, &owner);
        let mut store = CognitiveStore::open(&owner_layout).await?;
        let before = store.recovery_anchor().await?;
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
                    // Retain State's production transaction-depth rule.
                    Ok(!connection.is_in_transaction())
                })
            });
        let database_url = format!("sqlite://{}", store.path().display());
        store.pool.close().await;
        store.pool = codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
            &database_url,
            options,
        )?;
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
        let mut pending = Box::pin(store.begin_write_transaction());
        std::future::poll_fn(|context| {
            assert!(pending.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        tokio::time::timeout(DEADLINE, pause.entered.notified()).await?;
        drop(pending);
        assert!(!store.commit_gate.commit_allowed());
        let observer = std::fs::canonicalize("/proc/thread-self")?;
        // SQLx may drop the last connection Arc on its caller after sending
        // Shutdown. Keep that destructor off the thread observing this pause.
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
                    panic!("close skipped the blocked SQLite handle: {result:?}")
                }
                entered = drop_entered => Ok::<_, Box<dyn std::error::Error>>(entered??),
            }
        })
        .await??;
        assert_ne!(drop_thread, observer);
        eprintln!(
            "SQLite close probe: observer={observer:?}, worker={worker:?}, destructor={drop_thread:?}"
        );
        std::future::poll_fn(|context| {
            assert!(closing.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        if drop_thread == worker {
            assert!(worker.exists(), "the handle destructor is still blocked");
        } else {
            // The worker can drop its Arc first; in that order the owned close
            // task must still wait for the caller-side handle destructor.
            tokio::time::timeout(DEADLINE, async {
                while worker.exists() {
                    tokio::task::yield_now().await;
                }
            })
            .await?;
            assert!(
                drop_thread.exists(),
                "the owned close task is still blocked"
            );
        }
        assert!(
            !closing.is_finished(),
            "close must still own the blocked handle"
        );
        release.send(())?;
        tokio::time::timeout(DEADLINE, closing).await??;
        assert!(
            released.load(Ordering::SeqCst),
            "the destructor release must beat its unchanged deadline"
        );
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

    #[tokio::test(flavor = "current_thread")]
    async fn cancelled_commit_keeps_settlement_owned_until_sqlite_responds()
    -> Result<(), Box<dyn std::error::Error>> {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 172);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let before = store.recovery_anchor().await?;
        let mut transaction = store.begin_write_transaction().await?;
        sqlx::query("CREATE TABLE cancelled_commit_probe (value INTEGER NOT NULL)")
            .execute(transaction.connection())
            .await?;
        let (entered_tx, entered) = oneshot::channel();
        let (release, release_rx) = mpsc::channel();
        let _release_on_failure = ReleaseOnDrop(release.clone());
        let gate = store.commit_gate.clone();
        let mut entered_tx = Some(entered_tx);
        transaction
            .connection()
            .lock_handle()
            .await?
            .set_commit_hook(move || {
                if let Some(entered_tx) = entered_tx.take() {
                    let _ = entered_tx.send(());
                }
                let _ = release_rx.recv_timeout(DEADLINE);
                // Evaluate the same permanent gate after the controlled pause.
                gate.commit_allowed()
            });
        let mut pending = Box::pin(transaction.commit());
        std::future::poll_fn(|context| {
            assert!(pending.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        tokio::time::timeout(DEADLINE, entered).await??;
        drop(pending);
        assert!(!store.commit_gate.commit_allowed());
        let mut closing = Box::pin(store.close());
        std::future::poll_fn(|context| {
            assert!(closing.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        release.send(())?;
        tokio::time::timeout(DEADLINE, closing).await?;
        let reopened = CognitiveStore::open(&owner_layout).await?;
        assert_eq!(reopened.recovery_anchor().await?, before);
        let tables: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'cancelled_commit_probe'",
        )
        .fetch_one(&reopened.pool)
        .await?;
        assert_eq!(tables, 0);
        reopened.close().await;
        Ok(())
    }
}
