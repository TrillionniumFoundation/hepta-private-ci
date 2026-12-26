//! Same original writer File across actual SQLite open, recovery and cancellation.
//! Test-user filesystem custody only; these are not Root/launcher qualification.

use super::COGNITIVE_DB_FILENAME;
use super::CognitiveStore;
use super::CognitiveStoreError;
use super::custody_test_support as support;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use codex_hepta_paths::HeptaAgentLayout;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::future::Future;
use std::future::poll_fn;
use std::io;
use std::os::unix::fs::DirBuilderExt;
#[cfg(target_os = "linux")]
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;
use std::sync::Arc;
use std::task::Poll;
use support::TestResult;
use support::WAIT_LIMIT;

struct Fixture {
    temp: tempfile::TempDir,
    registered: HeptaAgentLayout,
    writer_path: PathBuf,
}

impl Fixture {
    fn new(suffix: u8) -> TestResult<Self> {
        let temp = tempfile::TempDir::new()?;
        let registered = layout(&temp, &agent_id(suffix));
        std::fs::DirBuilder::new()
            .recursive(true)
            .mode(/*mode*/ 0o700)
            .create(registered.run_root())?;
        let writer_path = registered.writer_lock().to_path_buf();
        Ok(Self {
            temp,
            registered,
            writer_path,
        })
    }

    fn writer(&self) -> TestResult<Arc<File>> {
        let writer = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)
            .open(&self.writer_path)?;
        writer.try_lock().map_err(io::Error::other)?;
        Ok(Arc::new(writer))
    }

    fn assert_held(&self) -> TestResult {
        let observer = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(&self.writer_path)?;
        if !matches!(observer.try_lock(), Err(TryLockError::WouldBlock)) {
            return Err(io::Error::other(
                "original writer released while actual SQLite is still paused",
            )
            .into());
        }
        Ok(())
    }

    async fn await_released(&self) -> TestResult {
        let observer = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(&self.writer_path)?;
        tokio::time::timeout(WAIT_LIMIT, async {
            loop {
                match observer.try_lock() {
                    Ok(()) => return Ok::<(), io::Error>(()),
                    Err(TryLockError::WouldBlock) => tokio::task::yield_now().await,
                    Err(TryLockError::Error(error)) => return Err(error),
                }
            }
        })
        .await??;
        Ok(())
    }

    #[cfg(target_os = "linux")]
    fn image_path(&self) -> TestResult<PathBuf> {
        let directory = self.temp.path().join("independent-material");
        std::fs::DirBuilder::new()
            .mode(/*mode*/ 0o700)
            .create(&directory)?;
        Ok(directory.join("retained.sqlite3"))
    }
}

#[tokio::test]
async fn cancelled_store_open_keeps_writer_until_actual_sqlite_worker_exits() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 241)?;
    let writer = fixture.writer()?;
    let database = fixture
        .registered
        .cognitive_root()
        .join(COGNITIVE_DB_FILENAME);
    let mut pause = support::arm(&database)?;
    let mut opening = Box::pin(CognitiveStore::open_with_writer_custody(
        &fixture.registered,
        Arc::clone(&writer),
    ));
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut opening => panic!("store open did not reach its actual SQLite query"),
    }
    drop(opening);
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    fixture.await_released().await?;
    pause.verify_resumed()?;
    assert!(database.is_file());
    Ok(())
}

#[tokio::test]
async fn rejected_store_open_closes_real_migration_pool_before_returning() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 242)?;
    let original = CognitiveStore::open(&fixture.registered).await?;
    assert_eq!(
        sqlx::query("UPDATE _sqlx_migrations SET checksum = X'00' WHERE version = 1")
            .execute(&original.pool)
            .await?
            .rows_affected(),
        1
    );
    original.close().await;
    let writer = fixture.writer()?;
    let result =
        CognitiveStore::open_with_writer_custody(&fixture.registered, Arc::clone(&writer)).await;
    assert!(matches!(result, Err(CognitiveStoreError::Corrupt(_))));
    drop(writer);
    fixture.await_released().await?;
    Ok(())
}

#[tokio::test]
async fn cancelled_recovery_and_store_close_keep_writer_until_actual_worker_exits() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 243)?;
    let writer = fixture.writer()?;
    let store =
        CognitiveStore::open_with_writer_custody(&fixture.registered, Arc::clone(&writer)).await?;
    let closed_clone = store.clone();
    let expected = store.recovery_anchor().await?;
    // The hook runs on the transaction actually acquired by recovery_anchor,
    // so this test does not assume which of the pool's idle connections wins.
    let mut pause = support::arm(store.path())?;
    let mut recovering = Box::pin(store.recovery_anchor());
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut recovering => panic!("recovery did not enter the actual paused SQLite VM"),
    }
    drop(recovering);
    let mut closing = Box::pin(store.close());
    assert!(poll_fn(|context| Poll::Ready(closing.as_mut().poll(context).is_pending())).await);
    drop(closing);
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    tokio::time::timeout(WAIT_LIMIT, closed_clone.pool.close()).await?;
    fixture.await_released().await?;
    pause.verify_resumed()?;
    assert!(closed_clone.pool.is_closed());
    let reopened = CognitiveStore::open(&fixture.registered).await?;
    assert_eq!(reopened.recovery_anchor().await?, expected);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn normally_closed_store_clone_does_not_keep_original_writer_custody() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 244)?;
    let writer = fixture.writer()?;
    let store =
        CognitiveStore::open_with_writer_custody(&fixture.registered, Arc::clone(&writer)).await?;
    let closed_clone = store.clone();
    let path = store.path().to_path_buf();
    drop(writer);
    fixture.assert_held()?;
    tokio::time::timeout(WAIT_LIMIT, store.close()).await?;
    fixture.await_released().await?;
    assert!(closed_clone.pool.is_closed());
    assert_eq!(closed_clone.path(), path);
    assert!(fixture.temp.path().is_dir());
    drop(closed_clone);
    Ok(())
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn cancelled_retained_image_validation_keeps_writer_until_sqlite_closes() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 245)?;
    let store = CognitiveStore::open(&fixture.registered).await?;
    let expected = store.recovery_anchor().await?;
    let barrier = store.begin_checkpoint_barrier().await?;
    let destination = fixture.image_path()?;
    let original = CognitiveStore::capture_live_checkpoint_image(
        &fixture.registered,
        std::fs::metadata(store.path())?.uid(),
        &expected,
        &destination,
    )
    .await?;
    barrier.rollback().await?;
    store.close().await;
    let writer = fixture.writer()?;
    let mut pause = support::arm(&destination)?;
    let mut validating = Box::pin(
        CognitiveStore::verify_retained_checkpoint_image_with_writer_custody(
            &destination,
            &expected,
            original.sha256(),
            Arc::clone(&writer),
        ),
    );
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut validating => panic!("retained image did not reach actual SQLite validation"),
    }
    drop(validating);
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    fixture.await_released().await?;
    pause.verify_resumed()?;
    let verified = CognitiveStore::verify_retained_checkpoint_image(
        &destination,
        &expected,
        original.sha256(),
    )
    .await?;
    assert_eq!(verified.cut(), &expected);
    assert_eq!(verified.sha256(), original.sha256());
    Ok(())
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn captured_and_verified_image_values_retain_the_same_original_writer() -> TestResult {
    let fixture = Fixture::new(/*suffix*/ 246)?;
    let store = CognitiveStore::open(&fixture.registered).await?;
    let expected = store.recovery_anchor().await?;
    let barrier = store.begin_checkpoint_barrier().await?;
    let destination = fixture.image_path()?;
    let writer = fixture.writer()?;
    let image = CognitiveStore::capture_live_checkpoint_image_with_writer_custody(
        &fixture.registered,
        std::fs::metadata(store.path())?.uid(),
        &expected,
        &destination,
        Arc::clone(&writer),
    )
    .await?;
    let verified = CognitiveStore::verify_retained_checkpoint_image_with_writer_custody(
        &destination,
        &expected,
        image.sha256(),
        Arc::clone(&writer),
    )
    .await?;
    assert_eq!(image.cut(), verified.cut());
    assert_eq!(image.sha256(), verified.sha256());
    barrier.rollback().await?;
    store.close().await;
    drop(writer);
    fixture.assert_held()?;
    drop(image);
    fixture.assert_held()?;
    drop(verified);
    fixture.await_released().await?;
    Ok(())
}
