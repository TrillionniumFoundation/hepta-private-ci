use std::os::unix::fs::MetadataExt;
use std::sync::Mutex as StdMutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;

use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use super::tests::Fixture;
use super::tests::FixtureResult;
use super::tests::OWNER;
use super::tests::bounded;
use super::tests::policy;
use super::tests::time;
use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum BarrierPoint {
    File,
    Parent,
}

struct Probe {
    failure: Option<BarrierPoint>,
    seen: StdMutex<Vec<(BarrierPoint, u64, u64)>>,
}

impl Probe {
    fn new(failure: Option<BarrierPoint>) -> Self {
        Self {
            failure,
            seen: StdMutex::new(Vec::new()),
        }
    }

    fn sync(&self, point: BarrierPoint, file: &File) -> std::io::Result<()> {
        let metadata = file.metadata()?;
        self.seen
            .lock()
            .map_err(|_| std::io::Error::other("fixture observation lock poisoned"))?
            .push((point, metadata.dev(), metadata.ino()));
        if self.failure == Some(point) {
            return Err(std::io::Error::other("fixture barrier failure"));
        }
        file.sync_all()
    }
}

impl CheckpointBarrier for Probe {
    fn sync_file(&self, file: &File) -> std::io::Result<()> {
        self.sync(BarrierPoint::File, file)
    }

    fn sync_parent(&self, directory: &File) -> std::io::Result<()> {
        self.sync(BarrierPoint::Parent, directory)
    }
}

struct FailReplacementParent {
    original_inode: u64,
    replacement: AtomicBool,
}

impl CheckpointBarrier for FailReplacementParent {
    fn sync_file(&self, file: &File) -> std::io::Result<()> {
        file.sync_all()?;
        if file.metadata()?.ino() != self.original_inode {
            self.replacement.store(true, Ordering::SeqCst);
        }
        Ok(())
    }

    fn sync_parent(&self, directory: &File) -> std::io::Result<()> {
        if self.replacement.swap(false, Ordering::SeqCst) {
            return Err(std::io::Error::other("fixture parent barrier after rename"));
        }
        directory.sync_all()
    }
}

async fn replacement_failed_after_rename(fixture: &Fixture) -> FixtureResult<AuthorityCheckpoint> {
    let barrier = Arc::new(FailReplacementParent {
        original_inode: std::fs::metadata(&fixture.checkpoint)?.ino(),
        replacement: AtomicBool::new(/*v*/ false),
    });
    let host = AuthBusAuthorityHost::open_with_barrier(
        &fixture.database,
        fixture.checkpoint.clone(),
        OWNER,
        barrier,
    )
    .await?;
    let result = host
        .create_policy(policy("published")?, time(/*revision*/ 1)?)
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    let visible: CheckpointDocument = serde_json::from_slice(&std::fs::read(&fixture.checkpoint)?)?;
    assert_eq!(visible.generation, fixture.initial.generation + 1);
    assert_eq!(
        host.store.authority_checkpoint().await?,
        Some(fixture.initial)
    );
    host.store.pool.close().await;
    Ok(AuthorityCheckpoint {
        generation: visible.generation,
        digest: visible.digest.parse()?,
    })
}

#[tokio::test]
async fn reopened_complete_checkpoint_requires_its_file_and_parent_barriers() {
    for failure in [BarrierPoint::File, BarrierPoint::Parent] {
        let fixture = Fixture::new().await.unwrap();
        let published = replacement_failed_after_rename(&fixture).await.unwrap();
        let file_metadata = std::fs::metadata(&fixture.checkpoint).unwrap();
        let parent_metadata = std::fs::metadata(fixture.checkpoint.parent().unwrap()).unwrap();
        let failing = Arc::new(Probe::new(Some(failure)));
        let rejected = AuthBusAuthorityHost::open_with_barrier(
            &fixture.database,
            fixture.checkpoint.clone(),
            OWNER,
            failing.clone(),
        )
        .await;
        assert!(matches!(rejected, Err(AuthBusAuthorityError::Storage(_))));
        let expected = vec![
            (BarrierPoint::File, file_metadata.dev(), file_metadata.ino()),
            (
                BarrierPoint::Parent,
                parent_metadata.dev(),
                parent_metadata.ino(),
            ),
        ];
        let prefix = if failure == BarrierPoint::File { 1 } else { 2 };
        assert_eq!(*failing.seen.lock().unwrap(), expected[..prefix]);
        let store = AuthBusAuthorityStore::open(&fixture.database)
            .await
            .unwrap();
        assert_eq!(
            store.authority_checkpoint().await.unwrap(),
            Some(fixture.initial)
        );
        store.pool.close().await;

        let succeeding = Arc::new(Probe::new(/*failure*/ None));
        let reopened = AuthBusAuthorityHost::open_with_barrier(
            &fixture.database,
            fixture.checkpoint.clone(),
            OWNER,
            succeeding.clone(),
        )
        .await
        .unwrap();
        assert_eq!(succeeding.seen.lock().unwrap()[..2], expected);
        let snapshot = reopened
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await
            .unwrap();
        assert_eq!(snapshot.checkpoint, published);
        assert_eq!(snapshot.frontier_digest, published.digest);
        assert!(!snapshot.checkpoint_dirty);
        reopened.store.pool.close().await;
    }
}

#[tokio::test]
async fn invalid_checkpoint_is_rejected_before_recovery_barriers() {
    let fixture = Fixture::new().await.unwrap();
    write_private_atomic(
        &fixture.checkpoint,
        "owner:wrong",
        fixture.initial,
        &FileCheckpointBarrier,
    )
    .unwrap();
    let probe = Arc::new(Probe::new(/*failure*/ None));
    let result = AuthBusAuthorityHost::open_with_barrier(
        &fixture.database,
        fixture.checkpoint.clone(),
        OWNER,
        probe.clone(),
    )
    .await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert!(probe.seen.lock().unwrap().is_empty());
}

struct PauseAfterRename {
    original_inode: u64,
    new_file_synced: AtomicBool,
    pause_once: AtomicBool,
    reached: StdMutex<Option<oneshot::Sender<()>>>,
    release: StdMutex<mpsc::Receiver<()>>,
}

impl CheckpointBarrier for PauseAfterRename {
    fn sync_file(&self, file: &File) -> std::io::Result<()> {
        file.sync_all()?;
        if file.metadata()?.ino() != self.original_inode {
            self.new_file_synced.store(true, Ordering::SeqCst);
        }
        Ok(())
    }

    fn sync_parent(&self, directory: &File) -> std::io::Result<()> {
        directory.sync_all()?;
        if self.new_file_synced.swap(false, Ordering::SeqCst)
            && self.pause_once.swap(false, Ordering::SeqCst)
        {
            self.reached
                .lock()
                .map_err(|_| std::io::Error::other("fixture publication lock poisoned"))?
                .take()
                .ok_or_else(|| std::io::Error::other("fixture publication sender missing"))?
                .send(())
                .map_err(|_| std::io::Error::other("fixture publication receiver closed"))?;
            self.release
                .lock()
                .map_err(|_| std::io::Error::other("fixture release lock poisoned"))?
                .recv_timeout(std::time::Duration::from_secs(/*secs*/ 15))
                .map_err(std::io::Error::other)?;
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owner_lock_covers_external_publication_until_sqlite_advance() {
    let fixture = Fixture::new().await.unwrap();
    let (reached_tx, reached_rx) = oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let barrier = Arc::new(PauseAfterRename {
        original_inode: std::fs::metadata(&fixture.checkpoint).unwrap().ino(),
        new_file_synced: AtomicBool::new(/*v*/ false),
        pause_once: AtomicBool::new(/*v*/ true),
        reached: StdMutex::new(Some(reached_tx)),
        release: StdMutex::new(release_rx),
    });
    let host = Arc::new(
        AuthBusAuthorityHost::open_with_barrier(
            &fixture.database,
            fixture.checkpoint.clone(),
            OWNER,
            barrier,
        )
        .await
        .unwrap(),
    );
    let first_host = Arc::clone(&host);
    let first = tokio::spawn(async move {
        first_host
            .create_policy(policy("first").unwrap(), time(/*revision*/ 1).unwrap())
            .await
    });
    bounded(reached_rx).await.unwrap().unwrap();
    // The real rename and directory sync completed, but SQLite is still old.
    assert!(host.mutation.try_acquire().is_err());
    assert_eq!(
        host.store.authority_checkpoint().await.unwrap(),
        Some(fixture.initial)
    );
    let visible: CheckpointDocument =
        serde_json::from_slice(&std::fs::read(&fixture.checkpoint).unwrap()).unwrap();
    assert_eq!(visible.generation, 2);
    {
        let mut second = std::pin::pin!(
            host.create_policy(policy("second").unwrap(), time(/*revision*/ 2).unwrap())
        );
        assert!(
            std::future::poll_fn(|cx| std::task::Poll::Ready(second.as_mut().poll(cx),))
                .await
                .is_pending()
        );
        let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_policy")
            .fetch_one(&host.store.pool)
            .await
            .unwrap();
        assert_eq!(count, 1);
        release_tx.send(()).unwrap();
        bounded(first).await.unwrap().unwrap().unwrap();
        bounded(second).await.unwrap().unwrap();
    }
    let snapshot = host
        .operational_snapshot(/*expiry_cutoff_ms*/ 0)
        .await
        .unwrap();
    assert!(!snapshot.checkpoint_dirty);
    assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
    assert_eq!(host.checkpoint.read().unwrap(), snapshot.checkpoint);
    host.store.pool.close().await;
    drop(host);
    let reopened = fixture.open().await.unwrap();
    assert_eq!(
        reopened
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await
            .unwrap(),
        snapshot,
    );
}
