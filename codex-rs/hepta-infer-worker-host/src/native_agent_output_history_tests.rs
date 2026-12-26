use codex_app_server_protocol::AgentMessageDeltaNotification;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;

use super::super::NativeBoundaryStatus;
use super::super::tests::output;
use super::*;
use pretty_assertions::assert_eq;

fn message(id: &str, text: &str) -> ThreadItem {
    ThreadItem::AgentMessage {
        id: id.to_string(),
        text: text.to_string(),
        phase: None,
        memory_citation: None,
        delivery: None,
    }
}

fn started(id: &str) -> ServerNotification {
    ServerNotification::ItemStarted(ItemStartedNotification {
        item: message(id, ""),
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

#[test]
fn full_message_without_deltas_preserves_terminal_usage_and_local_boundary() {
    for usage in [None, Some(23)] {
        let mut output = output();
        output.boundary_status = NativeBoundaryStatus::TimedOut;
        output.observed_output_tokens = usage;
        output.stop_reason = Some("deadline elapsed".to_string());
        let mut messages = AgentOutput::default();
        let before = output.clone();
        for notification in [
            completed("other-thread", "turn-a", "item", "unrelated"),
            completed("thread-a", "other-turn", "item", "unrelated"),
        ] {
            messages.observe(&mut output, &notification).unwrap();
            assert_eq!(output, before);
        }
        messages
            .observe(
                &mut output,
                &completed("thread-a", "turn-a", "item", "full reply"),
            )
            .unwrap();
        let mut expected = before;
        expected.output = "full reply".to_string();
        assert_eq!(output, expected);
    }
}

#[test]
fn completed_items_replace_partial_text_once_in_item_order() {
    let mut output = output();
    let mut messages = AgentOutput::default();
    for notification in [
        started("first"),
        started("second"),
        delta("second", " later"),
        delta("first", "he\x6c"),
        completed("thread-a", "turn-a", "first", "hello"),
        completed("thread-a", "turn-a", "second", " later"),
        completed("thread-a", "turn-a", "second", " later"),
    ] {
        messages.observe(&mut output, &notification).unwrap();
    }
    let mut expected = super::super::tests::output();
    expected.output = "hello later".to_string();
    assert_eq!(output, expected);
    for invalid in [
        delta("first", "unwitnessed suffix"),
        completed("thread-a", "turn-a", "second", "conflicting completion"),
    ] {
        assert!(messages.observe(&mut output, &invalid).is_err());
        assert_eq!(output, expected);
    }
}

#[test]
fn completed_text_and_deltas_share_an_atomic_byte_limit() {
    let mut output = output();
    let mut messages = AgentOutput::default();
    messages.observe(&mut output, &delta("first", "é")).unwrap();
    let before = output.clone();
    assert!(
        messages
            .observe(
                &mut output,
                &completed(
                    "thread-a",
                    "turn-a",
                    "first",
                    &"x".repeat(MAX_OUTPUT_BYTES + 1)
                )
            )
            .is_err()
    );
    assert_eq!(output, before);
    messages
        .observe(
            &mut output,
            &completed("thread-a", "turn-a", "first", "prefix"),
        )
        .unwrap();
    messages
        .observe(
            &mut output,
            &delta("second", &"x".repeat(MAX_OUTPUT_BYTES - 6)),
        )
        .unwrap();
    let before = output.clone();
    assert_eq!(output.output.len(), MAX_OUTPUT_BYTES);
    assert!(messages.observe(&mut output, &delta("third", "x")).is_err());
    assert_eq!(output, before);
    assert!(
        messages
            .observe(
                &mut output,
                &completed(
                    "thread-a",
                    "turn-a",
                    "second",
                    &"x".repeat(MAX_OUTPUT_BYTES - 5)
                )
            )
            .is_err()
    );
    assert_eq!(output, before);
    messages
        .observe(
            &mut output,
            &completed("thread-a", "turn-a", "second", "tail"),
        )
        .unwrap();
    let mut expected = super::super::tests::output();
    expected.output = "prefixtail".to_string();
    assert_eq!(output, expected);
}

#[test]
fn empty_messages_and_item_ids_cannot_grow_unbounded_metadata() {
    let mut output = output();
    let mut messages = AgentOutput::default();
    for index in 0..MAX_OUTPUT_ITEMS {
        messages
            .observe(&mut output, &started(&index.to_string()))
            .unwrap();
    }
    let before = output.clone();
    assert!(messages.observe(&mut output, &started("overflow")).is_err());
    assert_eq!(output, before);
    messages
        .observe(
            &mut output,
            &completed("thread-a", "turn-a", "0", "retained"),
        )
        .unwrap();
    let mut expected = before.clone();
    expected.output = "retained".to_string();
    assert_eq!(output, expected);

    let mut messages = AgentOutput::default();
    let mut output = before;
    assert!(
        messages
            .observe(&mut output, &started(&"x".repeat(MAX_OUTPUT_BYTES + 1)))
            .is_err()
    );
    assert_eq!(output, super::super::tests::output());
}
#[test]
fn terminal_summary_is_atomic_when_a_later_item_exceeds_the_byte_limit() {
    let mut output = output();
    output.boundary_status = NativeBoundaryStatus::TimedOut;
    output.observed_output_tokens = Some(17);
    let mut messages = AgentOutput::default();
    messages
        .observe(&mut output, &delta("existing", "retained "))
        .unwrap();
    let before = output.clone();
    let items = [
        message("new", "candidate "),
        message("oversized", &"x".repeat(MAX_OUTPUT_BYTES)),
    ];

    assert_eq!(
        messages
            .reconcile(&mut output, &items, TurnItemsView::Summary)
            .unwrap_err(),
        "output byte limit exceeded",
    );
    assert_eq!(output, before);

    // Failure must not retain the first item's text or completed marker.
    messages
        .observe(&mut output, &delta("new", "retry"))
        .unwrap();
    let mut expected = before;
    expected.output.push_str("retry");
    assert_eq!(output, expected);
}

#[test]
fn terminal_summary_is_atomic_when_a_later_completed_item_conflicts() {
    let mut output = output();
    let mut messages = AgentOutput::default();
    messages
        .observe(
            &mut output,
            &completed("thread-a", "turn-a", "locked", "original "),
        )
        .unwrap();
    let before = output.clone();
    let items = [
        message("new", "candidate "),
        message("locked", "conflicting completion"),
    ];

    assert_eq!(
        messages
            .reconcile(&mut output, &items, TurnItemsView::Summary)
            .unwrap_err(),
        "completed agent message changed",
    );
    assert_eq!(output, before);

    messages
        .observe(&mut output, &delta("new", "retry"))
        .unwrap();
    let mut expected = before;
    expected.output.push_str("retry");
    assert_eq!(output, expected);
    assert!(
        messages
            .observe(&mut output, &delta("locked", "suffix"))
            .is_err()
    );
    assert_eq!(output, expected);
}

#[test]
fn initial_item_text_is_bounded_and_retained_before_deltas() {
    let start = |id: &str, text: &str| {
        ServerNotification::ItemStarted(ItemStartedNotification {
            item: message(id, text),
            thread_id: "thread-a".to_string(),
            turn_id: "turn-a".to_string(),
            started_at_ms: 1,
        })
    };
    let mut actual = output();
    let mut state = AgentOutput::default();
    state.observe(&mut actual, &start("first", "é")).unwrap();
    let mut expected = output();
    expected.output = "é".to_string();
    assert_eq!(actual, expected);

    state.observe(&mut actual, &delta("first", "tail")).unwrap();
    expected.output = "étail".to_string();
    assert_eq!(actual, expected);
    state
        .observe(&mut actual, &start("first", "ignored duplicate"))
        .unwrap();
    assert_eq!(actual, expected);

    assert!(
        state
            .observe(
                &mut actual,
                &start("oversized", &"x".repeat(MAX_OUTPUT_BYTES))
            )
            .is_err()
    );
    assert_eq!(actual, expected);
    state
        .observe(
            &mut actual,
            &completed("thread-a", "turn-a", "first", "complete"),
        )
        .unwrap();
    expected.output = "complete".to_string();
    assert_eq!(actual, expected);
}
