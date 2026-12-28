use super::*;
use codex_app_server_protocol::ThreadHistoryBuilder;
use codex_protocol::models::WebSearchAction;
use codex_protocol::protocol::AgentMessageEvent;
use codex_protocol::protocol::AgentReasoningEvent;
use codex_protocol::protocol::AgentReasoningRawContentEvent;
use codex_protocol::protocol::ContextCompactedEvent;
use codex_protocol::protocol::EnteredReviewModeEvent;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::ExitedReviewModeEvent;
use codex_protocol::protocol::ReviewTarget;
use codex_protocol::protocol::ThreadHistoryMode as CoreThreadHistoryMode;
use codex_protocol::protocol::TurnCompleteEvent;
use codex_protocol::protocol::TurnStartedEvent;
use codex_protocol::protocol::UserMessageEvent;
use codex_protocol::protocol::WebSearchBeginEvent;
use codex_protocol::protocol::WebSearchEndEvent;
use codex_rollout::RolloutItem;
use codex_rollout::persisted_rollout_items;
use pretty_assertions::assert_eq;

fn turn_events(turn_id: &str, messages: Vec<EventMsg>) -> Vec<EventMsg> {
    let mut events = vec![EventMsg::TurnStarted(TurnStartedEvent {
        turn_id: turn_id.into(),
        trace_id: None,
        started_at: None,
        model_context_window: None,
        collaboration_mode_kind: Default::default(),
    })];
    events.extend(messages);
    events.push(EventMsg::TurnComplete(TurnCompleteEvent {
        turn_id: turn_id.into(),
        last_agent_message: None,
        error: None,
        started_at: None,
        completed_at: None,
        duration_ms: None,
        time_to_first_token_ms: None,
    }));
    events
}

fn agent_message(message: &str) -> EventMsg {
    EventMsg::AgentMessage(AgentMessageEvent {
        message: message.into(),
        phase: None,
        memory_citation: None,
        delivery: None,
    })
}

fn live_and_replayed(events: Vec<EventMsg>) -> (Vec<Turn>, Vec<Turn>) {
    let mut live = ThreadHistoryBuilder::new();
    for event in &events {
        live.handle_event(event);
    }
    // Current-turn tracking starts its generated IDs over. Durable replay first
    // consumes earlier turns and filters transient events through the real policy.
    let raw = turn_events("previous", vec![agent_message("Earlier answer")])
        .into_iter()
        .chain(events)
        .map(RolloutItem::EventMsg)
        .collect::<Vec<_>>();
    let mut replay = ThreadHistoryBuilder::new();
    for item in persisted_rollout_items(&raw, CoreThreadHistoryMode::Legacy) {
        replay.handle_rollout_item(&item);
    }
    (live.finish(), replay.finish())
}

fn page(
    thread_id: ThreadId,
    turns: Vec<Turn>,
    cursor: Option<String>,
    limit: u32,
) -> Result<ThreadItemsListResponse, JSONRPCErrorError> {
    legacy_item_page(
        thread_id,
        turns,
        ThreadItemsListParams {
            thread_id: thread_id.to_string(),
            turn_id: Some("current".into()),
            cursor,
            limit: Some(limit),
            sort_direction: Some(SortDirection::Asc),
        },
    )
}

fn reasoning_split_events(answers: &[&str]) -> Vec<EventMsg> {
    let mut messages = vec![
        EventMsg::UserMessage(UserMessageEvent {
            message: "Question".into(),
            ..Default::default()
        }),
        EventMsg::AgentReasoning(AgentReasoningEvent {
            text: "Before search".into(),
        }),
        EventMsg::WebSearchBegin(WebSearchBeginEvent {
            call_id: "search".into(),
        }),
        EventMsg::AgentReasoning(AgentReasoningEvent {
            text: "After search".into(),
        }),
        EventMsg::WebSearchEnd(WebSearchEndEvent {
            call_id: "search".into(),
            query: "query".into(),
            action: WebSearchAction::Search {
                query: Some("query".into()),
                queries: None,
            },
            results: None,
        }),
    ];
    messages.extend(answers.iter().map(|message| agent_message(message)));
    turn_events("current", messages)
}

#[test]
fn generated_item_families_resume_after_real_replay_reseeds_ids() {
    let thread_id = ThreadId::new();
    let (live, replay) = live_and_replayed(turn_events(
        "current",
        vec![
            EventMsg::UserMessage(UserMessageEvent {
                message: "Question".into(),
                ..Default::default()
            }),
            agent_message("Answer"),
            EventMsg::AgentReasoning(AgentReasoningEvent {
                text: "Summary".into(),
            }),
            EventMsg::AgentReasoningRawContent(AgentReasoningRawContentEvent {
                text: "Reasoning".into(),
            }),
            EventMsg::ContextCompacted(ContextCompactedEvent),
            EventMsg::EnteredReviewMode(EnteredReviewModeEvent {
                target: ReviewTarget::Custom {
                    instructions: "Review".into(),
                },
                user_facing_hint: None,
                turn_id: Some("current".into()),
                item_id: None,
            }),
            EventMsg::ExitedReviewMode(ExitedReviewModeEvent {
                turn_id: Some("current".into()),
                item_id: None,
                review_output: None,
            }),
        ],
    ));
    assert_eq!(live[0].items.len(), 6);
    let mut cursor = None;
    for expected in &replay[1].items {
        let live_page = page(thread_id, live.clone(), cursor, /*limit*/ 1).unwrap();
        assert_ne!(live_page.data[0].item.id(), expected.id());
        let resumed = page(
            thread_id,
            replay.clone(),
            live_page.backwards_cursor,
            /*limit*/ 1,
        )
        .unwrap();
        assert_eq!(
            resumed.data,
            vec![ThreadItemEntry {
                turn_id: "current".into(),
                item: expected.clone(),
            }]
        );
        cursor = live_page.next_cursor;
    }
    assert!(cursor.is_none());
}

#[test]
fn filtered_search_begin_merges_reasoning_without_retargeting_a_cursor() {
    let thread_id = ThreadId::new();
    let (live, replay) = live_and_replayed(reasoning_split_events(&["Answer", "Tail"]));
    assert_eq!((live[0].items.len(), replay[1].items.len()), (6, 5));
    assert!(
        matches!(&live[0].items[3], ThreadItem::Reasoning { summary, .. } if summary == &["After search"])
    );
    assert!(
        matches!(&replay[1].items[1], ThreadItem::Reasoning { summary, .. } if summary == &["Before search", "After search"])
    );
    let changed = page(
        thread_id,
        live.clone(),
        /*cursor*/ None,
        /*limit*/ 4,
    )
    .unwrap();
    assert_eq!(
        page(
            thread_id,
            replay.clone(),
            changed.next_cursor,
            /*limit*/ 1
        )
        .unwrap_err(),
        invalid_request("invalid cursor: anchor item is no longer present")
    );
    let unique = page(
        thread_id,
        live.clone(),
        /*cursor*/ None,
        /*limit*/ 5,
    )
    .unwrap();
    let resumed = page(
        thread_id,
        replay.clone(),
        unique.next_cursor,
        /*limit*/ 1,
    )
    .unwrap();
    assert_eq!(resumed.data[0].item, replay[1].items[4]);
    // The tool has a native ID, so its emitted cursor keeps the old ID-only path.
    let tool = page(thread_id, live, /*cursor*/ None, /*limit*/ 3).unwrap();
    let resumed = page(
        thread_id,
        replay.clone(),
        tool.next_cursor,
        /*limit*/ 1,
    )
    .unwrap();
    assert_eq!(resumed.data[0].item, replay[1].items[3]);
}

#[test]
fn changed_projection_rejects_duplicate_content_instead_of_guessing_an_ordinal() {
    let thread_id = ThreadId::new();
    let (live, replay) = live_and_replayed(reasoning_split_events(&["Answer", "Answer", "Tail"]));
    let first = page(
        thread_id,
        live.clone(),
        /*cursor*/ None,
        /*limit*/ 5,
    )
    .unwrap();
    let unchanged = page(
        thread_id,
        live.clone(),
        first.next_cursor.clone(),
        /*limit*/ 1,
    )
    .unwrap();
    assert_eq!(unchanged.data[0].item, live[0].items[5]);
    assert_eq!(
        page(thread_id, replay, first.next_cursor, /*limit*/ 1).unwrap_err(),
        invalid_request("invalid cursor: anchor item is ambiguous")
    );
}

#[test]
fn cursor_preserves_id_compatibility_and_checks_projection_binding() {
    let thread_id = ThreadId::new();
    let (live, _) = live_and_replayed(reasoning_split_events(&["Answer", "Tail"]));
    let old_cursor = serde_json::json!({
        "threadId": thread_id,
        "turnId": "current",
        "itemId": live[0].items[0].id(),
        "includeAnchor": false,
    })
    .to_string();
    let compatible = page(thread_id, live.clone(), Some(old_cursor), /*limit*/ 1).unwrap();
    assert_eq!(compatible.data[0].item, live[0].items[1]);
    let first = page(
        thread_id,
        live.clone(),
        /*cursor*/ None,
        /*limit*/ 1,
    )
    .unwrap();
    let cursor = first.backwards_cursor.unwrap();
    assert_eq!(
        page(
            ThreadId::new(),
            live.clone(),
            Some(cursor.clone()),
            /*limit*/ 1
        )
        .unwrap_err(),
        invalid_request("item cursor belongs to another thread")
    );
    let mut wrong_turn: serde_json::Value = serde_json::from_str(&cursor).unwrap();
    wrong_turn["turnId"] = "previous".into();
    assert_eq!(
        page(
            thread_id,
            live.clone(),
            Some(wrong_turn.to_string()),
            /*limit*/ 1
        )
        .unwrap_err(),
        invalid_request("invalid cursor: anchor item is no longer present")
    );
    let mut wrong_version: serde_json::Value = serde_json::from_str(&cursor).unwrap();
    wrong_version["legacyAnchor"]["version"] = 2.into();
    assert_eq!(
        page(
            thread_id,
            live,
            Some(wrong_version.to_string()),
            /*limit*/ 1
        )
        .unwrap_err(),
        invalid_request("invalid item cursor version")
    );
}
