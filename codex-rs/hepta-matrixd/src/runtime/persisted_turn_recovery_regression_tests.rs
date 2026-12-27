use codex_hepta_matrix_store::MatrixRecoveryDisposition;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;

#[path = "persisted_turn_recovery_test_support.rs"]
mod history;

use history::HistoryBridge;

async fn next_recovery<B: MatrixRuntimeBridge>(
    runtime: &MatrixRuntime<B>,
    now_ms: u64,
) -> anyhow::Result<(MatrixDispatchOutcome, u64)> {
    let started = tokio::time::Instant::now();
    tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
        loop {
            let at = now_ms + u64::try_from(started.elapsed().as_millis())?;
            let report = runtime.recover_pending(/*limit*/ 1, at).await?;
            assert_eq!(report.deferred, 0);
            assert_eq!(report.quarantined, 0);
            if !report.outcomes.is_empty() {
                assert_eq!(report.outcomes.len(), 1);
                let outcome = report
                    .outcomes
                    .into_iter()
                    .next()
                    .ok_or_else(|| anyhow::anyhow!("one recovery outcome"))?;
                // The scheduler adds elapsed time before it persists its cut.
                // Subsequent fixture operations must not rewind that clock.
                let next_now = now_ms + u64::try_from(started.elapsed().as_millis())? + 1;
                return Ok((outcome, next_now));
            }
            // Continue only an empty cooperative yield, never a failed
            // admission or an ambiguous external operation.
            assert!(report.budget_exhausted);
            tokio::task::yield_now().await;
        }
    })
    .await?
}

fn unrelated_history(fixture: &Fixture) -> Vec<Turn> {
    (0..2 * crate::MAX_RECONCILIATION_PAGES)
        .map(|index| {
            let mut turn = fixture.terminal("");
            turn.id = format!("unrelated-{index}");
            turn.items.clear();
            turn
        })
        .collect()
}

#[tokio::test]
async fn offline_terminal_recovery_replays_existing_final_once_and_ignores_late_delta()
-> anyhow::Result<()> {
    for status in [
        TurnStatus::Completed,
        TurnStatus::Failed,
        TurnStatus::Interrupted,
    ] {
        let fixture = Fixture::new().await?;
        fixture
            .runtime
            .project_app_server_event(&final_event("durable final"), /*now_ms*/ 50)
            .await?;
        let original_final = fixture
            .runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .remove(/*index*/ 0);
        let mut turn = fixture.terminal("durable final");
        turn.status = status.clone();
        fixture.bridge.set_history(turn);
        fixture.runtime.store().close().await;
        let store =
            MatrixDurableStore::open(&fixture.layout, MatrixDurableConfig::default()).await?;
        let restarted = MatrixRuntime::new(store, fixture.bridge.clone());
        let (outcome, after_recovery) = next_recovery(&restarted, /*now_ms*/ 5_000).await?;
        assert!(matches!(outcome, MatrixDispatchOutcome::Completed { .. }));
        let outbox = restarted.store().pending_outbox(/*limit*/ 10).await?;
        assert_eq!(outbox[0], original_final);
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
            restarted
                .project_app_server_event(&delta_event("late delta"), after_recovery)
                .await?,
            MatrixEventProjection::Ignored
        );
        assert!(matches!(
            restarted
                .project_app_server_event(&final_event("durable final"), after_recovery + 1)
                .await?,
            MatrixEventProjection::Stored {
                disposition: OutboxDisposition::Duplicate(_),
                ..
            }
        ));
        let mut terminal = fixture.terminal("");
        terminal.status = status;
        terminal.items.clear();
        restarted
            .project_app_server_event(
                &notification(ServerNotification::TurnCompleted(
                    TurnCompletedNotification {
                        thread_id: "thread-matrix-room".to_string(),
                        turn: terminal,
                    },
                )),
                after_recovery + 2,
            )
            .await?;
        assert!(
            restarted
                .recover_pending(/*limit*/ 10, after_recovery + 3)
                .await?
                .outcomes
                .is_empty()
        );
        assert_eq!(
            restarted.store().pending_outbox(/*limit*/ 10).await?,
            outbox
        );
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        restarted.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn bounded_history_cursor_survives_restart_and_reaches_turn_older_than_1600()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let mut turns = unrelated_history(&fixture);
    turns.push(fixture.terminal("continued history"));
    let bridge = HistoryBridge::new(
        fixture.bridge.inner.clone(),
        turns,
        AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
    )?;
    let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
    let admitted = runtime
        .store()
        .inbox_dispatch(&fixture.id)
        .await?
        .ok_or_else(|| anyhow::anyhow!("admitted dispatch"))?;
    let (outcome, after_recovery) = next_recovery(&runtime, /*now_ms*/ 5_000).await?;
    assert_eq!(
        outcome,
        MatrixDispatchOutcome::Admitted {
            dispatch: admitted.clone()
        }
    );
    let inbox = runtime
        .store()
        .inbox(&fixture.id)
        .await?
        .ok_or_else(|| anyhow::anyhow!("pending inbox"))?;
    let attempt = runtime
        .store()
        .begin_inbox_recovery(
            &fixture.id,
            MatrixRecoveryPurpose::Scheduled,
            after_recovery,
        )
        .await?
        .ok_or_else(|| anyhow::anyhow!("current attempt for cursor inspection"))?;
    let cursor = format!("history:{}", 2 * crate::runtime::TURN_PAGE_BUDGET);
    assert_eq!(
        runtime
            .store()
            .turn_recovery_cursor(&inbox, &admitted, attempt)
            .await?,
        Some(cursor.clone())
    );
    assert!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .is_empty()
    );
    let mut drifted = admitted.clone();
    drifted.turn_id = Some("another-turn".to_string());
    assert_eq!(
        runtime
            .store()
            .turn_recovery_cursor(&inbox, &drifted, attempt)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        runtime
            .store()
            .advance_turn_recovery_cursor(
                &inbox,
                &admitted,
                attempt,
                Some("stale-cursor"),
                Some("next"),
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    runtime
        .store()
        .finish_inbox_recovery(
            &fixture.id,
            attempt,
            MatrixRecoveryDisposition::Ready,
            after_recovery,
        )
        .await?;
    runtime.store().close().await;
    drop(runtime);
    let store = MatrixDurableStore::open(&fixture.layout, MatrixDurableConfig::default()).await?;
    let restarted = MatrixRuntime::new(store, bridge.clone());
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
            let started = tokio::time::Instant::now();
            for _ in 0..=crate::MAX_RECONCILIATION_PAGES / crate::runtime::TURN_PAGE_BUDGET {
                let now_ms = after_recovery
                    + 1
                    + u64::try_from(started.elapsed().as_millis())
                        .map_err(|error| MatrixRuntimeError::Protocol(error.to_string()))?;
                let before = bridge.requests().len();
                let outcome = restarted.process_event(&fixture.id, now_ms).await?;
                assert!(bridge.requests().len() - before <= crate::runtime::TURN_PAGE_BUDGET);
                if matches!(outcome, MatrixDispatchOutcome::Completed { .. }) {
                    return Ok::<_, MatrixRuntimeError>(outcome);
                }
                assert!(matches!(outcome, MatrixDispatchOutcome::Admitted { .. }));
            }
            Err(MatrixRuntimeError::Protocol(
                "bounded history did not reach the retained terminal".to_string(),
            ))
        },)
        .await??,
        MatrixDispatchOutcome::Completed { .. }
    ));
    let cursor = format!("history:{}", 2 * crate::MAX_RECONCILIATION_PAGES);
    let requests = bridge.requests();
    assert_eq!(requests.len(), crate::MAX_RECONCILIATION_PAGES + 2);
    assert_eq!(
        requests.last(),
        Some(&("thread-matrix-room".to_string(), Some(cursor)))
    );
    assert_eq!(fixture.bridge.inner.admissions(), 1);
    assert_eq!(
        restarted.store().pending_outbox(/*limit*/ 10).await?.len(),
        2
    );
    restarted.store().close().await;
    Ok(())
}

#[tokio::test]
async fn shared_page_budget_does_not_starve_a_second_known_terminal_turn() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let second_id = event_id("$reachable-terminal");
    fixture
        .runtime
        .store()
        .ingest_inbox(&text_inbox(
            second_id.clone(),
            br#"{"msgtype":"m.text","body":"recover exactly"}"#,
        ))
        .await?;
    let admissions = MatrixRuntime::new(
        fixture.runtime.store().clone(),
        fixture.bridge.inner.clone(),
    );
    admissions.process_event(&second_id, /*now_ms*/ 50).await?;
    let second_client = client_user_message_id(&agent_id(), &room_id(), &second_id);
    fixture.bridge.inner.admit(&second_client, "turn-2");
    admissions.process_event(&second_id, /*now_ms*/ 60).await?;
    let mut terminal = fixture.terminal("second final");
    terminal.id = "turn-2".to_string();
    if let ThreadItem::UserMessage { client_id, .. } = &mut terminal.items[0] {
        *client_id = Some(second_client);
    }
    let mut turns = vec![terminal];
    turns.extend(unrelated_history(&fixture));
    let bridge = HistoryBridge::new(
        fixture.bridge.inner.clone(),
        turns,
        AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
    )?;
    let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
    let (first, after_recovery) = next_recovery(&runtime, /*now_ms*/ 5_000).await?;
    assert!(matches!(
        first,
        MatrixDispatchOutcome::Admitted { dispatch } if dispatch.event_id == fixture.id
    ));
    assert_eq!(bridge.requests().len(), crate::runtime::TURN_PAGE_BUDGET);
    let (second, _) = next_recovery(&runtime, after_recovery).await?;
    assert!(matches!(
        second,
        MatrixDispatchOutcome::Completed { dispatch } if dispatch.event_id == second_id
    ));
    assert_eq!(
        bridge.requests().len(),
        crate::runtime::TURN_PAGE_BUDGET + 2
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&fixture.id)
            .await?
            .ok_or_else(|| anyhow::anyhow!("first inbox"))?
            .state,
        InboxState::Pending
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&second_id)
            .await?
            .ok_or_else(|| anyhow::anyhow!("second inbox"))?
            .state,
        InboxState::Processed
    );
    assert_eq!(fixture.bridge.inner.admissions(), 2);
    assert_eq!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .iter()
            .map(|row| (row.kind, row.payload.clone(), row.logical_txn_count))
            .collect::<Vec<_>>(),
        vec![
            (OutboxKind::Final, b"second final".to_vec(), 1),
            (OutboxKind::Terminal, b"completed".to_vec(), 1),
        ]
    );
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn one_scheduled_pass_shares_the_original_page_budget_between_distinct_inboxes()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let second_id = event_id("$reachable-terminal");
    fixture
        .runtime
        .store()
        .ingest_inbox(&text_inbox(
            second_id.clone(),
            br#"{"msgtype":"m.text","body":"recover exactly"}"#,
        ))
        .await?;
    let admissions = MatrixRuntime::new(
        fixture.runtime.store().clone(),
        fixture.bridge.inner.clone(),
    );
    admissions.process_event(&second_id, /*now_ms*/ 50).await?;
    let second_client = client_user_message_id(&agent_id(), &room_id(), &second_id);
    fixture.bridge.inner.admit(&second_client, "turn-2");
    admissions.process_event(&second_id, /*now_ms*/ 60).await?;
    let mut terminal = fixture.terminal("second final");
    terminal.id = "turn-2".to_string();
    if let ThreadItem::UserMessage { client_id, .. } = &mut terminal.items[0] {
        *client_id = Some(second_client);
    }
    let mut turns = vec![terminal];
    turns.extend(unrelated_history(&fixture));
    let bridge = HistoryBridge::new(
        fixture.bridge.inner.clone(),
        turns,
        AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
    )?;
    let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
    let (first, after_recovery) = tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
        let started = tokio::time::Instant::now();
        loop {
            let at = 5_000 + u64::try_from(started.elapsed().as_millis())?;
            let before = bridge.requests().len();
            let report = runtime.recover_pending(/*limit*/ 2, at).await?;
            assert!(bridge.requests().len() - before <= crate::runtime::TURN_PAGE_BUDGET);
            assert_eq!(report.deferred, 0);
            assert_eq!(report.quarantined, 0);
            if !report.outcomes.is_empty() {
                assert!(report.budget_exhausted);
                assert_eq!(report.outcomes.len(), 1);
                let first = report
                    .outcomes
                    .into_iter()
                    .next()
                    .ok_or_else(|| anyhow::anyhow!("one bounded recovery outcome"))?;
                let after = 5_001 + u64::try_from(started.elapsed().as_millis())?;
                return Ok::<_, anyhow::Error>((first, after));
            }
            assert!(report.budget_exhausted);
            tokio::task::yield_now().await;
        }
    })
    .await??;
    assert!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .is_empty()
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&second_id)
            .await?
            .expect("second inbox")
            .state,
        InboxState::Pending
    );
    assert!(matches!(
        first,
        MatrixDispatchOutcome::Admitted { dispatch } if dispatch.event_id == fixture.id
    ));
    assert_eq!(bridge.requests().len(), crate::runtime::TURN_PAGE_BUDGET);
    let (second, _) = next_recovery(&runtime, after_recovery).await?;
    assert!(matches!(
        second,
        MatrixDispatchOutcome::Completed { dispatch } if dispatch.event_id == second_id
    ));
    assert_eq!(
        bridge.requests().len(),
        crate::runtime::TURN_PAGE_BUDGET + 2
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&fixture.id)
            .await?
            .ok_or_else(|| anyhow::anyhow!("first inbox"))?
            .state,
        InboxState::Pending
    );
    assert_eq!(
        runtime
            .store()
            .inbox(&second_id)
            .await?
            .ok_or_else(|| anyhow::anyhow!("second inbox"))?
            .state,
        InboxState::Processed
    );
    assert_eq!(fixture.bridge.inner.admissions(), 2);
    assert_eq!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .iter()
            .map(|row| (row.kind, row.payload.clone(), row.logical_txn_count))
            .collect::<Vec<_>>(),
        vec![
            (OutboxKind::Final, b"second final".to_vec(), 1),
            (OutboxKind::Terminal, b"completed".to_vec(), 1),
        ]
    );
    runtime.store().close().await;
    Ok(())
}
