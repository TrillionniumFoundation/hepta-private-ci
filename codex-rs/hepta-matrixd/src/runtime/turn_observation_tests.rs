use super::*;
use pretty_assertions::assert_eq;

pub(super) fn persisted_turn(id: &str, status: TurnStatus, items: Vec<ThreadItem>) -> Turn {
    let completed_at = (status != TurnStatus::InProgress).then_some(2);
    Turn {
        id: id.to_string(),
        items,
        items_view: TurnItemsView::Full,
        status,
        error: None,
        started_at: Some(1),
        completed_at,
        duration_ms: Some(1_000),
    }
}

pub(super) fn terminal_items(client_id: &str) -> Vec<ThreadItem> {
    vec![
        ThreadItem::UserMessage {
            id: "user-1".to_string(),
            client_id: Some(client_id.to_string()),
            content: vec![UserInput::Text {
                text: "offline completion".to_string(),
                text_elements: Vec::new(),
            }],
        },
        ThreadItem::AgentMessage {
            id: "agent-message-1".to_string(),
            text: "durable final".to_string(),
            phase: None,
            memory_citation: None,
            delivery: None,
        },
    ]
}

pub(super) async fn queue_event<B: MatrixRuntimeBridge>(
    runtime: &MatrixRuntime<B>,
    fake: &FakeRuntimeBridge,
    id: &MatrixEventId,
    turn: &str,
) -> anyhow::Result<String> {
    runtime
        .store()
        .ingest_inbox(&text_inbox(
            id.clone(),
            br#"{"msgtype":"m.text","body":"offline completion"}"#,
        ))
        .await?;
    assert!(matches!(
        runtime.process_event(id, 20).await?,
        MatrixDispatchOutcome::Queued { .. }
    ));
    let client = client_user_message_id(&agent_id(), &room_id(), id);
    fake.admit(&client, turn);
    Ok(client)
}

pub(super) fn history_requests(fake: &FakeRuntimeBridge) -> Vec<(String, Option<String>)> {
    fake.state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .history_requests
        .clone()
}

#[tokio::test]
async fn offline_terminal_recovery_replays_existing_final_once_and_ignores_late_delta()
-> anyhow::Result<()> {
    for status in [
        TurnStatus::Completed,
        TurnStatus::Failed,
        TurnStatus::Interrupted,
    ] {
        let temp = TempDir::new()?;
        let layout = layout(&temp, &agent_id());
        let fake = FakeRuntimeBridge::new(agent_id());
        let runtime = MatrixRuntime::new(open_bound_store(&layout).await?, fake.clone());
        let id = event_id("$offline-terminal");
        let client = queue_event(&runtime, &fake, &id, "turn-1").await?;
        // The persisted final with an unfinished dispatch is the crash boundary
        // between final enqueue and durable terminal/completion.
        runtime
            .project_app_server_event(&final_event("durable final"), 30)
            .await?;
        let original = runtime.store().pending_outbox(10).await?.remove(0);
        fake.set_persisted_turns(vec![persisted_turn(
            "turn-1",
            status.clone(),
            terminal_items(&client),
        )]);
        runtime.store().close().await;
        drop(runtime);
        let runtime = MatrixRuntime::new(
            MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?,
            fake.clone(),
        );
        let history_before = history_requests(&fake).len();
        let mut observed = None;
        // A pass may yield before history contact at the unchanged recovery budget.
        // Retry only that cooperative boundary; the original test watchdog still applies.
        for _ in 0..16 {
            let pass_started = tokio::time::Instant::now();
            let outcome = runtime.process_event(&id, /*now_ms*/ 40).await?;
            if history_requests(&fake).len() != history_before {
                observed = Some(outcome);
                break;
            }
            assert!(
                matches!(&outcome, MatrixDispatchOutcome::Admitted { .. }),
                "unexpected outcome before history contact: {outcome:?}"
            );
            assert!(pass_started.elapsed() >= runtime.recovery_policy.pass_budget);
            assert_eq!(
                runtime.store().pending_outbox(/*limit*/ 10).await?,
                vec![original.clone()]
            );
            assert_eq!(
                runtime.store().inbox(&id).await?.expect("inbox").state,
                InboxState::Pending
            );
            assert_eq!(fake.admissions(), 1);
            tokio::task::yield_now().await;
        }
        assert!(
            matches!(&observed, Some(MatrixDispatchOutcome::Completed { .. })),
            "terminal observation did not complete: {observed:?}"
        );
        assert_eq!(history_requests(&fake).len(), history_before + 1);
        let outbox = runtime.store().pending_outbox(10).await?;
        assert_eq!(outbox[0], original);
        assert_eq!(
            outbox.iter().map(|entry| entry.kind).collect::<Vec<_>>(),
            vec![OutboxKind::Final, OutboxKind::Terminal]
        );
        assert_eq!(
            outbox[1].payload,
            match status {
                TurnStatus::Completed => b"completed".to_vec(),
                TurnStatus::Failed => b"failed".to_vec(),
                TurnStatus::Interrupted => b"interrupted".to_vec(),
                TurnStatus::InProgress => unreachable!(),
            }
        );
        assert_eq!(
            runtime
                .project_app_server_event(&delta_event("late delta"), 50)
                .await?,
            MatrixEventProjection::Ignored
        );
        assert!(matches!(
            runtime
                .project_app_server_event(&final_event("durable final"), 51)
                .await?,
            MatrixEventProjection::Stored {
                disposition: OutboxDisposition::Duplicate(_),
                ..
            }
        ));
        runtime
            .project_app_server_event(
                &notification(ServerNotification::TurnCompleted(
                    TurnCompletedNotification {
                        thread_id: "thread-matrix-room".to_string(),
                        turn: persisted_turn("turn-1", status, Vec::new()),
                    },
                )),
                52,
            )
            .await?;
        assert!(runtime.recover_pending(10, 60).await?.outcomes.is_empty());
        assert_eq!(runtime.store().pending_outbox(10).await?, outbox);
        assert_eq!(fake.admissions(), 1);
        runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn bounded_history_cursor_survives_restart_and_reaches_turn_older_than_1600()
-> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let fake = FakeRuntimeBridge::new(agent_id());
    let runtime = MatrixRuntime::new(open_bound_store(&layout).await?, fake.clone());
    let id = event_id("$old-terminal");
    let client = queue_event(&runtime, &fake, &id, "turn-1").await?;
    let mut history = (0..1600)
        .map(|index| {
            persisted_turn(
                &format!("unrelated-{index}"),
                TurnStatus::Completed,
                Vec::new(),
            )
        })
        .collect::<Vec<_>>();
    history.push(persisted_turn(
        "turn-1",
        TurnStatus::Completed,
        terminal_items(&client),
    ));
    fake.set_persisted_turns(history);
    let first = runtime.recover_pending(10, 30).await?;
    let [MatrixDispatchOutcome::Admitted { dispatch }] = first.outcomes.as_slice() else {
        panic!("one-page observation must remain admitted")
    };
    assert_eq!(
        runtime.store().turn_recovery_cursor(dispatch).await?,
        Some("100".to_string())
    );
    assert!(runtime.store().pending_outbox(10).await?.is_empty());
    let mut drifted = dispatch.clone();
    drifted.turn_id = Some("another-turn".to_string());
    assert_eq!(
        runtime.store().turn_recovery_cursor(&drifted).await,
        Err(MatrixDurableError::AccessDenied)
    );
    assert_eq!(
        runtime
            .store()
            .advance_turn_recovery_cursor(dispatch, Some("stale"), Some("next"))
            .await,
        Err(MatrixDurableError::Conflict)
    );
    runtime.store().close().await;
    drop(runtime);
    let runtime = MatrixRuntime::new(
        MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?,
        fake.clone(),
    );
    for pass in 1..=32 {
        let before = history_requests(&fake).len();
        runtime.recover_pending(10, 1_000 * pass).await?;
        assert!(history_requests(&fake).len() - before <= 16);
        if runtime.store().inbox(&id).await?.expect("inbox").state == InboxState::Processed {
            break;
        }
    }
    let requests = history_requests(&fake);
    assert_eq!(requests.len(), 17);
    assert_eq!(
        requests.last(),
        Some(&("thread-matrix-room".to_string(), Some("1600".to_string())))
    );
    assert_eq!(
        runtime.store().inbox(&id).await?.expect("inbox").state,
        InboxState::Processed
    );
    assert_eq!(runtime.store().pending_outbox(10).await?.len(), 2);
    assert_eq!(fake.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn persisted_terminal_identity_or_incomplete_items_cannot_complete_dispatch()
-> anyhow::Result<()> {
    for invalid in 0..11 {
        let temp = TempDir::new()?;
        let fake = FakeRuntimeBridge::new(agent_id());
        let runtime = MatrixRuntime::new(
            open_bound_store(&layout(&temp, &agent_id())).await?,
            fake.clone(),
        );
        let id = event_id("$identity-drift");
        let client = queue_event(&runtime, &fake, &id, "turn-1").await?;
        let mut turn = persisted_turn("turn-1", TurnStatus::Completed, terminal_items(&client));
        match invalid {
            0 => turn.items = terminal_items("foreign-client"),
            1 => {
                if let ThreadItem::UserMessage { content, .. } = &mut turn.items[0] {
                    *content = vec![UserInput::Text {
                        text: "different payload".to_string(),
                        text_elements: Vec::new(),
                    }];
                }
            }
            2 => turn.items_view = TurnItemsView::Summary,
            3 => turn.items.push(turn.items[0].clone()),
            4 => turn.items.push(turn.items[1].clone()),
            5 => {
                if let ThreadItem::AgentMessage { id, .. } = &mut turn.items[1] {
                    id.clear();
                }
            }
            _ => {}
        }
        let mut turns = vec![turn.clone()];
        if invalid == 6 {
            turns.push(turn);
        }
        if invalid == 7 {
            turns.extend((0..100).map(|index| {
                persisted_turn(
                    &format!("unrelated-{index}"),
                    TurnStatus::Completed,
                    Vec::new(),
                )
            }));
            fake.state
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .history_page_size = Some(101);
        }
        if invalid >= 8 {
            fake.state
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .force_next_cursor = Some(match invalid {
                8 => String::new(),
                9 => "cursor\ncontrol".to_string(),
                _ => "x".repeat(4097),
            });
        }
        fake.set_persisted_turns(turns);
        let history_before = history_requests(&fake).len();
        let recovery_started = tokio::time::Instant::now();
        let mut observed = None;
        for _ in 0..16 {
            // Recovery persists its input time plus elapsed time before admission.
            // Keep the next pass eligible without changing its cooperative budget.
            let now_ms = 30 + u64::try_from(recovery_started.elapsed().as_millis())?;
            let pass_started = tokio::time::Instant::now();
            let result = runtime.recover_pending(/*limit*/ 10, now_ms).await;
            if history_requests(&fake).len() != history_before {
                observed = Some(result);
                break;
            }
            let report = result?;
            assert_eq!((report.deferred, report.quarantined), (0, 0));
            assert!(
                (report.budget_exhausted && report.outcomes.is_empty())
                    || matches!(
                        report.outcomes.as_slice(),
                        [MatrixDispatchOutcome::Admitted { .. }]
                    ),
                "case {invalid}: unexpected recovery before history contact: {report:?}"
            );
            assert!(pass_started.elapsed() >= runtime.recovery_policy.pass_budget);
            assert!(
                runtime
                    .store()
                    .pending_outbox(/*limit*/ 10)
                    .await?
                    .is_empty()
            );
            assert_eq!(
                runtime.store().inbox(&id).await?.expect("inbox").state,
                InboxState::Pending
            );
            assert_eq!(fake.admissions(), 1);
            tokio::task::yield_now().await;
        }
        assert!(
            matches!(&observed, Some(Err(MatrixRuntimeError::Protocol(_)))),
            "case {invalid}: expected the exact terminal identity refusal: {observed:?}"
        );
        assert_eq!(history_requests(&fake).len(), history_before + 1);
        assert!(runtime.store().pending_outbox(10).await?.is_empty());
        assert_eq!(
            runtime.store().inbox(&id).await?.expect("inbox").state,
            InboxState::Pending
        );
        assert_eq!(fake.admissions(), 1);
        runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn repeated_history_cursor_is_rejected_across_yield_and_restart() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let fake = FakeRuntimeBridge::new(agent_id());
    let runtime = MatrixRuntime::new(open_bound_store(&layout).await?, fake.clone());
    let id = event_id("$cursor-cycle");
    queue_event(&runtime, &fake, &id, "turn-1").await?;
    fake.set_persisted_turns(vec![persisted_turn(
        "foreign-turn",
        TurnStatus::Completed,
        Vec::new(),
    )]);
    for (cursor, now) in [("1", 30), ("2", 1_000)] {
        fake.state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .force_next_cursor = Some(cursor.to_string());
        runtime.recover_pending(10, now).await?;
    }
    runtime.store().close().await;
    drop(runtime);
    let runtime = MatrixRuntime::new(
        MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?,
        fake.clone(),
    );
    fake.state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .force_next_cursor = Some("1".to_string());
    assert_eq!(runtime.recover_pending(10, 2_000).await?.quarantined, 1);
    assert!(runtime.store().pending_outbox(10).await?.is_empty());
    let dispatch = runtime
        .store()
        .inbox_dispatch(&id)
        .await?
        .expect("dispatch");
    assert_eq!(
        runtime.store().turn_recovery_cursor(&dispatch).await?,
        Some("2".to_string())
    );
    assert_eq!(fake.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn constant_space_cycle_checkpoint_survives_long_scan_and_restart() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let fake = FakeRuntimeBridge::new(agent_id());
    let runtime = MatrixRuntime::new(open_bound_store(&layout).await?, fake.clone());
    let id = event_id("$long-cursor-cycle");
    queue_event(&runtime, &fake, &id, "turn-1").await?;
    let MatrixDispatchOutcome::Admitted { dispatch } = runtime.process_event(&id, 30).await? else {
        panic!("empty history must leave the exact dispatch admitted")
    };
    let mut cursor = None;
    // A distinct prefix exceeds the original 16-page observation window.
    for index in 0..64 {
        let next = format!("distinct-{index}");
        runtime
            .store()
            .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), Some(&next))
            .await?;
        cursor = Some(next);
    }
    let mut drifted = dispatch.clone();
    drifted.binding_revision += 1;
    assert_eq!(
        runtime
            .store()
            .advance_turn_recovery_cursor(&drifted, cursor.as_deref(), Some("forbidden"))
            .await,
        Err(MatrixDurableError::AccessDenied)
    );
    assert_eq!(
        runtime.store().turn_recovery_cursor(&dispatch).await?,
        cursor
    );
    for index in 0..3 {
        let next = format!("cycle-{index}");
        runtime
            .store()
            .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), Some(&next))
            .await?;
        cursor = Some(next);
    }
    runtime.store().close().await;
    drop(runtime);
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let mut rejected = false;
    // Brent detects a deterministic seven-token cycle eventually; it need not
    // reject the first repeated token, and it never discards its checkpoint.
    for index in 3..160 {
        let next = format!("cycle-{}", index % 7);
        match store
            .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), Some(&next))
            .await
        {
            Ok(()) => cursor = Some(next),
            Err(MatrixDurableError::Conflict) => {
                rejected = true;
                break;
            }
            Err(error) => return Err(error.into()),
        }
    }
    assert!(rejected);
    assert_eq!(store.turn_recovery_cursor(&dispatch).await?, cursor);
    assert_eq!(store.inbox_dispatch(&id).await?, Some(dispatch));
    assert!(store.pending_outbox(10).await?.is_empty());
    assert_eq!(fake.admissions(), 1);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn shared_page_budget_does_not_starve_a_second_known_terminal_turn() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let runtime = MatrixRuntime::new(
        open_bound_store(&layout(&temp, &agent_id())).await?,
        fake.clone(),
    );
    let first = event_id("$missing-turn");
    let second = event_id("$reachable-turn");
    queue_event(&runtime, &fake, &first, "missing-turn").await?;
    let client = queue_event(&runtime, &fake, &second, "turn-1").await?;
    let mut history = vec![persisted_turn(
        "turn-1",
        TurnStatus::Completed,
        terminal_items(&client),
    )];
    history.extend((0..1601).map(|index| {
        persisted_turn(
            &format!("unrelated-{index}"),
            TurnStatus::Completed,
            Vec::new(),
        )
    }));
    fake.set_persisted_turns(history);
    for pass in 1..=4 {
        let before = history_requests(&fake).len();
        runtime.recover_pending(10, 1_000 * pass).await?;
        assert!(history_requests(&fake).len() - before <= 16);
        if runtime.store().inbox(&second).await?.expect("second").state == InboxState::Processed {
            break;
        }
    }
    assert_eq!(
        runtime.store().inbox(&first).await?.expect("first").state,
        InboxState::Pending
    );
    assert_eq!(
        runtime.store().inbox(&second).await?.expect("second").state,
        InboxState::Processed
    );
    assert_eq!(fake.admissions(), 2);
    runtime.store().close().await;
    Ok(())
}
