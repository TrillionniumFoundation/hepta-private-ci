use super::turn_observation_tests::persisted_turn;
use super::turn_observation_tests::queue_event;
use super::turn_observation_tests::terminal_items;
use super::*;
use codex_hepta_matrix_protocol::MATRIX_SYNC_MUTATION_SCHEMA_VERSION_V2;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

#[derive(Clone, Copy, Eq, PartialEq)]
enum PauseAt {
    Admission,
    History,
}

#[derive(Clone)]
struct PausedBridge {
    inner: FakeRuntimeBridge,
    at: PauseAt,
    entered: Arc<Notify>,
    release: Arc<Notify>,
}

impl MatrixRuntimeBridge for PausedBridge {
    fn list_persisted_turns<'a>(
        &'a self,
        thread: &'a str,
        cursor: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, crate::BridgePage<Turn>> {
        Box::pin(async move {
            let page = self.inner.list_persisted_turns(thread, cursor).await?;
            if self.at == PauseAt::History {
                self.entered.notify_one();
                self.release.notified().await;
            }
            Ok(page)
        })
    }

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
        Box::pin(async move {
            let submission = self
                .inner
                .submit_matrix_event_on_binding(room, event, input, binding, mode)
                .await?;
            if self.at == PauseAt::Admission {
                self.entered.notify_one();
                self.release.notified().await;
            }
            Ok(submission)
        })
    }
}

async fn paused_runtime(
    temp: &TempDir,
    at: PauseAt,
) -> anyhow::Result<(
    Arc<MatrixRuntime<PausedBridge>>,
    MatrixEventId,
    PausedBridge,
)> {
    let fake = FakeRuntimeBridge::new(agent_id());
    let original = MatrixRuntime::new(
        open_bound_store(&layout(temp, &agent_id())).await?,
        fake.clone(),
    );
    let id = event_id("$racing-terminal");
    let client = queue_event(&original, &fake, &id, "turn-1").await?;
    fake.set_persisted_turns(vec![persisted_turn(
        "turn-1",
        TurnStatus::Completed,
        terminal_items(&client),
    )]);
    let bridge = PausedBridge {
        inner: fake,
        at,
        entered: Arc::new(Notify::new()),
        release: Arc::new(Notify::new()),
    };
    let runtime = Arc::new(MatrixRuntime::new(original.store().clone(), bridge.clone()));
    Ok((runtime, id, bridge))
}

#[tokio::test]
async fn concurrent_live_and_recovered_final_share_one_exact_revision() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let (runtime, id, bridge) = paused_runtime(&temp, PauseAt::History).await?;
    let recovery_runtime = runtime.clone();
    let recovery = tokio::spawn(async move { recovery_runtime.recover_pending(10, 30).await });
    tokio::time::timeout(Duration::from_secs(5), bridge.entered.notified()).await?;
    let gate = runtime.projection.acquire().await?;
    let live_runtime = runtime.clone();
    let live = tokio::spawn(async move {
        live_runtime
            .project_app_server_event(&final_event("durable final"), 40)
            .await
    });
    bridge.release.notify_one();
    tokio::task::yield_now().await;
    drop(gate);
    tokio::time::timeout(Duration::from_secs(5), async {
        recovery.await??;
        live.await??;
        anyhow::Ok(())
    })
    .await??;
    let outbox = runtime.store().pending_outbox(10).await?;
    assert_eq!(
        outbox.iter().map(|entry| entry.kind).collect::<Vec<_>>(),
        vec![OutboxKind::Final, OutboxKind::Terminal]
    );
    assert_eq!(outbox[0].revision, 1);
    assert_eq!(
        runtime.store().inbox(&id).await?.expect("inbox").state,
        InboxState::Processed
    );
    assert_eq!(bridge.inner.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn projection_association_does_not_hold_the_gate_while_waiting_for_admission()
-> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let (runtime, _, bridge) = paused_runtime(&temp, PauseAt::Admission).await?;
    let recovery_runtime = runtime.clone();
    let recovery = tokio::spawn(async move { recovery_runtime.recover_pending(10, 30).await });
    tokio::time::timeout(Duration::from_secs(5), bridge.entered.notified()).await?;
    let live_runtime = runtime.clone();
    let live = tokio::spawn(async move {
        live_runtime
            .project_app_server_event(&final_event("durable final"), 40)
            .await
    });
    tokio::task::yield_now().await;
    // The new observer will need this same gate after admission finishes.
    let projection = runtime.projection.try_acquire()?;
    drop(projection);
    bridge.release.notify_one();
    tokio::time::timeout(Duration::from_secs(5), async {
        recovery.await??;
        live.await??;
        anyhow::Ok(())
    })
    .await??;
    assert_eq!(runtime.store().pending_outbox(10).await?.len(), 2);
    assert_eq!(bridge.inner.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn redaction_quarantine_during_history_read_cannot_project_or_complete() -> anyhow::Result<()>
{
    let temp = TempDir::new()?;
    let (runtime, id, bridge) = paused_runtime(&temp, PauseAt::History).await?;
    let recovery_runtime = runtime.clone();
    let recovery = tokio::spawn(async move { recovery_runtime.recover_pending(10, 30).await });
    tokio::time::timeout(Duration::from_secs(5), bridge.entered.notified()).await?;
    runtime
        .store()
        .apply_sync_decision_v2(&MatrixSyncDecisionV2::Commit {
            batch: MatrixSyncBatchV2 {
                schema_version: MATRIX_SYNC_MUTATION_SCHEMA_VERSION_V2,
                operation_id: "history-redaction".to_string(),
                checkpoint_revision: 1,
                checkpoint_generation: 1,
                expected_next_batch: None,
                next_batch: "redaction-committed".to_string(),
                observed_at_ms: 40,
                mutations: vec![MatrixSyncMutationV2 {
                    source_event_id: event_id("$redaction-during-history"),
                    room_id: room_id(),
                    sender: MatrixUserId::parse("@owner:example.test")?,
                    transaction_id: None,
                    binding_revision: 1,
                    generation: 1,
                    origin_server_ts_ms: 39,
                    received_at_ms: 40,
                    body: MatrixSyncMutationBodyV2::Redaction {
                        target_event_id: id.clone(),
                    },
                }],
            },
        })
        .await?;
    bridge.release.notify_one();
    let recovered = tokio::time::timeout(Duration::from_secs(5), recovery).await???;
    assert_eq!(recovered.quarantined, 1);
    assert!(runtime.store().pending_outbox(10).await?.is_empty());
    assert_eq!(
        runtime
            .store()
            .inbox_dispatch(&id)
            .await?
            .expect("raw dispatch")
            .state,
        InboxDispatchState::Admitted
    );
    assert!(
        runtime
            .store()
            .is_scope_quarantined(&room_id(), 1, 1)
            .await?
    );
    assert_eq!(bridge.inner.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}
