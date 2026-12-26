//! The generation service keeps the same original process File until its
//! actual journal/control owner stops, even when the task host is dropped.

use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

use codex_hepta_neuron::CellBackendManifestV2;
use codex_hepta_neuron::CellGenerationControlPortV2;
use codex_hepta_neuron::CellGenerationErrorV2;
use codex_hepta_neuron::CellGenerationProposalV2;
use codex_hepta_neuron::CellGenerationRequestV2;
use pretty_assertions::assert_eq;
use tokio::sync::oneshot;
use tokio::time::timeout;

use super::neuron_generation_channel_v2;
use super::test_support;
use super::test_support::Fixture;
use crate::neuron_generation_service::spawn_neuron_generation_service;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
const WATCHDOG: Duration = Duration::from_secs(/*secs*/ 5);

fn locked_writer(path: &Path) -> io::Result<Arc<File>> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?;
    file.try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(Arc::new(file))
}

fn original_writer_is_locked(path: &Path) -> io::Result<bool> {
    let probe = OpenOptions::new().read(true).write(true).open(path)?;
    match probe.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Err(TryLockError::Error(error)) => Err(error),
        Ok(()) => {
            probe.unlock()?;
            Ok(false)
        }
    }
}

struct ObservedControl {
    inner: Option<test_support::Control>,
    original_writer: Weak<File>,
    writer_path: PathBuf,
    dropped_while_writer_held: Arc<AtomicBool>,
    entered: Option<oneshot::Sender<()>>,
    release: Option<mpsc::Receiver<()>>,
    completed: Arc<AtomicBool>,
    retired: Option<oneshot::Sender<()>>,
}

impl CellGenerationControlPortV2 for ObservedControl {
    fn execute_generation(
        &mut self,
        manifest: &CellBackendManifestV2,
        request: &CellGenerationRequestV2,
    ) -> Result<CellGenerationProposalV2, CellGenerationErrorV2> {
        if let Some(entered) = self.entered.take() {
            let _ = entered.send(());
        }
        if let Some(release) = self.release.take() {
            release
                .recv_timeout(WATCHDOG)
                .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        }
        let result = self
            .inner
            .as_mut()
            .ok_or(CellGenerationErrorV2::Unavailable)?
            .execute_generation(manifest, request);
        self.completed.store(/*val*/ true, Ordering::SeqCst);
        result
    }

    fn read_generation(
        &mut self,
        request: &CellGenerationRequestV2,
    ) -> Result<Option<CellGenerationProposalV2>, CellGenerationErrorV2> {
        self.inner
            .as_mut()
            .ok_or(CellGenerationErrorV2::Unavailable)?
            .read_generation(request)
    }

    fn cancel_generation(
        &mut self,
        request: &CellGenerationRequestV2,
    ) -> Result<(), CellGenerationErrorV2> {
        self.inner
            .as_mut()
            .ok_or(CellGenerationErrorV2::Unavailable)?
            .cancel_generation(request)
    }
}

impl Drop for ObservedControl {
    fn drop(&mut self) {
        // AgentdNeuronGenerationOwnerV2 drops its real journal first. Retire
        // the actual control before observing the process File's lifetime.
        drop(self.inner.take());
        let original_alive = self.original_writer.upgrade().is_some();
        let still_locked = matches!(original_writer_is_locked(&self.writer_path), Ok(true));
        self.dropped_while_writer_held
            .store(original_alive && still_locked, Ordering::SeqCst);
        if let Some(retired) = self.retired.take() {
            let _ = retired.send(());
        }
    }
}

#[tokio::test]
async fn original_process_writer_outlives_generation_owner_destruction() -> TestResult {
    let fixture = Fixture::new().await;
    let path = fixture.directory.path().join("original-process-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let dropped_while_held = Arc::new(AtomicBool::default());
    let control = ObservedControl {
        inner: Some(fixture.control.clone()),
        original_writer: original.clone(),
        writer_path: path.clone(),
        dropped_while_writer_held: Arc::clone(&dropped_while_held),
        entered: None,
        release: None,
        completed: Arc::new(AtomicBool::default()),
        retired: None,
    };
    let (handle, bootstrap) = neuron_generation_channel_v2(
        &fixture.identity,
        fixture.journal(),
        control,
        fixture.clock(),
        /*capacity*/ 2,
    )?;
    let bootstrap = bootstrap
        .with_process_writer(Arc::clone(&writer))?
        .with_process_writer(Arc::clone(&writer))?;
    assert!(Arc::ptr_eq(
        bootstrap
            .process_writer_lifetime
            .as_ref()
            .ok_or_else(|| io::Error::other("original process writer was not retained"))?,
        &writer
    ));
    drop(writer);
    assert!(original_writer_is_locked(&path)?);
    drop(bootstrap);
    assert!(dropped_while_held.load(Ordering::SeqCst));
    assert!(original.upgrade().is_none());
    assert!(!original_writer_is_locked(&path)?);
    assert_eq!(
        handle.snapshot().await,
        Err(CellGenerationErrorV2::Unavailable)
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn task_host_drop_retains_original_writer_until_running_command_finishes() -> TestResult {
    let fixture = Fixture::new().await;
    let path = fixture.directory.path().join("original-process-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let dropped_while_held = Arc::new(AtomicBool::default());
    let completed = Arc::new(AtomicBool::default());
    let (entered, entered_rx) = oneshot::channel();
    let (release, release_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (retired, retired_rx) = oneshot::channel();
    let control = ObservedControl {
        inner: Some(fixture.control.clone()),
        original_writer: original.clone(),
        writer_path: path.clone(),
        dropped_while_writer_held: Arc::clone(&dropped_while_held),
        entered: Some(entered),
        release: Some(release_rx),
        completed: Arc::clone(&completed),
        retired: Some(retired),
    };
    let (handle, bootstrap) = neuron_generation_channel_v2(
        &fixture.identity,
        fixture.journal(),
        control,
        fixture.clock(),
        /*capacity*/ 2,
    )?;
    let bootstrap = bootstrap.with_process_writer(Arc::clone(&writer))?;
    drop(writer);
    let (mut tasks, lifetime) = test_support::host();
    spawn_neuron_generation_service(&mut tasks, bootstrap, Arc::clone(fixture.state()), lifetime)?;
    let request = test_support::request("original-writer-cancel", fixture.config.initial.clone());
    let mut caller = tokio::spawn(async move { handle.step(request).await });
    let entered = timeout(WATCHDOG, entered_rx).await;
    // Abort is cooperative: this actual synchronous owner command is still on
    // another runtime worker. The original File must survive host destruction.
    drop(tasks);
    let held_after_host_drop = original.upgrade().is_some();
    let locked_after_host_drop = original_writer_is_locked(&path);
    let release_sent = release.send(()).is_ok();
    drop(release);
    let caller_result = timeout(WATCHDOG, &mut caller).await;
    let caller_joined = matches!(&caller_result, Ok(Ok(_)));
    if caller_result.is_err() {
        caller.abort();
        let _ = caller.await;
    }
    let retired = timeout(WATCHDOG, retired_rx).await;
    let released = timeout(WATCHDOG, async {
        while original.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
    })
    .await;
    // Complete cleanup before reporting any observation failure.
    assert!(matches!(entered, Ok(Ok(()))));
    assert!(held_after_host_drop);
    assert!(locked_after_host_drop?);
    assert!(release_sent);
    assert!(caller_joined);
    assert!(matches!(retired, Ok(Ok(()))));
    assert!(completed.load(Ordering::SeqCst));
    assert!(dropped_while_held.load(Ordering::SeqCst));
    assert!(released.is_ok());
    assert!(original.upgrade().is_none());
    assert!(!original_writer_is_locked(&path)?);
    Ok(())
}
