use std::io;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use anyhow::Result;
use pretty_assertions::assert_eq;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use super::publish_native_exit;
use crate::ProcessCleanupCustody;
use crate::ProcessCleanupObservation;
use crate::ProcessHandle;
use crate::ProcessSignal;
use crate::process::ChildTerminator;

#[derive(Default)]
struct OwnerCounts {
    kills: AtomicUsize,
    observations: AtomicUsize,
    custody_drops: AtomicUsize,
    cleanup_observed: AtomicBool,
}

struct CountingTerminator(Arc<OwnerCounts>);

impl ChildTerminator for CountingTerminator {
    fn signal(&mut self, signal: ProcessSignal) -> io::Result<()> {
        Err(crate::process::unsupported_signal(signal))
    }

    fn kill(&mut self) -> io::Result<()> {
        self.0.kills.fetch_add(1, Ordering::SeqCst);
        Ok(())
    }
}

struct RetainedCustody(Arc<OwnerCounts>);

impl ProcessCleanupCustody for RetainedCustody {
    fn observe_cleanup(&self) -> io::Result<ProcessCleanupObservation> {
        self.0.observations.fetch_add(1, Ordering::SeqCst);
        Ok(if self.0.cleanup_observed.load(Ordering::SeqCst) {
            ProcessCleanupObservation::OwnerTerminated {
                owner_exit_code: Some(91),
            }
        } else {
            ProcessCleanupObservation::NoTerminalObservation
        })
    }
}

impl Drop for RetainedCustody {
    fn drop(&mut self) {
        self.0.custody_drops.fetch_add(1, Ordering::SeqCst);
    }
}

struct Fixture {
    session: ProcessHandle,
    exit_rx: oneshot::Receiver<i32>,
    finished_rx: oneshot::Receiver<()>,
    echo_rx: mpsc::Receiver<Vec<u8>>,
    counts: Arc<OwnerCounts>,
    retained_custody: Weak<RetainedCustody>,
}

fn native_waiter_fixture(observed_exit: io::Result<i32>) -> Result<Fixture> {
    let counts = Arc::new(OwnerCounts::default());
    let (writer_tx, mut writer_rx) = mpsc::channel::<Vec<u8>>(1);
    let (echo_tx, echo_rx) = mpsc::channel(1);
    let writer_handle = tokio::spawn(async move {
        while let Some(bytes) = writer_rx.recv().await {
            if echo_tx.send(bytes).await.is_err() {
                break;
            }
        }
    });
    let reader_handle = tokio::spawn(std::future::pending::<()>());
    let (exit_tx, exit_rx) = oneshot::channel();
    let (finished_tx, finished_rx) = oneshot::channel();
    let exit_status = Arc::new(AtomicBool::new(false));
    let exit_code = Arc::new(Mutex::new(None));
    let wait_exit_status = Arc::clone(&exit_status);
    let wait_exit_code = Arc::clone(&exit_code);
    let wait_handle = tokio::spawn(async move {
        publish_native_exit(observed_exit, &wait_exit_status, &wait_exit_code, exit_tx);
        let _ = finished_tx.send(());
    });
    let session = ProcessHandle::new(
        writer_tx,
        Box::new(CountingTerminator(Arc::clone(&counts))),
        reader_handle,
        Vec::new(),
        writer_handle,
        wait_handle,
        exit_status,
        exit_code,
        /*pty_handles*/ None,
        /*resizer*/ None,
    );
    let custody = Arc::new(RetainedCustody(Arc::clone(&counts)));
    let retained_custody = Arc::downgrade(&custody);
    session.retain_cleanup_custody(custody)?;
    Ok(Fixture {
        session,
        exit_rx,
        finished_rx,
        echo_rx,
        counts,
        retained_custody,
    })
}

#[tokio::test]
async fn failed_native_wait_keeps_unknown_and_the_original_cleanup_owner() -> Result<()> {
    let mut fixture = native_waiter_fixture(Err(io::Error::other("native wait failed")))?;
    assert!(
        tokio::time::timeout(Duration::from_secs(2), &mut fixture.exit_rx)
            .await?
            .is_err()
    );
    tokio::time::timeout(Duration::from_secs(2), &mut fixture.finished_rx).await??;
    assert!(!fixture.session.has_exited());
    assert_eq!(fixture.session.exit_code(), None);
    assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.counts.custody_drops.load(Ordering::SeqCst), 0);
    assert!(fixture.retained_custody.upgrade().is_some());

    fixture
        .session
        .writer_sender()
        .send(b"same retained writer".to_vec())
        .await?;
    assert_eq!(
        tokio::time::timeout(Duration::from_secs(2), fixture.echo_rx.recv()).await?,
        Some(b"same retained writer".to_vec())
    );
    assert_eq!(
        fixture.session.observe_cleanup()?,
        Some(ProcessCleanupObservation::NoTerminalObservation)
    );
    fixture.session.request_terminate();
    fixture.session.request_terminate();
    assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 1);
    assert!(fixture.retained_custody.upgrade().is_some());

    fixture
        .counts
        .cleanup_observed
        .store(true, Ordering::SeqCst);
    assert_eq!(
        fixture.session.observe_cleanup()?,
        Some(ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(91),
        })
    );
    assert_eq!(fixture.counts.observations.load(Ordering::SeqCst), 2);
    assert!(!fixture.session.has_exited());
    assert_eq!(fixture.session.exit_code(), None);
    drop(fixture.session);
    assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.counts.custody_drops.load(Ordering::SeqCst), 1);
    assert!(fixture.retained_custody.upgrade().is_none());
    Ok(())
}

#[tokio::test]
async fn successful_native_wait_preserves_the_exact_exit_code() -> Result<()> {
    for code in [0, 23, -1] {
        let mut fixture = native_waiter_fixture(Ok(code))?;
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(2), &mut fixture.exit_rx).await??,
            code
        );
        tokio::time::timeout(Duration::from_secs(2), &mut fixture.finished_rx).await??;
        assert!(fixture.session.has_exited());
        assert_eq!(fixture.session.exit_code(), Some(code));
        assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 0);
        assert!(fixture.retained_custody.upgrade().is_some());
        drop(fixture.session);
        assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.counts.custody_drops.load(Ordering::SeqCst), 1);
        assert!(fixture.retained_custody.upgrade().is_none());
    }
    Ok(())
}

#[tokio::test]
async fn a_dropped_exit_receiver_does_not_erase_observed_native_exit() -> Result<()> {
    let mut fixture = native_waiter_fixture(Ok(41))?;
    drop(fixture.exit_rx);
    tokio::time::timeout(Duration::from_secs(2), &mut fixture.finished_rx).await??;
    assert!(fixture.session.has_exited());
    assert_eq!(fixture.session.exit_code(), Some(41));
    assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 0);
    assert!(fixture.retained_custody.upgrade().is_some());
    drop(fixture.session);
    assert_eq!(fixture.counts.kills.load(Ordering::SeqCst), 1);
    assert!(fixture.retained_custody.upgrade().is_none());
    Ok(())
}
