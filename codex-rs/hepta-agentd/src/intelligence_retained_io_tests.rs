//! Real same-File and late-result tests on the existing four-worker pool.
use super::*;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::sync::Arc;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;

struct Release(Option<mpsc::SyncSender<()>>);
impl Release {
    fn release(&mut self) -> anyhow::Result<()> {
        if let Some(sender) = self.0.take() {
            sender.send(())?;
        }
        Ok(())
    }
}
impl Drop for Release {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            // On assertion failure, release this fixture's bounded receiver.
            // A disconnected receiver proves that the fixture already stopped.
            let _ = sender.try_send(());
        }
    }
}

fn runner(root: &std::path::Path) -> anyhow::Result<Arc<AgentdIntelligenceProductRunnerV1>> {
    let f = fixture();
    let authority = root.join("retained-io-authority.json");
    write_authority_file(
        &authority,
        &f.owners,
        f.request.snapshot.revocation_frontier_digest(),
    );
    Ok(Arc::new(fixture_runner(authority, authority_verifier())?))
}

fn locked_writer(path: &std::path::Path) -> anyhow::Result<Arc<File>> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?;
    file.try_lock()?;
    Ok(Arc::new(file))
}

async fn entered(receiver: tokio::sync::oneshot::Receiver<()>) -> anyhow::Result<()> {
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), receiver).await??;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retained_io_timeout_keeps_original_file_and_exact_late_receipt() -> anyhow::Result<()> {
    let temp = authority_test_directory()?;
    let runner = runner(temp.path())?;
    let path = temp.path().join("original-writer");
    let writer = locked_writer(&path)?;
    let weak = Arc::downgrade(&writer);
    let probe = OpenOptions::new().read(true).write(true).open(&path)?;
    let (release, wait) = mpsc::sync_channel(/*bound*/ 1);
    let mut release = Release(Some(release));
    let (started, start) = tokio::sync::oneshot::channel();
    let task_runner = Arc::clone(&runner);
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 2);
    let task = tokio::spawn(async move {
        task_runner
            .run_retained_owner_work_until(deadline, move || -> anyhow::Result<Digest32> {
                let writer = writer;
                let _ = started.send(());
                wait.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
                let bytes = b"one original durable result";
                let mut file = writer.as_ref();
                file.write_all(bytes)?;
                writer.sync_all()?;
                Ok(Digest32::of_bytes(bytes))
            })
            .await
    });
    entered(start).await?;
    let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 3), task).await??;
    let Err(AgentdIntelligenceIoErrorV1::Pending(observation)) = result else {
        panic!("the admitted writer must remain pending at its original deadline");
    };
    assert!(weak.upgrade().is_some());
    assert!(probe.try_lock().is_err());
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.release()?;
    let receipt =
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), observation.observe()).await???;
    assert_eq!(receipt, Digest32::of_bytes(b"one original durable result"));
    assert!(weak.upgrade().is_none());
    probe.try_lock()?;
    probe.unlock()?;
    assert_eq!(std::fs::read(&path)?, b"one original durable result");
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelling_retained_io_wait_does_not_drop_running_writer_or_capacity() -> anyhow::Result<()>
{
    let temp = authority_test_directory()?;
    let runner = runner(temp.path())?;
    let path = temp.path().join("cancelled-wait-writer");
    let writer = locked_writer(&path)?;
    let weak = Arc::downgrade(&writer);
    let probe = OpenOptions::new().read(true).write(true).open(&path)?;
    let (release, wait) = mpsc::sync_channel(/*bound*/ 1);
    let mut release = Release(Some(release));
    let (started, start) = tokio::sync::oneshot::channel();
    let (finished, finish) = tokio::sync::oneshot::channel();
    let task_runner = Arc::clone(&runner);
    let task = tokio::spawn(async move {
        task_runner
            .run_retained_owner_work_until(
                Instant::now() + Duration::from_secs(/*secs*/ 5),
                move || -> anyhow::Result<()> {
                    let writer = writer;
                    let _ = started.send(());
                    wait.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
                    let mut file = writer.as_ref();
                    file.write_all(b"completed after caller cancellation")?;
                    writer.sync_all()?;
                    drop(writer);
                    let _ = finished.send(());
                    Ok(())
                },
            )
            .await
    });
    entered(start).await?;
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(weak.upgrade().is_some());
    assert!(probe.try_lock().is_err());
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    release.release()?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), finish).await??;
    assert!(weak.upgrade().is_none());
    probe.try_lock()?;
    probe.unlock()?;
    assert_eq!(
        std::fs::read(&path)?,
        b"completed after caller cancellation"
    );
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retained_io_uses_the_same_four_owner_permits() -> anyhow::Result<()> {
    let temp = authority_test_directory()?;
    let runner = runner(temp.path())?;
    let mut releases = Vec::new();
    let mut tasks = Vec::new();
    for index in 0..MAX_CANONICAL_OWNER_WORKERS {
        let (release, wait) = mpsc::sync_channel(/*bound*/ 1);
        releases.push(Release(Some(release)));
        let (started, start) = tokio::sync::oneshot::channel();
        let worker = Arc::clone(&runner);
        tasks.push(tokio::spawn(async move {
            worker
                .run_retained_owner_work_until(
                    Instant::now() + Duration::from_secs(/*secs*/ 5),
                    move || -> anyhow::Result<usize> {
                        let _ = started.send(());
                        wait.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
                        Ok(index)
                    },
                )
                .await
        }));
        entered(start).await?;
    }
    assert_eq!(runner.worker_slots.available_permits(), 0);
    assert!(matches!(
        runner
            .run_retained_owner_work_until(Instant::now() + Duration::from_secs(/*secs*/ 1), || (),)
            .await,
        Err(AgentdIntelligenceIoErrorV1::NotStarted(
            AgentdIntelligenceProductError::Busy
        ))
    ));
    for release in &mut releases {
        release.release()?;
    }
    for (index, task) in tasks.into_iter().enumerate() {
        let actual = tokio::time::timeout(Duration::from_secs(/*secs*/ 3), task).await????;
        assert_eq!(actual, index);
    }
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    Ok(())
}

#[tokio::test]
async fn expired_retained_io_never_enters_owner_work() -> anyhow::Result<()> {
    let temp = authority_test_directory()?;
    let runner = runner(temp.path())?;
    let called = Arc::new(std::sync::atomic::AtomicBool::new(/*v*/ false));
    let worker_called = Arc::clone(&called);
    assert!(matches!(
        runner
            .run_retained_owner_work_until(Instant::now(), move || {
                worker_called.store(/*val*/ true, std::sync::atomic::Ordering::SeqCst);
            })
            .await,
        Err(AgentdIntelligenceIoErrorV1::NotStarted(
            AgentdIntelligenceProductError::TimedOut
        ))
    ));
    assert!(!called.load(std::sync::atomic::Ordering::SeqCst));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    Ok(())
}
