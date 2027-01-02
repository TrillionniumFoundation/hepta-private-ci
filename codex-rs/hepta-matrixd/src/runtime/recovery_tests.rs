use super::*;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

#[derive(Clone)]
enum Fault {
    Transient(Duration),
    Slow(Duration),
    Block {
        entered: Arc<Notify>,
        release: Arc<Notify>,
    },
}

#[derive(Clone)]
struct FaultBridge {
    inner: FakeRuntimeBridge,
    event: MatrixEventId,
    fault: Fault,
}

impl MatrixRuntimeBridge for FaultBridge {
    fn uses_canonical_persisted_turns(&self) -> bool {
        self.inner.uses_canonical_persisted_turns()
    }

    fn read_persisted_turn<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
    ) -> MatrixRuntimeFuture<'a, Option<Turn>> {
        self.inner.read_persisted_turn(binding, turn_id)
    }

    fn list_persisted_turns<'a>(
        &'a self,
        thread_id: &'a str,
        cursor: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, BridgePage<Turn>> {
        self.inner.list_persisted_turns(thread_id, cursor)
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
        id: &'a MatrixEventId,
        input: Vec<UserInput>,
        binding: &'a RoomThreadBinding,
        mode: MatrixAdmissionMode,
    ) -> MatrixRuntimeFuture<'a, MatrixSubmission> {
        Box::pin(async move {
            if *id == self.event {
                match &self.fault {
                    Fault::Transient(duration) => {
                        tokio::time::sleep(*duration).await;
                        return Err(MatrixBridgeError::AppServer(
                            "temporary dependency failure".to_string(),
                        ));
                    }
                    Fault::Slow(duration) => tokio::time::sleep(*duration).await,
                    Fault::Block { entered, release } => {
                        entered.notify_one();
                        release.notified().await;
                    }
                }
            }
            self.inner
                .submit_matrix_event_on_binding(room, id, input, binding, mode)
                .await
        })
    }
}

#[tokio::test]
async fn presentation_extensions_reach_agent_as_plain_text_only() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let id = event_id("$formatted");
    store.ingest_inbox(&text_inbox(id.clone(), br#"{"msgtype":"m.text","body":"safe plain fallback","format":"org.matrix.custom.html","formatted_body":"<script>never forward</script>","vendor.extra":{"instruction":"never authority"}}"#)).await?;
    let runtime = MatrixRuntime::new(store, fake.clone());
    assert!(matches!(
        runtime.process_event(&id, /*now_ms*/ 20).await?,
        MatrixDispatchOutcome::Queued { .. }
    ));
    let inputs = fake
        .state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .inputs
        .clone();
    assert_eq!(
        inputs,
        vec![vec![UserInput::Text {
            text: "safe plain fallback".to_string(),
            text_elements: vec![]
        }]]
    );
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn bad_event_is_delayed_durably_while_next_event_progresses() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let bad = event_id("$bad");
    let good = event_id("$good");
    for id in [&bad, &good] {
        store
            .ingest_inbox(&text_inbox(
                id.clone(),
                br#"{"msgtype":"m.text","body":"recover"}"#,
            ))
            .await?;
    }
    let bridge = FaultBridge {
        inner: fake.clone(),
        event: bad.clone(),
        // Force the valid cooperative yield that slow storage can also cause
        // on a loaded CI worker. This test is about durable retry isolation,
        // not completing both events inside one 250 ms recovery pass.
        fault: Fault::Transient(Duration::from_millis(300)),
    };
    let runtime = MatrixRuntime::new(store, bridge.clone());
    let report = tokio::time::timeout(Duration::from_secs(20), async {
        let mut report = MatrixRuntimeRecovery::default();
        loop {
            let batch = runtime.recover_pending(/*limit*/ 2, /*now_ms*/ 100).await?;
            report.outcomes.extend(batch.outcomes);
            report.deferred += batch.deferred;
            report.quarantined += batch.quarantined;
            report.budget_exhausted |= batch.budget_exhausted;
            if !batch.budget_exhausted {
                return Ok::<_, MatrixRuntimeError>(report);
            }
        }
    })
    .await??;
    assert!(report.budget_exhausted);
    assert_eq!(report.deferred, 1);
    assert_eq!(report.quarantined, 0);
    assert!(
        matches!(report.outcomes.as_slice(), [MatrixDispatchOutcome::Queued { dispatch }] if dispatch.event_id == good)
    );
    assert_eq!(fake.admissions(), 1);
    runtime.store().close().await;
    drop(runtime);
    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let runtime = MatrixRuntime::new(reopened, bridge);
    assert!(matches!(
        runtime.process_event(&bad, /*now_ms*/ 101).await,
        Err(MatrixRuntimeError::RecoveryDeferred)
    ));
    assert_eq!(
        runtime
            .store()
            .inbox(&bad)
            .await?
            .expect("bad inbox retained")
            .state,
        InboxState::Pending
    );
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn budget_yields_without_canceling_or_reordering_identity() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let slow = event_id("$slow");
    let next = event_id("$next");
    for id in [&slow, &next] {
        store
            .ingest_inbox(&text_inbox(
                id.clone(),
                br#"{"msgtype":"m.text","body":"budget"}"#,
            ))
            .await?;
    }
    let runtime = MatrixRuntime::new(
        store,
        FaultBridge {
            inner: fake.clone(),
            event: slow.clone(),
            fault: Fault::Slow(Duration::from_millis(100)),
        },
    )
    .with_recovery_policy(MatrixRecoveryPolicy {
        max_batch: 2,
        pass_budget: Duration::from_millis(50),
    })?;
    let passes = [(2, 100, slow, true), (1, 500, next, false)];
    tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
        // Ensure a pass that cannot acquire the operation permit yields before admission.
        let held = runtime
            .operation
            .acquire()
            .await
            .expect("test operation semaphore is open");
        let blocked = runtime.recover_pending(/*limit*/ 2, /*now_ms*/ 100).await?;
        assert!(blocked.budget_exhausted);
        assert!(blocked.outcomes.is_empty());
        assert_eq!(blocked.deferred, 0);
        assert_eq!(blocked.quarantined, 0);
        assert_eq!(fake.admissions(), 0);
        drop(held);

        for (completed, (limit, now_ms, expected, should_yield)) in passes.into_iter().enumerate() {
            loop {
                let report = runtime.recover_pending(limit, now_ms).await?;
                assert_eq!(report.deferred, 0);
                assert_eq!(report.quarantined, 0);
                if report.outcomes.is_empty() {
                    // A loaded runner can spend the entire budget opening the
                    // first batch. Only retry if it yielded before admitting anything.
                    assert!(report.budget_exhausted);
                    assert_eq!(fake.admissions(), completed);
                    tokio::task::yield_now().await;
                    continue;
                }
                assert!(
                    matches!(report.outcomes.as_slice(), [MatrixDispatchOutcome::Queued { dispatch }] if dispatch.event_id == expected)
                );
                assert_eq!(report.budget_exhausted, should_yield);
                assert_eq!(fake.admissions(), completed + 1);
                break;
            }
        }
        Ok::<_, MatrixRuntimeError>(())
    })
    .await??;
    runtime.store().close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn known_turn_projection_does_not_wait_for_slow_admission() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let good = event_id("$project-good");
    let slow = event_id("$project-slow");
    store
        .ingest_inbox(&text_inbox(
            good.clone(),
            br#"{"msgtype":"m.text","body":"good"}"#,
        ))
        .await?;
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let runtime = Arc::new(MatrixRuntime::new(
        store,
        FaultBridge {
            inner: fake.clone(),
            event: slow.clone(),
            fault: Fault::Block {
                entered: entered.clone(),
                release: release.clone(),
            },
        },
    ));
    runtime.process_event(&good, /*now_ms*/ 20).await?;
    fake.admit(
        &client_user_message_id(&agent_id(), &room_id(), &good),
        "turn-1",
    );
    runtime.process_event(&good, /*now_ms*/ 30).await?;
    runtime
        .store()
        .ingest_inbox(&text_inbox(
            slow.clone(),
            br#"{"msgtype":"m.text","body":"slow"}"#,
        ))
        .await?;
    let worker_runtime = runtime.clone();
    let worker = tokio::spawn(async move {
        worker_runtime.process_event(&slow, /*now_ms*/ 40).await
    });
    tokio::time::timeout(Duration::from_secs(2), entered.notified()).await?;
    let projected = tokio::time::timeout(
        Duration::from_secs(2),
        runtime.project_app_server_event(&final_event("answer"), /*now_ms*/ 50),
    )
    .await;
    release.notify_one();
    worker.await??;
    assert!(matches!(
        projected??,
        MatrixEventProjection::Stored {
            kind: OutboxKind::Final,
            ..
        }
    ));
    let encoded = runtime.operational_metrics().to_string();
    assert!(
        !encoded.contains("project-good")
            && !encoded.contains("project-slow")
            && !encoded.contains("answer")
    );
    assert!(
        runtime.operational_metrics()["measurements"]["projection_gate"]["acquisitions"]
            .as_u64()
            .unwrap_or(0)
            > 0
    );
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn missing_turn_lookup_reconciles_only_its_existing_thread() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let id = event_id("$queued-race");
    store
        .ingest_inbox(&text_inbox(
            id.clone(),
            br#"{"msgtype":"m.text","body":"once"}"#,
        ))
        .await?;
    let runtime = MatrixRuntime::new(store, fake.clone());
    runtime.process_event(&id, /*now_ms*/ 20).await?;
    fake.admit(
        &client_user_message_id(&agent_id(), &room_id(), &id),
        "turn-1",
    );
    assert!(matches!(
        runtime
            .project_app_server_event(&final_event("exact output"), /*now_ms*/ 30)
            .await?,
        MatrixEventProjection::Stored { .. }
    ));
    assert_eq!(fake.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn missing_core_identity_quarantines_without_losing_output_silently() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let id = event_id("$missing-turn");
    store
        .ingest_inbox(&text_inbox(
            id.clone(),
            br#"{"msgtype":"m.text","body":"once"}"#,
        ))
        .await?;
    let runtime = MatrixRuntime::new(store, fake.clone());
    runtime.process_event(&id, /*now_ms*/ 20).await?;
    fake.lose_core_record(&client_user_message_id(&agent_id(), &room_id(), &id));
    assert!(matches!(
        runtime
            .project_app_server_event(&final_event("do not silently drop"), /*now_ms*/ 30)
            .await,
        Err(MatrixRuntimeError::ProjectionPending)
    ));
    assert_eq!(fake.admissions(), 1);
    assert!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .is_empty()
    );
    runtime.store().close().await;
    Ok(())
}
