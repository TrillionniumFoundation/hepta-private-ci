//! Real SQLite and writer-File cancellation boundaries for the close owner.

use std::fs::OpenOptions;
use std::path::PathBuf;
use std::time::Duration;

use anyhow::Result;
use anyhow::anyhow;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;

fn open_error(error: codex_hepta_evidence::EvidenceError) -> EvidenceRecoveryOpenError {
    EvidenceRecoveryOpenError::Unconfirmed(AgentdError::Protocol(error.to_string()))
}

struct Fixture {
    _temporary: tempfile::TempDir,
    writer_path: PathBuf,
    sqlite: SqliteConfig,
}

impl Fixture {
    fn new() -> Result<Self> {
        let temporary = tempfile::tempdir()?;
        let home = temporary.path().canonicalize()?;
        Ok(Self {
            writer_path: home.join("writer.lock"),
            sqlite: SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(&home)?),
            _temporary: temporary,
        })
    }

    fn writer(&self) -> Result<Arc<File>> {
        let writer = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(&self.writer_path)?;
        writer.try_lock()?;
        Ok(Arc::new(writer))
    }

    fn require_writer_held(&self) -> Result<()> {
        let next = OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.writer_path)?;
        assert!(next.try_lock().is_err());
        Ok(())
    }

    async fn require_closed_and_reopen(&self, observed: HeptaEvidenceStore) -> Result<()> {
        assert!(observed.pending_action_count().await.is_err());
        let next = OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.writer_path)?;
        next.try_lock()?;
        let reopened = HeptaEvidenceStore::open(&self.sqlite).await?;
        assert_eq!(reopened.pending_action_count().await?, 0);
        reopened.close().await;
        next.unlock()?;
        Ok(())
    }
}

#[tokio::test]
async fn cancelled_evidence_open_retains_writer_until_the_real_pool_closes() -> Result<()> {
    for pause_after_open in [false, true] {
        let fixture = Fixture::new()?;
        let writer = fixture.writer()?;
        let retained = Arc::downgrade(&writer);
        let sqlite = fixture.sqlite.clone();
        let (reached, paused) = oneshot::channel();
        let (resume, resumed) = oneshot::channel();
        let (report, observed) = oneshot::channel();
        let (completed, closed) = oneshot::channel();
        let opening = async move {
            let store = if pause_after_open {
                Some(
                    HeptaEvidenceStore::open(&sqlite)
                        .await
                        .map_err(open_error)?,
                )
            } else {
                None
            };
            let _ = reached.send(());
            let _ = resumed.await;
            let store = match store {
                Some(store) => store,
                None => HeptaEvidenceStore::open(&sqlite)
                    .await
                    .map_err(open_error)?,
            };
            let _ = report.send(store.clone());
            Ok(store)
        };
        let caller = tokio::spawn(EvidenceRuntimeOwner::open_owned(
            writer,
            opening,
            CloseSchedule {
                completed: Some(completed),
                ..CloseSchedule::default()
            },
        ));
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), paused).await??;
        caller.abort();
        assert!(caller.await.is_err_and(|error| error.is_cancelled()));
        fixture.require_writer_held()?;
        assert!(retained.upgrade().is_some());
        resume
            .send(())
            .map_err(|_| anyhow!("opening owner disappeared"))?;
        let observed = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observed).await??;
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), closed).await??;
        assert!(retained.upgrade().is_none());
        fixture.require_closed_and_reopen(observed).await?;
    }
    Ok(())
}

#[tokio::test]
async fn normal_and_cancelled_evidence_close_wait_for_the_exact_pool() -> Result<()> {
    for cancel_close in [false, true] {
        let fixture = Fixture::new()?;
        let writer = fixture.writer()?;
        let retained = Arc::downgrade(&writer);
        let sqlite = fixture.sqlite.clone();
        let (reached, paused) = oneshot::channel();
        let (resume, resumed) = oneshot::channel();
        let (completed, closed) = oneshot::channel();
        let owner = EvidenceRuntimeOwner::open_owned(
            writer,
            async move { HeptaEvidenceStore::open(&sqlite).await.map_err(open_error) },
            CloseSchedule {
                before_close: Some((reached, resumed)),
                completed: Some(completed),
            },
        )
        .await?;
        let observed = owner.store();
        let caller = tokio::spawn(owner.close());
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), paused).await??;
        fixture.require_writer_held()?;
        assert_eq!(observed.pending_action_count().await?, 0);
        if cancel_close {
            caller.abort();
        }
        resume
            .send(())
            .map_err(|_| anyhow!("closing owner disappeared"))?;
        if cancel_close {
            assert!(caller.await.is_err_and(|error| error.is_cancelled()));
        } else {
            caller.await??;
        }
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), closed).await??;
        assert!(retained.upgrade().is_none());
        fixture.require_closed_and_reopen(observed).await?;
    }
    Ok(())
}

#[tokio::test]
async fn dropped_and_panicked_evidence_users_leave_close_to_the_owner() -> Result<()> {
    for panic_after_admission in [false, true] {
        let fixture = Fixture::new()?;
        let writer = fixture.writer()?;
        let retained = Arc::downgrade(&writer);
        let sqlite = fixture.sqlite.clone();
        let (completed, closed) = oneshot::channel();
        let owner = EvidenceRuntimeOwner::open_owned(
            writer,
            async move { HeptaEvidenceStore::open(&sqlite).await.map_err(open_error) },
            CloseSchedule {
                completed: Some(completed),
                ..CloseSchedule::default()
            },
        )
        .await?;
        let observed = owner.store();
        let caller = tokio::spawn(async move {
            let _owner = owner;
            if panic_after_admission {
                panic!("deliberate caller panic after real evidence admission");
            }
        });
        if panic_after_admission {
            assert!(caller.await.is_err_and(|error| error.is_panic()));
        } else {
            caller.await?;
        }
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), closed).await??;
        assert!(retained.upgrade().is_none());
        fixture.require_closed_and_reopen(observed).await?;
    }
    Ok(())
}

#[tokio::test]
async fn failed_evidence_open_preserves_the_original_error_after_close() -> Result<()> {
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let retained = Arc::downgrade(&writer);
    let sqlite = fixture.sqlite.clone();
    let (report, observed) = oneshot::channel();
    let (completed, closed) = oneshot::channel();
    let result = EvidenceRuntimeOwner::open_owned(
        writer,
        async move {
            let store = HeptaEvidenceStore::open(&sqlite)
                .await
                .map_err(open_error)?;
            let _ = report.send(store.clone());
            // The verified production opener also closes its actual pool before
            // returning a failed admission. Preserve that completed error.
            store.close().await;
            Err(EvidenceRecoveryOpenError::Closed(AgentdError::Protocol(
                "original admission error".into(),
            )))
        },
        CloseSchedule {
            completed: Some(completed),
            ..CloseSchedule::default()
        },
    )
    .await;
    let error = result
        .err()
        .ok_or_else(|| anyhow!("opening unexpectedly succeeded"))?;
    let AgentdError::Protocol(message) = error else {
        return Err(anyhow!("opening returned a different error: {error}"));
    };
    assert_eq!(message, "original admission error");
    let observed = observed.await?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), closed).await??;
    assert!(retained.upgrade().is_none());
    fixture.require_closed_and_reopen(observed).await?;
    Ok(())
}

#[tokio::test]
async fn interrupted_close_runtime_keeps_the_registered_file_fenced() -> Result<()> {
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let retained = Arc::downgrade(&writer);
    let sqlite = fixture.sqlite.clone();
    let (report, observed) = oneshot::channel();
    let (resume, resumed) = oneshot::channel();
    let worker = std::thread::spawn(move || -> std::result::Result<(), String> {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .map_err(|error| error.to_string())?;
        let observed = runtime.block_on(async move {
            let (reached, paused) = oneshot::channel();
            let owner = EvidenceRuntimeOwner::open_owned(
                writer,
                async move { HeptaEvidenceStore::open(&sqlite).await.map_err(open_error) },
                CloseSchedule {
                    before_close: Some((reached, resumed)),
                    completed: None,
                },
            )
            .await
            .map_err(|error| error.to_string())?;
            let observed = owner.store();
            drop(owner);
            tokio::time::timeout(Duration::from_secs(/*secs*/ 5), paused)
                .await
                .map_err(|error| error.to_string())?
                .map_err(|error| error.to_string())?;
            let count = observed
                .pending_action_count()
                .await
                .map_err(|error| error.to_string())?;
            assert_eq!(count, 0);
            Ok::<_, String>(observed)
        })?;
        // The real close owner is suspended in its close phase. Dropping its
        // runtime cancels cleanup, not merely the caller's wait.
        drop(runtime);
        report
            .send(observed)
            .map_err(|_| "observer disappeared".to_string())?;
        Ok(())
    });
    let observed = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observed).await??;
    worker
        .join()
        .map_err(|_| anyhow!("cleanup runtime thread panicked"))?
        .map_err(anyhow::Error::msg)?;
    assert!(resume.send(()).is_err());
    fixture.require_writer_held()?;
    let original = retained
        .upgrade()
        .ok_or_else(|| anyhow!("interrupted cleanup released the registered File"))?;
    // Fixture-only cleanup: first complete the real pool close, then unlock
    // this same File. Production keeps the leaked reference until process exit.
    observed.clone().close().await;
    assert!(observed.pending_action_count().await.is_err());
    original.unlock()?;
    drop(original);
    fixture.require_closed_and_reopen(observed).await?;
    Ok(())
}

#[tokio::test]
async fn unconfirmed_evidence_open_preserves_error_and_retains_the_same_file() -> Result<()> {
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let retained = Arc::downgrade(&writer);
    let sqlite = fixture.sqlite.clone();
    let (report, observed) = oneshot::channel();
    let (completed, closed) = oneshot::channel();
    let result = EvidenceRuntimeOwner::open_owned(
        writer,
        async move {
            let store = HeptaEvidenceStore::open(&sqlite)
                .await
                .map_err(open_error)?;
            let _ = report.send(store.clone());
            // The owner receives no pool handle on this branch. An independent
            // fixture observation keeps the actual pool available for cleanup.
            Err(EvidenceRecoveryOpenError::Unconfirmed(
                AgentdError::Protocol("original unconfirmed opening error".into()),
            ))
        },
        CloseSchedule {
            completed: Some(completed),
            ..CloseSchedule::default()
        },
    )
    .await;
    let error = result
        .err()
        .ok_or_else(|| anyhow!("opening unexpectedly succeeded"))?;
    let AgentdError::Protocol(message) = error else {
        return Err(anyhow!("opening returned a different error: {error}"));
    };
    assert_eq!(message, "original unconfirmed opening error");
    assert!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), closed)
            .await?
            .is_err()
    );
    let observed = observed.await?;
    assert_eq!(observed.pending_action_count().await?, 0);
    fixture.require_writer_held()?;
    let original = retained
        .upgrade()
        .ok_or_else(|| anyhow!("unconfirmed opening released the registered File"))?;
    // Fixture-only cleanup proves actual pool closure before unlocking this
    // same File. Production cannot infer that close and retains it until exit.
    observed.clone().close().await;
    assert!(observed.pending_action_count().await.is_err());
    original.unlock()?;
    drop(original);
    fixture.require_closed_and_reopen(observed).await?;
    Ok(())
}
