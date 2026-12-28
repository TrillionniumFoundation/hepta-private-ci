//! Original persisted-terminal refusal cases through the current canonical
//! reader and durable running-attempt owner.

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn persisted_terminal_identity_or_incomplete_items_cannot_complete_dispatch()
-> anyhow::Result<()> {
    for (case, now_ms) in [
        (0, 30),
        (1, 40),
        (2, 30_042),
        (3, 60_043),
        (4, 90_045),
        (5, 120_050),
        (6, 150_055),
    ] {
        let fixture = Fixture::new().await?;
        let mut turn = fixture.terminal("must not project");
        match case {
            0 | 6 => turn.id = "foreign-turn".to_string(),
            1 => {
                if let ThreadItem::UserMessage { client_id, .. } = &mut turn.items[0] {
                    *client_id = Some("foreign-client".to_string());
                }
            }
            2 => {
                let mut second = turn.items[1].clone();
                if let ThreadItem::AgentMessage { id, .. } = &mut second {
                    *id = "second-agent-message".to_string();
                }
                turn.items = vec![turn.items[1].clone(), second];
            }
            3 => turn.items = vec![turn.items[0].clone(), turn.items[0].clone()],
            4 => {
                if let ThreadItem::UserMessage { content, .. } = &mut turn.items[0] {
                    *content = vec![UserInput::Text {
                        text: "different payload".to_string(),
                        text_elements: Vec::new(),
                    }];
                }
            }
            5 => {}
            _ => unreachable!(),
        }
        let mut bridge = HistoryBridge::new(
            fixture.bridge.inner.clone(),
            if case == 6 { Vec::new() } else { vec![turn] },
            AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
        )?;
        let transport = &mut Arc::get_mut(&mut bridge.history)
            .expect("one actual history owner")
            .transport;
        transport.summary_shell = case == 5;
        transport.repeat_cursor = case == 6;
        let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
        let result = runtime.process_event(&fixture.id, now_ms).await;
        match case {
            0 => assert!(matches!(result?, MatrixDispatchOutcome::Admitted { .. })),
            1 | 2 | 4 => assert!(matches!(result, Err(MatrixRuntimeError::IdentityConflict))),
            3 | 5 | 6 => assert!(matches!(
                result,
                Err(MatrixRuntimeError::Bridge(
                    MatrixBridgeError::IncompleteHistory(_)
                ))
            )),
            _ => unreachable!(),
        }
        if case == 6 {
            assert_eq!(bridge.requests().len(), 2);
        }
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
                .inbox(&fixture.id)
                .await?
                .expect("inbox")
                .state,
            InboxState::Pending
        );
        assert_eq!(
            runtime
                .store()
                .inbox_dispatch(&fixture.id)
                .await?
                .expect("dispatch")
                .state,
            InboxDispatchState::Admitted
        );
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        runtime.store().close().await;
    }
    Ok(())
}

#[tokio::test]
async fn terminal_found_at_original_page_limit_is_reread_before_any_projection()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let mut turns = unrelated_history(&fixture);
    turns.truncate(2 * (crate::runtime::TURN_PAGE_BUDGET - 1));
    turns.push(fixture.terminal("bounded terminal"));
    let bridge = HistoryBridge::new(
        fixture.bridge.inner.clone(),
        turns,
        AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
    )?;
    let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
    let (first, after_recovery) = next_recovery(&runtime, /*now_ms*/ 5_000).await?;
    assert!(matches!(first, MatrixDispatchOutcome::Admitted { .. }));
    assert_eq!(bridge.requests().len(), crate::runtime::TURN_PAGE_BUDGET);
    assert!(
        runtime
            .store()
            .pending_outbox(/*limit*/ 10)
            .await?
            .is_empty()
    );
    let (second, _) = next_recovery(&runtime, after_recovery).await?;
    assert!(matches!(second, MatrixDispatchOutcome::Completed { .. }));
    assert_eq!(
        bridge.requests().len(),
        crate::runtime::TURN_PAGE_BUDGET + 2
    );
    let cursor = format!("history:{}", 2 * (crate::runtime::TURN_PAGE_BUDGET - 1));
    assert_eq!(
        &bridge.requests()[crate::runtime::TURN_PAGE_BUDGET..],
        &[
            ("thread-matrix-room".to_string(), Some(cursor.clone())),
            ("thread-matrix-room".to_string(), Some(cursor)),
        ],
    );
    assert_eq!(runtime.store().pending_outbox(/*limit*/ 10).await?.len(), 2);
    assert_eq!(fixture.bridge.inner.admissions(), 1);
    runtime.store().close().await;
    Ok(())
}

#[tokio::test]
async fn begun_persisted_turn_requires_the_original_second_reconcile_only_cut() -> anyhow::Result<()>
{
    for lose_core_record in [false, true] {
        let fixture = Fixture::new().await?;
        let id = event_id("$begun-persisted-current-cut");
        fixture
            .runtime
            .store()
            .ingest_inbox(&text_inbox(
                id.clone(),
                br#"{"msgtype":"m.text","body":"recover exactly"}"#,
            ))
            .await?;
        let client = client_user_message_id(&agent_id(), &room_id(), &id);
        fixture.bridge.inner.admit(&client, "turn-2");
        let mut turn = fixture.terminal("second current cut");
        turn.id = "turn-2".to_string();
        if let ThreadItem::UserMessage { client_id, .. } = &mut turn.items[0] {
            *client_id = Some(client);
        }
        let mut bridge = HistoryBridge::new(
            fixture.bridge.inner.clone(),
            vec![turn],
            AbsolutePathBuf::from_absolute_path(fixture._temp.path())?,
        )?;
        bridge.lose_core_after_first = lose_core_record;
        let runtime = MatrixRuntime::new(fixture.runtime.store().clone(), bridge.clone());
        assert!(runtime.store().inbox_dispatch(&id).await?.is_none());
        let result = runtime.process_event(&id, /*now_ms*/ 5_000).await;
        assert_eq!(
            *bridge
                .admission_modes
                .lock()
                .expect("actual reconciliation modes"),
            vec![
                MatrixAdmissionMode::AllowIfAbsent,
                MatrixAdmissionMode::ReconcileOnly
            ]
        );
        if lose_core_record {
            assert!(matches!(
                result,
                Err(MatrixRuntimeError::Bridge(MatrixBridgeError::Protocol(message)))
                    if message == "fake Core durable record is missing"
            ));
            assert!(bridge.requests().is_empty());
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
                    .inbox_dispatch(&id)
                    .await?
                    .expect("dispatch")
                    .state,
                InboxDispatchState::Admitted
            );
        } else {
            assert!(matches!(result?, MatrixDispatchOutcome::Completed { .. }));
            assert_eq!(bridge.requests().len(), 2);
            assert_eq!(runtime.store().pending_outbox(/*limit*/ 10).await?.len(), 2);
        }
        assert_eq!(fixture.bridge.inner.admissions(), 1);
        runtime.store().close().await;
    }
    Ok(())
}
