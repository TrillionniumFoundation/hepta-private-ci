use super::tests::spawn_test_process;
use super::tests::spawn_test_process_with_session;
use super::*;
use codex_utils_pty::ProcessDriver;
use pretty_assertions::assert_eq;
use tokio::sync::broadcast;
use tokio::sync::oneshot;
use tokio::time::timeout;

async fn hold_process_map(
    backend: &LocalProcess,
) -> (oneshot::Sender<()>, tokio::task::JoinHandle<()>) {
    let inner = Arc::clone(&backend.inner);
    let (locked_tx, locked_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    // Retain the real publication lock on a blocking thread while the test
    // observes the exit task. Dropping release_tx on panic also releases it.
    let holder = tokio::task::spawn_blocking(move || {
        let _processes = inner.processes.blocking_lock();
        let _ = locked_tx.send(());
        let _ = release_rx.blocking_recv();
    });
    assert!(
        matches!(timeout(Duration::from_secs(1), locked_rx).await, Ok(Ok(()))),
        "process-map publication lock must be held before observing exit"
    );
    (release_tx, holder)
}

#[tokio::test]
async fn blocked_stdin_reservation_wakes_for_retained_outcome() {
    for native_exit in [Some(47), None] {
        let backend = LocalProcess::default();
        let (writer_tx, mut writer_rx) = mpsc::channel(1);
        writer_tx
            .try_send(vec![1])
            .expect("fill the original input capacity");
        let (_stdout_tx, stdout_rx) = broadcast::channel(1);
        let (_stderr_tx, stderr_rx) = broadcast::channel(1);
        let (_driver_exit_tx, driver_exit_rx) = oneshot::channel();
        let session = codex_utils_pty::spawn_from_driver(ProcessDriver {
            writer_tx,
            stdout_rx,
            stderr_rx: Some(stderr_rx),
            exit_rx: driver_exit_rx,
            terminator: None,
            writer_handle: None,
            resizer: None,
            #[cfg(windows)]
            tty: false,
        })
        .session;
        let mut process =
            spawn_test_process_with_session(&backend, "blocked-stdin-observer", session).await;
        let (custody, accepted_stdin_write_ids) = {
            let mut processes = backend.inner.processes.lock().await;
            let Some(ProcessEntry::Running(running)) = processes.get_mut(&process.process_id)
            else {
                panic!("fixture process must be running");
            };
            running.pipe_stdin = true;
            (
                Arc::clone(&running.custody),
                Arc::clone(&running.accepted_stdin_write_ids),
            )
        };
        let mut write = std::pin::pin!(backend.exec_write(WriteParams {
            process_id: process.process_id.clone(),
            chunk: vec![2].into(),
            write_id: "blocked-write".to_string(),
        }));
        let first_poll = std::future::poll_fn(|cx| {
            std::task::Poll::Ready(std::future::Future::poll(write.as_mut(), cx))
        })
        .await;
        assert!(
            first_poll.is_pending(),
            "the original full input channel must block reserve"
        );
        let (release_map, map_holder) = hold_process_map(&backend).await;
        if let Some(code) = native_exit {
            process.exit(code);
        } else {
            drop(process.exit_tx.take());
        }
        timeout(Duration::from_secs(1), async {
            while custody.observed_exit_code().is_none() && !custody.outcome_is_unknown() {
                tokio::task::yield_now().await;
            }
            process.exit_task.abort();
            assert!(
                (&mut process.exit_task)
                    .await
                    .expect_err("publisher cancelled at map lock")
                    .is_cancelled()
            );
            let response = write.as_mut().await;
            if native_exit.is_some() {
                assert_eq!(
                    response.expect("known exit closes pending input").status,
                    WriteStatus::StdinClosed
                );
            } else {
                assert!(
                    response
                        .expect_err("unknown outcome refuses pending input")
                        .message
                        .contains("indeterminate")
                );
            }
        })
        .await
        .expect("original retained-outcome observation budget");
        assert_eq!(writer_rx.try_recv().expect("original queued byte"), vec![1]);
        assert!(matches!(
            writer_rx.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));
        assert!(
            !accepted_stdin_write_ids
                .lock()
                .expect("write-ID mutex")
                .contains("blocked-write")
        );
        assert!(release_map.send(()).is_ok(), "original map holder is live");
        assert!(map_holder.await.is_ok(), "original map holder releases");
        backend.shutdown().await;
    }
}

#[tokio::test]
async fn actual_exit_fact_survives_cancelled_map_publication() {
    let backend = LocalProcess::default();
    let mut process = spawn_test_process(&backend, "cancelled-exit-publication").await;
    let (custody, accepted_stdin_write_ids, mut events) = {
        let mut processes = backend.inner.processes.lock().await;
        let Some(ProcessEntry::Running(running)) = processes.get_mut(&process.process_id) else {
            panic!("fixture process must be running");
        };
        running.pipe_stdin = true;
        (
            Arc::clone(&running.custody),
            Arc::clone(&running.accepted_stdin_write_ids),
            running.events.subscribe(),
        )
    };
    accepted_stdin_write_ids
        .lock()
        .expect("write-ID mutex")
        .remember("already-accepted".to_string());
    let (release_map, map_holder) = hold_process_map(&backend).await;
    process.exit(47);
    timeout(Duration::from_secs(1), async {
        while custody.observed_exit_code().is_none() {
            tokio::task::yield_now().await;
        }
        // The native-result receiver has consumed its value, but cannot yet
        // obtain the original process-map lock. Abort at that real await point.
        process.exit_task.abort();
        assert!(
            (&mut process.exit_task)
                .await
                .expect_err("publisher cancelled")
                .is_cancelled()
        );
    })
    .await
    .expect("original exit publication observation budget");
    assert_eq!(custody.observed_exit_code(), Some(47));
    assert!(release_map.send(()).is_ok(), "original map holder is live");
    assert!(map_holder.await.is_ok(), "original map holder releases");
    let read = backend
        .exec_read(ReadParams {
            process_id: process.process_id.clone(),
            after_seq: None,
            max_bytes: None,
            wait_ms: Some(0),
        })
        .await
        .expect("read original retained exit fact");
    assert!(read.exited);
    assert_eq!(read.exit_code, Some(47));
    assert!(!read.closed);
    assert_eq!(read.failure, None);
    let rejected = backend
        .exec_write(WriteParams {
            process_id: process.process_id.clone(),
            chunk: vec![1].into(),
            write_id: "after-observed-exit".to_string(),
        })
        .await
        .expect("the original retained exit closes new input");
    assert_eq!(rejected.status, WriteStatus::StdinClosed);
    let retried = backend
        .exec_write(WriteParams {
            process_id: process.process_id.clone(),
            chunk: vec![2].into(),
            write_id: "already-accepted".to_string(),
        })
        .await
        .expect("an already accepted write remains acknowledged without resending");
    assert_eq!(retried.status, WriteStatus::Accepted);
    let next = backend
        .custody
        .reserve(Arc::clone(&backend.inner))
        .expect("the same observed owner has released its reservation");
    drop(next);

    // The original observer cannot publish anymore. EOF must forward its real
    // retained exit before closing output, so live consumers see both facts.
    drop(process.stdout_tx);
    drop(process.stderr_tx);
    let terminal_events = timeout(Duration::from_secs(/*secs*/ 1), async {
        [
            events.recv().await.expect("retained native exit event"),
            events.recv().await.expect("output closed event"),
        ]
    })
    .await
    .expect("original output closure observation budget");
    assert_eq!(
        terminal_events,
        [
            ExecProcessEvent::Exited {
                seq: 1,
                exit_code: 47,
                sandbox_denied: Some(false),
            },
            ExecProcessEvent::Closed { seq: 2 },
        ]
    );
    let closed = backend
        .exec_read(ReadParams {
            process_id: process.process_id.clone(),
            after_seq: None,
            max_bytes: None,
            wait_ms: Some(0),
        })
        .await
        .expect("retained exit and closure share one observation");
    assert_eq!(
        closed,
        ReadResponse {
            chunks: Vec::new(),
            next_seq: 3,
            exited: true,
            exit_code: Some(47),
            closed: true,
            failure: None,
            indeterminate: None,
            sandbox_denied: false,
        }
    );
    backend.shutdown().await;
}

#[tokio::test]
async fn cancelling_before_effect_releases_only_the_unused_reservation() {
    let backend = LocalProcess::default();
    let launch = backend
        .custody
        .reserve(Arc::clone(&backend.inner))
        .expect("reserve before any backend effect");
    let task = tokio::spawn(async move {
        let _launch = launch;
        std::future::pending::<()>().await;
    });
    // A current-thread test can abort before the future's first poll. The
    // guard must already be owned by that future, rather than built inside it.
    task.abort();
    let cancelled = timeout(Duration::from_secs(1), task)
        .await
        .expect("original task cancellation budget")
        .expect_err("task cancelled");
    assert!(cancelled.is_cancelled());
    assert!(backend.inner.processes.lock().await.is_empty());
    let next = backend
        .custody
        .reserve(Arc::clone(&backend.inner))
        .expect("no effect occurred; admission remains available");
    drop(next);
}

#[tokio::test]
async fn cancelled_exit_watcher_retains_unknown_and_wakes_observers() {
    let backend = LocalProcess::default();
    let mut process = spawn_test_process(&backend, "cancelled-exit-watch").await;
    let (owner, mut wake, mut events) = {
        let processes = backend.inner.processes.lock().await;
        let Some(ProcessEntry::Running(running)) = processes.get(&process.process_id) else {
            panic!("fixture process must be running");
        };
        (
            Arc::downgrade(&running.session),
            running.wake_tx.subscribe(),
            running.events.subscribe(),
        )
    };
    process.exit_task.abort();
    timeout(Duration::from_secs(1), async {
        assert!( (&mut process.exit_task).await.expect_err("watcher cancelled").is_cancelled());
        wake.changed().await.expect("unknown outcome wakes the original reader");
        assert!(matches!(events.recv().await, Ok(ExecProcessEvent::Failed(message)) if message == custody::UNKNOWN_OUTCOME));
        let read = backend.exec_read(ReadParams {
            process_id: process.process_id.clone(), after_seq: None,
            max_bytes: None, wait_ms: Some(0),
        }).await.expect("read retained unknown process");
        assert_eq!(read.failure.as_deref(), Some(custody::UNKNOWN_OUTCOME));
        assert!(!read.exited);
        assert_eq!(read.exit_code, None);
        assert!(!read.closed);
    }).await.expect("original cancellation observation budget");
    assert!(owner.upgrade().is_some());
    assert!(
        backend
            .custody
            .reserve(Arc::clone(&backend.inner))
            .is_err()
    );
    backend.shutdown().await;
    assert!(owner.upgrade().is_some());
}

#[tokio::test]
async fn lost_exit_observation_retains_owner_and_fences_other_sessions() {
    let backend = LocalProcess::default();
    let mut process = spawn_test_process(&backend, "lost-exit-observation").await;
    let owner = {
        let processes = backend.inner.processes.lock().await;
        let Some(ProcessEntry::Running(running)) = processes.get(&process.process_id) else {
            panic!("fixture process must be running");
        };
        Arc::downgrade(&running.session)
    };
    drop(process.exit_tx.take());
    let read = tokio::time::timeout(Duration::from_secs(1), async {
        loop {
            let response = backend
                .exec_read(ReadParams {
                    process_id: process.process_id.clone(),
                    after_seq: None,
                    max_bytes: None,
                    wait_ms: Some(10),
                })
                .await
                .expect("retained read");
            if response.indeterminate.is_some() {
                break response;
            }
        }
    })
    .await
    .expect("failure observation budget");
    assert_eq!(read.failure, None);
    assert_eq!(
        read.indeterminate.map(|status| status.reason),
        Some(ExecIndeterminateReason::ExitObservationLost)
    );
    assert!(!read.exited);
    assert_eq!(read.exit_code, None);
    assert!(!read.closed);
    let (tx, _rx) = mpsc::channel(16);
    let second = LocalProcess::with_runtime_paths_and_custody(
        RpcNotificationSender::new(tx),
        ExecServerTelemetry::default(),
        None,
        Arc::clone(&backend.custody),
    );
    assert!(
        second
            .custody
            .reserve(Arc::clone(&second.inner))
            .is_err()
    );
    backend.shutdown().await;
    assert!(owner.upgrade().is_some());
    assert!(
        backend
            .inner
            .processes
            .lock()
            .await
            .contains_key(&process.process_id)
    );
    assert!(
        second
            .custody
            .reserve(Arc::clone(&second.inner))
            .is_err()
    );
}

#[tokio::test]
async fn actual_exit_releases_only_its_original_registry_reservation() {
    let backend = LocalProcess::default();
    let mut first = spawn_test_process(&backend, "confirmed-exit").await;
    let mut second = spawn_test_process(&backend, "unknown-exit").await;
    drop(second.exit_tx.take());
    first.exit(23);
    tokio::time::timeout(Duration::from_secs(1), async {
        loop {
            let first_read = backend
                .exec_read(ReadParams {
                    process_id: first.process_id.clone(),
                    after_seq: None,
                    max_bytes: None,
                    wait_ms: Some(10),
                })
                .await
                .expect("first read");
            let second_read = backend
                .exec_read(ReadParams {
                    process_id: second.process_id.clone(),
                    after_seq: None,
                    max_bytes: None,
                    wait_ms: Some(10),
                })
                .await
                .expect("second read");
            if first_read.exited && second_read.indeterminate.is_some() {
                assert_eq!(first_read.exit_code, Some(23));
                assert!(!second_read.exited);
                assert!(!second_read.closed);
                break;
            }
        }
    })
    .await
    .expect("exit observation fixture budget");
    assert!(
        backend
            .custody
            .reserve(Arc::clone(&backend.inner))
            .is_err()
    );
    backend.shutdown().await;
}

#[tokio::test]
async fn final_server_registry_releases_no_reference_cycle_after_unknown_cleanup() {
    use std::sync::atomic::AtomicUsize;

    let backend = LocalProcess::default();
    let (writer_tx, _writer_rx) = mpsc::channel(1);
    let (stdout_tx, stdout_rx) = broadcast::channel(1);
    let (stderr_tx, stderr_rx) = broadcast::channel(1);
    let (driver_exit_tx, driver_exit_rx) = oneshot::channel();
    let terminations = Arc::new(AtomicUsize::new(0));
    let termination_observer = Arc::clone(&terminations);
    let session = codex_utils_pty::spawn_from_driver(ProcessDriver {
        writer_tx,
        stdout_rx,
        stderr_rx: Some(stderr_rx),
        exit_rx: driver_exit_rx,
        terminator: Some(Box::new(move || {
            termination_observer.fetch_add(1, Ordering::SeqCst);
        })),
        writer_handle: None,
        resizer: None,
        #[cfg(windows)]
        tty: false,
    })
    .session;
    let mut process =
        spawn_test_process_with_session(&backend, "final-server-owner", session).await;
    let registry = Arc::downgrade(&backend.custody);
    let original_map = Arc::downgrade(&backend.inner);
    let owner = {
        let processes = backend.inner.processes.lock().await;
        let Some(ProcessEntry::Running(running)) = processes.get(&process.process_id) else {
            panic!("fixture process must be running");
        };
        Arc::downgrade(&running.session)
    };
    drop(process.exit_tx.take());
    timeout(Duration::from_secs(1), &mut process.exit_task)
        .await
        .expect("original observation-loss budget")
        .expect("typed observer completes");
    backend.shutdown().await;
    assert!(registry.upgrade().is_some());
    assert!(original_map.upgrade().is_some());
    assert!(owner.upgrade().is_some());
    assert_eq!(terminations.load(Ordering::SeqCst), 1);
    assert!(
        backend
            .custody
            .reserve(Arc::clone(&backend.inner))
            .is_err()
    );

    // Only ending the final real server owner releases its retained maps.
    // A session shutdown above did not clear the admission fence.
    drop(backend);
    assert!(registry.upgrade().is_none());
    assert_eq!(terminations.load(Ordering::SeqCst), 1);
    drop(process);
    drop(driver_exit_tx);
    drop(stdout_tx);
    drop(stderr_tx);
    timeout(Duration::from_secs(1), async {
        while original_map.upgrade().is_some() || owner.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("no registry/map/custody reference cycle remains");
    assert_eq!(terminations.load(Ordering::SeqCst), 1);
}
