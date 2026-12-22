use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_matrix_protocol::MATRIX_SYNC_MUTATION_SCHEMA_VERSION_V2;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

use super::*;

#[derive(Clone)]
struct PersistedBridge {
    inner: FakeRuntimeBridge,
    history: Arc<StdMutex<Option<Turn>>>,
    operation: Arc<Semaphore>,
    block: Arc<AtomicBool>,
    incomplete: Arc<AtomicBool>,
    reads: Arc<AtomicUsize>,
    entered: Arc<Notify>,
    release: Arc<Notify>,
    returned: Arc<Notify>,
}

impl PersistedBridge {
    fn new() -> Self {
        Self {
            inner: FakeRuntimeBridge::new(agent_id()),
            history: Arc::new(StdMutex::new(None)),
            operation: Arc::new(Semaphore::new(1)),
            block: Arc::new(AtomicBool::new(false)),
            incomplete: Arc::new(AtomicBool::new(false)),
            reads: Arc::new(AtomicUsize::new(0)),
            entered: Arc::new(Notify::new()),
            release: Arc::new(Notify::new()),
            returned: Arc::new(Notify::new()),
        }
    }

    fn set_history(&self, turn: Turn) {
        *self.history.lock().expect("history") = Some(turn);
    }
}

impl MatrixRuntimeBridge for PersistedBridge {
    fn uses_canonical_persisted_turns(&self) -> bool {
        true
    }

    fn ensure_room_thread<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        expected: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, RoomThreadBinding> {
        Box::pin(async move {
            let _operation = self.operation.acquire().await.expect("bridge gate");
            self.inner.ensure_room_thread(room, expected).await
        })
    }

    fn submit_matrix_event_on_binding<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        event: &'a MatrixEventId,
        input: Vec<UserInput>,
        binding: &'a RoomThreadBinding,
        mode: MatrixAdmissionMode,
    ) -> MatrixRuntimeFuture<'a, MatrixSubmission> {
        Box::pin(async move {
            let _operation = self.operation.acquire().await.expect("bridge gate");
            self.inner
                .submit_matrix_event_on_binding(room, event, input, binding, mode)
                .await
        })
    }

    fn read_persisted_turn<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
    ) -> MatrixRuntimeFuture<'a, Option<Turn>> {
        Box::pin(async move {
            assert_eq!(binding.project_id, "app-server-project-runtime-room");
            assert_eq!(binding.thread_id, "thread-matrix-room");
            assert_eq!(turn_id, "turn-1");
            let operation = self.operation.acquire().await.expect("bridge gate");
            self.reads.fetch_add(1, Ordering::SeqCst);
            let history = self.history.lock().expect("history").clone();
            if self.block.load(Ordering::SeqCst) {
                self.entered.notify_one();
                self.release.notified().await;
            }
            drop(operation);
            self.returned.notify_one();
            if self.incomplete.load(Ordering::SeqCst) {
                return Err(MatrixBridgeError::IncompleteHistory(
                    "incomplete page evidence".to_string(),
                ));
            }
            Ok(history)
        })
    }
}

struct Fixture {
    runtime: Arc<MatrixRuntime<PersistedBridge>>,
    bridge: PersistedBridge,
    layout: HeptaAgentLayout,
    id: MatrixEventId,
    _temp: TempDir,
}

impl Fixture {
    async fn new() -> anyhow::Result<Self> {
        let temp = TempDir::new()?;
        let layout = layout(&temp, &agent_id());
        let store = open_bound_store(&layout).await?;
        let bridge = PersistedBridge::new();
        let id = event_id("$persisted-terminal");
        store
            .ingest_inbox(&text_inbox(
                id.clone(),
                br#"{"msgtype":"m.text","body":"recover exactly"}"#,
            ))
            .await?;
        let runtime = Arc::new(MatrixRuntime::new(store, bridge.clone()));
        assert!(matches!(
            runtime.process_event(&id, 20).await?,
            MatrixDispatchOutcome::Queued { .. }
        ));
        bridge.inner.admit(
            &client_user_message_id(&agent_id(), &room_id(), &id),
            "turn-1",
        );
        assert!(matches!(
            runtime.process_event(&id, 30).await?,
            MatrixDispatchOutcome::Admitted { .. }
        ));
        runtime
            .store()
            .record_turn_started("thread-matrix-room", "turn-1", 40)
            .await?;
        Ok(Self {
            runtime,
            bridge,
            layout,
            id,
            _temp: temp,
        })
    }

    fn terminal(&self, text: &str) -> Turn {
        Turn {
            id: "turn-1".to_string(),
            items: vec![
                ThreadItem::UserMessage {
                    id: "canonical-user-message".to_string(),
                    client_id: Some(client_user_message_id(&agent_id(), &room_id(), &self.id)),
                    content: vec![UserInput::Text {
                        text: "recover exactly".to_string(),
                        text_elements: vec![],
                    }],
                },
                ThreadItem::AgentMessage {
                    id: "agent-message-1".to_string(),
                    text: text.to_string(),
                    phase: None,
                    memory_citation: None,
                    delivery: None,
                },
            ],
            items_view: TurnItemsView::Full,
            status: TurnStatus::Completed,
            error: None,
            started_at: Some(1),
            completed_at: Some(2),
            duration_ms: Some(1_000),
        }
    }

    async fn blocked_recovery(
        &self,
    ) -> anyhow::Result<tokio::task::JoinHandle<Result<MatrixDispatchOutcome, MatrixRuntimeError>>>
    {
        // Drain the fixture's earlier read-return notification before testing
        // the newly blocked read's release order.
        self.bridge.returned.notified().await;
        self.bridge.block.store(true, Ordering::SeqCst);
        let runtime = self.runtime.clone();
        let id = self.id.clone();
        let task = tokio::spawn(async move { runtime.process_event(&id, 5_000).await });
        tokio::time::timeout(Duration::from_secs(20), self.bridge.entered.notified()).await?;
        Ok(task)
    }

    async fn assert_pending_without_output(&self) -> anyhow::Result<()> {
        assert!(self.runtime.store().pending_outbox(10).await?.is_empty());
        assert_eq!(
            self.runtime
                .store()
                .inbox_dispatch(&self.id)
                .await?
                .expect("dispatch")
                .state,
            InboxDispatchState::Admitted
        );
        assert_eq!(self.bridge.inner.admissions(), 1);
        Ok(())
    }

    async fn retire_input(&self) -> anyhow::Result<()> {
        let batch = MatrixSyncBatchV2 {
            schema_version: MATRIX_SYNC_MUTATION_SCHEMA_VERSION_V2,
            operation_id: "leave-during-persisted-read".to_string(),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            expected_next_batch: None,
            next_batch: "after-leave".to_string(),
            observed_at_ms: 5_001,
            mutations: vec![MatrixSyncMutationV2 {
                source_event_id: event_id("$leave"),
                room_id: room_id(),
                sender: MatrixUserId::parse("@owner:example.test")?,
                transaction_id: None,
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: 5_001,
                received_at_ms: 5_001,
                body: MatrixSyncMutationBodyV2::RoomLeave {
                    departed_user_id: MatrixUserId::parse("@agent:example.test")?,
                },
            }],
        };
        // Room leave retires visibility. Active redaction has a separate
        // qualified quarantine contract, covered by the dedicated test below.
        let result = self
            .runtime
            .store()
            .apply_sync_decision_v2(&MatrixSyncDecisionV2::Commit { batch })
            .await?;
        assert!(matches!(
            result,
            codex_hepta_matrix_protocol::MatrixSyncResultV2::Committed { outcomes, .. }
                if outcomes.len() == 1
                    && outcomes[0].disposition
                        == codex_hepta_matrix_protocol::MatrixSyncMutationDispositionV2::Applied
        ));
        assert!(self.runtime.store().inbox(&self.id).await?.is_none());
        Ok(())
    }

    async fn rebind_after_room_leave(&self) -> anyhow::Result<()> {
        let draft = RoomBindingDraft {
            room_id: room_id(),
            agent_user_id: MatrixUserId::parse("@agent:example.test")?,
            expected_revision: Some(1),
            generation: 2,
            changed_at_ms: 5_001,
        };
        // Active input prevents a generation change. A committed room leave
        // removes the old generation's actionable rows before the real CAS.
        assert!(matches!(
            self.runtime.store().bind_room(&draft).await,
            Err(MatrixDurableError::Conflict)
        ));
        self.retire_input().await?;
        let rebound = self.runtime.store().bind_room(&draft).await?;
        assert_eq!(rebound.revision, 2);
        assert_eq!(rebound.generation, 2);
        assert_eq!(rebound.owner_agent_id, agent_id());
        assert!(self.runtime.store().inbox(&self.id).await?.is_none());
        Ok(())
    }
}

#[tokio::test]
async fn missed_terminal_is_recovered_after_restart_without_new_admission() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("agent-a-network-recovered"));
    let control_before = fixture.runtime.store().control_snapshot().await?;
    fixture.runtime.store().close().await;
    let reopened =
        MatrixDurableStore::open(&fixture.layout, MatrixDurableConfig::default()).await?;
    let runtime = MatrixRuntime::new(reopened, fixture.bridge.clone());
    let outcome = tokio::time::timeout(Duration::from_secs(20), async {
        loop {
            let report = runtime.recover_pending(1, 5_000).await?;
            assert_eq!(report.deferred, 0);
            assert_eq!(report.quarantined, 0);
            if let Some(outcome) = report.outcomes.into_iter().next() {
                return Ok::<_, anyhow::Error>(outcome);
            }
            // Only a no-progress cooperative yield is continued, never a
            // failed admission or an ambiguous external operation.
            assert!(report.budget_exhausted);
            tokio::task::yield_now().await;
        }
    })
    .await??;
    assert!(matches!(outcome, MatrixDispatchOutcome::Completed { .. }));
    let outbox = runtime.store().pending_outbox(10).await?;
    assert_eq!(
        outbox
            .iter()
            .map(|row| (row.kind, row.payload.clone(), row.logical_txn_count))
            .collect::<Vec<_>>(),
        vec![
            (OutboxKind::Final, b"agent-a-network-recovered".to_vec(), 1),
            (OutboxKind::Terminal, b"completed".to_vec(), 1)
        ]
    );
    assert_eq!(
        outbox[0].stable_txn_id,
        transaction_id(
            &outbox_id(
                &agent_id(),
                &room_id(),
                "thread-matrix-room",
                "turn-1",
                "agent-message-1",
                "agent_message"
            ),
            1
        )?
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&fixture.id)
            .await?
            .expect("inbox")
            .state,
        InboxState::Processed
    );
    let control_after = runtime.store().control_snapshot().await?;
    assert_eq!(control_after.active_turn_id, None);
    assert_eq!(control_after.cursor, control_before.cursor + 1);
    assert!(
        runtime
            .recover_pending(10, 6_000)
            .await?
            .outcomes
            .is_empty()
    );
    assert!(matches!(
        runtime.process_event(&fixture.id, 6_001).await?,
        MatrixDispatchOutcome::Completed { .. }
    ));
    assert_eq!(runtime.store().pending_outbox(10).await?, outbox);
    assert_eq!(runtime.store().control_snapshot().await?, control_after);
    assert_eq!(fixture.bridge.inner.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn recovered_output_replays_each_durable_prefix_without_new_revision() -> anyhow::Result<()> {
    for prefix in 0..=3 {
        let fixture = Fixture::new().await?;
        let mut turn = fixture.terminal("first final");
        turn.items.push(ThreadItem::AgentMessage {
            id: "agent-message-2".to_string(),
            text: "second final".to_string(),
            phase: None,
            memory_citation: None,
            delivery: None,
        });
        let dispatch = fixture
            .runtime
            .store()
            .inbox_dispatch(&fixture.id)
            .await?
            .expect("dispatch");
        let events = [
            ProjectableEvent::Final {
                thread_id: "thread-matrix-room".to_string(),
                turn_id: "turn-1".to_string(),
                item_id: "agent-message-1".to_string(),
                text: "first final".to_string(),
            },
            ProjectableEvent::Final {
                thread_id: "thread-matrix-room".to_string(),
                turn_id: "turn-1".to_string(),
                item_id: "agent-message-2".to_string(),
                text: "second final".to_string(),
            },
            ProjectableEvent::Terminal {
                thread_id: "thread-matrix-room".to_string(),
                turn_id: "turn-1".to_string(),
                status: "completed",
            },
        ];
        for event in events.iter().take(prefix) {
            fixture
                .runtime
                .enqueue_projection(&dispatch, event, 50)
                .await?;
        }
        let old = fixture.runtime.store().pending_outbox(10).await?;
        fixture.runtime.store().close().await;
        fixture.bridge.set_history(turn);
        let store =
            MatrixDurableStore::open(&fixture.layout, MatrixDurableConfig::default()).await?;
        let runtime = MatrixRuntime::new(store, fixture.bridge.clone());
        assert!(matches!(
            runtime.process_event(&fixture.id, 5_000).await?,
            MatrixDispatchOutcome::Completed { .. }
        ));
        let rows = runtime.store().pending_outbox(10).await?;
        assert_eq!(
            rows.iter()
                .map(|row| (row.kind, row.payload.clone(), row.logical_txn_count))
                .collect::<Vec<_>>(),
            vec![
                (OutboxKind::Final, b"first final".to_vec(), 1),
                (OutboxKind::Final, b"second final".to_vec(), 1),
                (OutboxKind::Terminal, b"completed".to_vec(), 1),
            ]
        );
        assert_eq!(&rows[..prefix], old.as_slice());
        let control = runtime.store().control_snapshot().await?;
        assert!(matches!(
            runtime.process_event(&fixture.id, 6_000).await?,
            MatrixDispatchOutcome::Completed { .. }
        ));
        assert_eq!(runtime.store().pending_outbox(10).await?, rows);
        assert_eq!(runtime.store().control_snapshot().await?, control);
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn persisted_input_turn_and_completeness_mismatches_leave_input_pending() -> anyhow::Result<()>
{
    for mutation in 0..5 {
        let fixture = Fixture::new().await?;
        let mut turn = fixture.terminal("must not project");
        match mutation {
            0 => {
                if let ThreadItem::UserMessage { client_id, .. } = &mut turn.items[0] {
                    *client_id = Some("other-client".to_string());
                }
            }
            1 => {
                if let ThreadItem::UserMessage { content, .. } = &mut turn.items[0] {
                    content.push(UserInput::Text {
                        text: "extra ordered input".to_string(),
                        text_elements: vec![],
                    });
                }
            }
            2 => turn.id = "different-turn".to_string(),
            3 => turn.items.push(turn.items[0].clone()),
            4 => turn.items_view = TurnItemsView::Summary,
            _ => unreachable!(),
        }
        fixture.bridge.set_history(turn);
        assert!(matches!(
            fixture.runtime.process_event(&fixture.id, 5_000).await,
            Err(MatrixRuntimeError::IdentityConflict)
        ));
        fixture.assert_pending_without_output().await?;
        fixture.runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn normalized_interruption_without_persisted_completion_stays_pending() -> anyhow::Result<()>
{
    let fixture = Fixture::new().await?;
    let mut turn = fixture.terminal("not terminal evidence");
    turn.status = TurnStatus::Interrupted;
    turn.completed_at = None;
    fixture.bridge.set_history(turn.clone());
    assert!(matches!(
        fixture.runtime.process_event(&fixture.id, 5_000).await?,
        MatrixDispatchOutcome::Admitted { .. }
    ));
    turn.status = TurnStatus::InProgress;
    turn.completed_at = Some(2);
    fixture.bridge.set_history(turn);
    assert!(matches!(
        fixture.runtime.process_event(&fixture.id, 6_000).await?,
        MatrixDispatchOutcome::Admitted { .. }
    ));
    fixture.assert_pending_without_output().await?;
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn persisted_failed_and_interrupted_terminals_keep_their_actual_status() -> anyhow::Result<()>
{
    for (status, payload) in [
        (TurnStatus::Failed, b"failed".as_slice()),
        (TurnStatus::Interrupted, b"interrupted".as_slice()),
    ] {
        let fixture = Fixture::new().await?;
        let mut turn = fixture.terminal("");
        turn.status = status;
        fixture.bridge.set_history(turn);
        assert!(matches!(
            fixture.runtime.process_event(&fixture.id, 5_000).await?,
            MatrixDispatchOutcome::Completed { .. }
        ));
        let rows = fixture.runtime.store().pending_outbox(10).await?;
        assert_eq!(
            rows.iter()
                .map(|row| (row.kind, row.payload.as_slice(), row.logical_txn_count))
                .collect::<Vec<_>>(),
            vec![(OutboxKind::Terminal, payload, 1)]
        );
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        fixture.runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn binding_change_during_history_read_rejects_every_recovered_output() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("stale binding"));
    let recovery = fixture.blocked_recovery().await?;
    let admission = fixture
        .runtime
        .operation
        .try_acquire()
        .expect("Admission released before read");
    drop(admission);
    fixture.rebind_after_room_leave().await?;
    fixture.bridge.release.notify_one();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(20), recovery).await??,
        Err(MatrixRuntimeError::IdentityConflict)
    ));
    fixture.assert_pending_without_output().await?;
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn visible_input_change_during_history_read_rejects_projection() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("retired input"));
    let recovery = fixture.blocked_recovery().await?;
    fixture.retire_input().await?;
    fixture.bridge.release.notify_one();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(20), recovery).await??,
        Err(MatrixRuntimeError::IdentityConflict)
    ));
    fixture.assert_pending_without_output().await?;
    assert!(fixture.runtime.store().inbox(&fixture.id).await?.is_none());
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn live_completion_wins_while_history_read_is_pending() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("older history observation"));
    let recovery = fixture.blocked_recovery().await?;
    fixture
        .runtime
        .project_app_server_event(&final_event("live final"), 5_001)
        .await?;
    fixture
        .runtime
        .store()
        .record_turn_completed("thread-matrix-room", "turn-1", 5_002)
        .await?;
    fixture
        .runtime
        .project_app_server_event(&completed_event(), 5_002)
        .await?;
    let outbox = fixture.runtime.store().pending_outbox(10).await?;
    let control = fixture.runtime.store().control_snapshot().await?;
    fixture.bridge.release.notify_one();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(20), recovery).await???,
        MatrixDispatchOutcome::Completed { .. }
    ));
    assert_eq!(fixture.runtime.store().pending_outbox(10).await?, outbox);
    assert_eq!(fixture.runtime.store().control_snapshot().await?, control);
    assert_eq!(outbox[0].payload, b"live final");
    assert_eq!(fixture.bridge.inner.admissions(), 1);
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn history_read_releases_gates_before_waiting_for_projection() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("gate-safe final"));
    let projection = fixture.runtime.projection.acquire().await?;
    let recovery = fixture.blocked_recovery().await?;
    fixture.bridge.release.notify_one();
    tokio::time::timeout(Duration::from_secs(20), fixture.bridge.returned.notified()).await?;
    let admission = fixture
        .runtime
        .operation
        .try_acquire()
        .expect("no Admission to Projection inversion");
    let bridge = fixture
        .bridge
        .operation
        .try_acquire()
        .expect("bridge released before Projection");
    assert!(!recovery.is_finished());
    drop(bridge);
    drop(admission);
    drop(projection);
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(20), recovery).await???,
        MatrixDispatchOutcome::Completed { .. }
    ));
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn late_attempt_cannot_enqueue_or_settle_a_newer_attempt() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture.bridge.set_history(fixture.terminal("late attempt"));
    let recovery = fixture.blocked_recovery().await?;
    let newer = fixture
        .runtime
        .store()
        .begin_inbox_recovery(&fixture.id, MatrixRecoveryPurpose::Scheduled, 35_001)
        .await?
        .expect("newer attempt");
    fixture
        .runtime
        .store()
        .finish_inbox_recovery(
            &fixture.id,
            newer,
            codex_hepta_matrix_store::MatrixRecoveryDisposition::Ready,
            35_001,
        )
        .await?;
    fixture.bridge.release.notify_one();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(20), recovery).await??,
        Err(MatrixRuntimeError::RecoveryPersistence(
            MatrixDurableError::Conflict
        ))
    ));
    fixture.assert_pending_without_output().await?;
    assert_eq!(
        fixture
            .runtime
            .store()
            .due_inbox_recovery(10, 35_002)
            .await?,
        vec![fixture.id.clone()]
    );
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn every_durable_prefix_rechecks_input_binding_and_running_attempt() -> anyhow::Result<()> {
    for mutation in 0..3 {
        let fixture = Fixture::new().await?;
        let inbox = fixture
            .runtime
            .store()
            .inbox(&fixture.id)
            .await?
            .expect("inbox");
        let dispatch = fixture
            .runtime
            .store()
            .inbox_dispatch(&fixture.id)
            .await?
            .expect("dispatch");
        let attempt = fixture
            .runtime
            .store()
            .begin_inbox_recovery(&fixture.id, MatrixRecoveryPurpose::Scheduled, 5_000)
            .await?
            .expect("running attempt");
        let first = ProjectableEvent::Final {
            thread_id: "thread-matrix-room".to_string(),
            turn_id: "turn-1".to_string(),
            item_id: "agent-message-1".to_string(),
            text: "already persisted prefix".to_string(),
        };
        fixture
            .runtime
            .enqueue_projection_inner(&dispatch, &first, 5_000, Some((&inbox, attempt)))
            .await?;
        let prefix = fixture.runtime.store().pending_outbox(10).await?;
        assert_eq!(prefix.len(), 1);
        match mutation {
            0 => fixture.retire_input().await?,
            1 => {
                fixture.rebind_after_room_leave().await?;
            }
            2 => {
                let newer = fixture
                    .runtime
                    .store()
                    .begin_inbox_recovery(&fixture.id, MatrixRecoveryPurpose::Scheduled, 35_001)
                    .await?
                    .expect("newer attempt");
                assert!(newer > attempt);
            }
            _ => unreachable!(),
        }
        let terminal = ProjectableEvent::Terminal {
            thread_id: "thread-matrix-room".to_string(),
            turn_id: "turn-1".to_string(),
            status: "completed",
        };
        // The legal generation change first retires the old input. Recovered
        // prefixes reject that stale input before reaching the binding check.
        let expected_error = MatrixDurableError::Conflict;
        if mutation == 1 {
            // The original stale-binding AccessDenied oracle remains on a
            // fresh terminal projection, where no historical duplicate exists.
            assert!(matches!(
                fixture
                    .runtime
                    .enqueue_projection(&dispatch, &terminal, 5_002)
                    .await,
                Err(MatrixRuntimeError::StoreOperation {
                    source: MatrixDurableError::AccessDenied,
                    ..
                })
            ));
        }
        // Even replaying a previous prefix cannot authorize a fresh mutation
        // after input retirement, a new room generation, or attempt replacement.
        for event in [&first, &terminal] {
            assert!(matches!(
                fixture
                    .runtime
                    .enqueue_projection_inner(&dispatch, event, 5_002, Some((&inbox, attempt)),)
                    .await,
                Err(MatrixRuntimeError::StoreOperation { source, .. }) if source == expected_error
            ));
        }
        assert!(matches!(
            fixture
                .runtime
                .store()
                .complete_recovered_inbox_dispatch(&inbox, &dispatch, attempt, 5_002,)
                .await,
            Err(error) if error == expected_error
        ));
        let rows = fixture.runtime.store().pending_outbox(10).await?;
        // A room leave may revoke the already-written prefix under the existing
        // store policy. It must not introduce a terminal or a new revision.
        assert!(rows.len() <= 1);
        for row in rows {
            assert_eq!(row.outbox_id, prefix[0].outbox_id);
            assert_eq!(row.stable_txn_id, prefix[0].stable_txn_id);
            assert_eq!(row.logical_txn_count, 1);
            assert_eq!(row.kind, OutboxKind::Final);
        }
        assert_eq!(
            fixture
                .runtime
                .store()
                .inbox_dispatch(&fixture.id)
                .await?
                .expect("dispatch")
                .state,
            InboxDispatchState::Admitted
        );
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        fixture.runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn recovered_completion_does_not_clear_a_newer_control_turn() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("old turn complete"));
    fixture
        .runtime
        .store()
        .record_turn_started("thread-newer", "turn-newer", 41)
        .await?;
    let control = fixture.runtime.store().control_snapshot().await?;
    assert!(matches!(
        fixture.runtime.process_event(&fixture.id, 5_000).await?,
        MatrixDispatchOutcome::Completed { .. }
    ));
    assert_eq!(fixture.runtime.store().control_snapshot().await?, control);
    assert_eq!(fixture.runtime.store().pending_outbox(10).await?.len(), 2);
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn incomplete_history_delays_the_same_attempt_without_readmitting_input() -> anyhow::Result<()>
{
    let fixture = Fixture::new().await?;
    fixture.bridge.incomplete.store(true, Ordering::SeqCst);
    assert!(matches!(
        fixture.runtime.process_event(&fixture.id, 5_000).await,
        Err(MatrixRuntimeError::Bridge(
            MatrixBridgeError::IncompleteHistory(_)
        ))
    ));
    assert!(matches!(
        fixture.runtime.process_event(&fixture.id, 5_001).await,
        Err(MatrixRuntimeError::RecoveryDeferred)
    ));
    fixture.assert_pending_without_output().await?;
    fixture.runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn active_redaction_during_history_read_preserves_quarantine_without_output()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    fixture
        .bridge
        .set_history(fixture.terminal("must remain quarantined"));
    let recovery = fixture.blocked_recovery().await?;
    let dispatch = fixture
        .runtime
        .store()
        .inbox_dispatch(&fixture.id)
        .await?
        .expect("dispatch");
    let decision = MatrixSyncDecisionV2::Commit {
        batch: MatrixSyncBatchV2 {
            schema_version: MATRIX_SYNC_MUTATION_SCHEMA_VERSION_V2,
            operation_id: "redact-during-canonical-read".to_string(),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            expected_next_batch: None,
            next_batch: "after-canonical-redaction".to_string(),
            observed_at_ms: 5_001,
            mutations: vec![MatrixSyncMutationV2 {
                source_event_id: event_id("$canonical-redaction"),
                room_id: room_id(),
                sender: MatrixUserId::parse("@owner:example.test")?,
                transaction_id: None,
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: 5_001,
                received_at_ms: 5_001,
                body: MatrixSyncMutationBodyV2::Redaction {
                    target_event_id: fixture.id.clone(),
                },
            }],
        },
    };
    let result = fixture
        .runtime
        .store()
        .apply_sync_decision_v2(&decision)
        .await?;
    assert!(
        matches!(&result, codex_hepta_matrix_protocol::MatrixSyncResultV2::Committed { outcomes, .. }
        if outcomes.len() == 1 && outcomes[0].disposition == codex_hepta_matrix_protocol::MatrixSyncMutationDispositionV2::Applied)
    );
    assert_eq!(
        fixture
            .runtime
            .store()
            .apply_sync_decision_v2(&decision)
            .await?,
        result
    );
    assert!(
        fixture
            .runtime
            .store()
            .is_scope_quarantined(&room_id(), 1, 1)
            .await?
    );
    assert!(fixture.runtime.store().inbox(&fixture.id).await?.is_none());
    fixture.bridge.release.notify_one();
    assert!(
        matches!(tokio::time::timeout(Duration::from_secs(20), recovery).await???,
        MatrixDispatchOutcome::Quarantined { event_id } if event_id == fixture.id)
    );
    fixture.assert_pending_without_output().await?;
    assert_eq!(
        fixture.runtime.store().inbox_dispatch(&fixture.id).await?,
        Some(dispatch)
    );
    fixture.runtime.store().close().await;
    Ok(())
}
