use std::collections::VecDeque;

use pretty_assertions::assert_eq;

use super::*;

#[derive(Clone)]
struct WindowBridge {
    inner: PersistedBridge,
    windows: Arc<StdMutex<VecDeque<MatrixPersistedTurnWindow>>>,
    cursors: Arc<StdMutex<Vec<Option<String>>>>,
}

impl WindowBridge {
    fn new(inner: PersistedBridge, windows: Vec<MatrixPersistedTurnWindow>) -> Self {
        Self {
            inner,
            windows: Arc::new(StdMutex::new(windows.into())),
            cursors: Arc::new(StdMutex::new(Vec::new())),
        }
    }
}

impl MatrixRuntimeBridge for WindowBridge {
    fn ensure_room_thread<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        expected: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, RoomThreadBinding> {
        self.inner.ensure_room_thread(room, expected)
    }

    fn submit_matrix_event_on_binding<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        event: &'a MatrixEventId,
        input: Vec<UserInput>,
        binding: &'a RoomThreadBinding,
        mode: MatrixAdmissionMode,
    ) -> MatrixRuntimeFuture<'a, MatrixSubmission> {
        self.inner
            .submit_matrix_event_on_binding(room, event, input, binding, mode)
    }

    fn read_persisted_turn<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
    ) -> MatrixRuntimeFuture<'a, Option<Turn>> {
        self.inner.read_persisted_turn(binding, turn_id)
    }

    fn read_persisted_turn_window<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
        cursor: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, MatrixPersistedTurnWindow> {
        Box::pin(async move {
            // Reuse the existing fixture's concrete identity and gate checks.
            let _ = self.inner.read_persisted_turn(binding, turn_id).await?;
            self.cursors
                .lock()
                .expect("cursors")
                .push(cursor.map(str::to_owned));
            self.windows
                .lock()
                .expect("windows")
                .pop_front()
                .ok_or_else(|| {
                    MatrixBridgeError::IncompleteHistory("scripted window exhausted".to_string())
                })
        })
    }
}

#[tokio::test]
async fn later_poll_resumes_durable_progress_and_projects_only_stable_completion()
-> anyhow::Result<()> {
    let f = Fixture::new().await?;
    let bridge = WindowBridge::new(
        f.bridge.clone(),
        vec![
            MatrixPersistedTurnWindow::Pending {
                next_cursor: Some("after-1024-pages".to_string()),
            },
            MatrixPersistedTurnWindow::Complete(Box::new(f.terminal("continued history"))),
        ],
    );
    let first = MatrixRuntime::new(f.runtime.store().clone(), bridge.clone());
    let admitted = first
        .store()
        .inbox_dispatch(&f.id)
        .await?
        .expect("dispatch");
    assert_eq!(
        first.process_event(&f.id, /*now_ms*/ 5_000).await?,
        MatrixDispatchOutcome::Admitted {
            dispatch: admitted.clone()
        },
    );
    assert_eq!(first.store().inbox_dispatch(&f.id).await?, Some(admitted));
    assert!(first.store().pending_outbox(/*limit*/ 10).await?.is_empty());
    first.store().close().await;
    let store = MatrixDurableStore::open(&f.layout, MatrixDurableConfig::default()).await?;
    let resumed = MatrixRuntime::new(store, bridge.clone());
    assert!(matches!(
        tokio::time::timeout(
            Duration::from_secs(/*secs*/ 20),
            resumed.process_event(&f.id, /*now_ms*/ 5_001),
        )
        .await??,
        MatrixDispatchOutcome::Completed { .. }
    ));
    assert_eq!(
        *bridge.cursors.lock().expect("cursors"),
        vec![None, Some("after-1024-pages".to_string())]
    );
    let outbox = resumed.store().pending_outbox(/*limit*/ 10).await?;
    assert_eq!(
        outbox
            .iter()
            .map(|row| (row.kind, row.payload.clone(), row.logical_txn_count))
            .collect::<Vec<_>>(),
        vec![
            (OutboxKind::Final, b"continued history".to_vec(), 1),
            (OutboxKind::Terminal, b"completed".to_vec(), 1),
        ]
    );
    assert_eq!(f.bridge.inner.admissions(), 1);
    assert_eq!(
        resumed.store().control_snapshot().await?.active_turn_id,
        None
    );
    resumed.store().close().await;
    Ok(())
}

#[tokio::test]
async fn late_window_cannot_overwrite_a_newer_attempts_progress() -> anyhow::Result<()> {
    let f = Fixture::new().await?;
    let bridge = WindowBridge::new(
        f.bridge.clone(),
        vec![MatrixPersistedTurnWindow::Pending {
            next_cursor: Some("obsolete-progress".to_string()),
        }],
    );
    f.bridge.returned.notified().await;
    f.bridge.block.store(/*val*/ true, Ordering::SeqCst);
    let runtime = Arc::new(MatrixRuntime::new(f.runtime.store().clone(), bridge));
    let running = runtime.clone();
    let id = f.id.clone();
    let task = tokio::spawn(async move {
        running.process_event(&id, /*now_ms*/ 5_000).await
    });
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 20),
        f.bridge.entered.notified(),
    )
    .await?;
    let attempt = runtime
        .store()
        .begin_inbox_recovery(
            &f.id,
            MatrixRecoveryPurpose::Scheduled,
            /*now_ms*/ 35_001,
        )
        .await?
        .expect("newer attempt");
    let inbox = runtime.store().inbox(&f.id).await?.expect("inbox");
    let dispatch = runtime
        .store()
        .inbox_dispatch(&f.id)
        .await?
        .expect("dispatch");
    runtime
        .store()
        .advance_turn_recovery_cursor(
            &inbox,
            &dispatch,
            attempt,
            /*expected*/ None,
            Some("newer-progress"),
        )
        .await?;
    f.bridge.release.notify_one();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 20), task).await??,
        Err(MatrixRuntimeError::RecoveryPersistence(
            MatrixDurableError::Conflict
        ))
    ));
    assert_eq!(
        runtime
            .store()
            .turn_recovery_cursor(&inbox, &dispatch, attempt)
            .await?,
        Some("newer-progress".to_string())
    );
    f.assert_pending_without_output().await?;
    runtime.store().close().await;
    Ok(())
}
