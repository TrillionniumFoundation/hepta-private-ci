use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::ThreadItem;

fn message(id: &str, text: &str) -> ThreadItem {
    ThreadItem::AgentMessage {
        id: id.to_string(),
        text: text.to_string(),
        phase: None,
        memory_citation: None,
        delivery: None,
    }
}

fn started(id: &str, text: &str) -> ServerNotification {
    ServerNotification::ItemStarted(ItemStartedNotification {
        item: message(id, text),
        thread_id: "thread-a".to_string(),
        turn_id: "turn-a".to_string(),
        started_at_ms: 1,
    })
}

fn completed(thread: &str, turn: &str, id: &str, text: &str) -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: message(id, text),
        thread_id: thread.to_string(),
        turn_id: turn.to_string(),
        completed_at_ms: 2,
    })
}

fn delta(id: &str, text: &str) -> ServerNotification {
    ServerNotification::AgentMessageDelta(AgentMessageDeltaNotification {
        thread_id: "thread-a".to_string(),
        turn_id: "turn-a".to_string(),
        item_id: id.to_string(),
        delta: text.to_string(),
    })
}

fn observe_messages(
    output: &mut NativeRunOutput,
    notifications: Vec<ServerNotification>,
) -> std::result::Result<bool, String> {
    let binding = binding();
    let mut terminal = false;
    let mut messages = AgentMessageOutput::default();
    for notification in notifications {
        terminal |= observe_event(output, &observed(notification), &binding, &mut messages)?;
    }
    Ok(terminal)
}

#[test]
fn completed_message_without_deltas_retains_only_the_bound_reply() {
    for usage in [None, Some(23)] {
        let mut value = output();
        value.boundary_status = NativeBoundaryStatus::TimedOut;
        value.stop_reason = Some("deadline elapsed".to_string());
        value.observed_output_tokens = usage;
        let mut expected = value.clone();
        expected.output = "complete answer".to_string();
        assert!(
            !observe_messages(
                &mut value,
                vec![
                    completed("other-thread", "turn-a", "item", "discard"),
                    completed("thread-a", "other-turn", "item", "discard"),
                    completed("thread-a", "turn-a", "item", "complete answer"),
                ],
            )
            .unwrap()
        );
        assert_eq!(value, expected);
    }
}

#[test]
fn message_completion_replaces_partial_text_once_in_item_order() {
    let mut value = output();
    assert!(
        !observe_messages(
            &mut value,
            vec![
                started("first", "pre"),
                started("second", ""),
                delta("second", " tail"),
                delta("first", "fix"),
                completed("thread-a", "turn-a", "first", "prefix"),
                completed("thread-a", "turn-a", "second", " tail"),
                completed("thread-a", "turn-a", "second", " tail"),
            ],
        )
        .unwrap()
    );
    let mut expected = output();
    expected.output = "prefix tail".to_string();
    assert_eq!(value, expected);
}

#[test]
fn completed_message_cannot_accept_late_delta_or_changed_completion() {
    for invalid in [
        delta("item", "unwitnessed suffix"),
        completed("thread-a", "turn-a", "item", "changed"),
    ] {
        let mut value = output();
        assert!(
            observe_messages(
                &mut value,
                vec![completed("thread-a", "turn-a", "item", "retained"), invalid,],
            )
            .is_err()
        );
        let mut expected = output();
        expected.output = "retained".to_string();
        assert_eq!(value, expected);
    }
}

#[test]
fn terminal_summary_without_deltas_retains_body_after_witness_validation() {
    let mut notification = terminal("thread-a", "turn-a", TurnStatus::Completed);
    let ServerNotification::TurnCompleted(completion) = &mut notification else {
        panic!("terminal fixture must carry a completed turn");
    };
    completion.turn.items = vec![message("item", "complete answer")];
    let event = observed(notification);
    let binding = binding();
    let receipt = adapt_observed_event(&binding.intent, &binding.turn_id, &event)
        .unwrap()
        .unwrap();
    let mut expected = output();
    expected.output = "complete answer".to_string();
    expected.status = NativeRunStatus::Completed;
    expected.boundary_status = NativeBoundaryStatus::Succeeded;
    expected.terminal_observed = true;
    expected.codex_terminal_correlation_digest =
        Some(receipt.correlation_digest.unwrap().to_string());
    let mut value = output();
    assert!(
        observe_event(
            &mut value,
            &event,
            &binding,
            &mut AgentMessageOutput::default()
        )
        .unwrap()
    );
    assert_eq!(value, expected);
}

#[test]
fn message_witness_mismatch_is_rejected_before_text_is_retained() {
    for (connection, version, home) in [
        (8, "test-app-server", "/home/agent"),
        (7, "different-app-server", "/home/agent"),
        (7, "test-app-server", "/other/agent"),
    ] {
        for notification in [
            started("item", "untrusted"),
            delta("item", "untrusted"),
            completed("thread-a", "turn-a", "item", "untrusted"),
        ] {
            let event = RemoteAppServerObservedEvent::from_test_event(
                AppServerEvent::ServerNotification(Box::new(notification)),
                connection,
                Some(version.to_string()),
                Some(home.to_string()),
            );
            let mut value = output();
            assert!(
                observe_event(
                    &mut value,
                    &event,
                    &binding(),
                    &mut AgentMessageOutput::default()
                )
                .is_err()
            );
            assert_eq!(value, output());
        }
    }
}

#[test]
fn completed_text_and_delta_share_an_atomic_byte_limit() {
    let mut value = output();
    assert!(
        observe_messages(
            &mut value,
            vec![
                delta("item", "é"),
                completed(
                    "thread-a",
                    "turn-a",
                    "item",
                    &"x".repeat(MAX_OUTPUT_BYTES + 1)
                ),
            ],
        )
        .is_err()
    );
    let mut expected = output();
    expected.output = "é".to_string();
    assert_eq!(value, expected);
}

#[test]
fn empty_message_items_cannot_grow_unbounded_metadata() {
    let mut value = output();
    let items = (0..1025)
        .map(|index| started(&index.to_string(), ""))
        .collect();
    assert!(observe_messages(&mut value, items).is_err());
    assert_eq!(value, output());

    assert!(
        observe_messages(
            &mut value,
            vec![started(&"x".repeat(MAX_OUTPUT_BYTES + 1), "")],
        )
        .is_err()
    );
    assert_eq!(value, output());
}
