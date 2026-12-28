//! Unit fixtures use the existing test-only initialized-connection constructor.
use super::super::final_answer::PendingNativeMessageStream;
use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::ThreadItem;
use pretty_assertions::assert_eq;
use serde_json::json;

type Rejection = NativeFinalAnswerRejectionV1;

fn message(id: &str, text: &str, phase: Option<&str>) -> ThreadItem {
    serde_json::from_value(json!({"type":"agentMessage", "id":id, "text":text, "phase":phase}))
        .unwrap()
}

fn turn_start() -> ServerNotification {
    let ServerNotification::TurnCompleted(mut value) =
        terminal("thread-a", "turn-a", TurnStatus::InProgress)
    else {
        unreachable!()
    };
    value.turn.items.clear();
    ServerNotification::TurnStarted(TurnStartedNotification {
        thread_id: value.thread_id,
        turn: value.turn,
    })
}

fn item_start(id: &str, phase: Option<&str>) -> ServerNotification {
    ServerNotification::ItemStarted(ItemStartedNotification {
        item: message(id, "", phase),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        started_at_ms: 1,
    })
}

fn item_complete(id: &str, text: &str, phase: Option<&str>) -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: message(id, text, phase),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        completed_at_ms: 2,
    })
}

pub(super) fn completion(item: Option<ThreadItem>) -> TurnCompletedNotification {
    let ServerNotification::TurnCompleted(mut value) =
        terminal("thread-a", "turn-a", TurnStatus::Completed)
    else {
        unreachable!()
    };
    value.turn.items = item.into_iter().collect();
    value.turn.items_view = if value.turn.items.is_empty() {
        TurnItemsView::NotLoaded
    } else {
        TurnItemsView::Summary
    };
    value
}

pub(super) fn stream(
    events: Vec<ServerNotification>,
    binding: &CodexTurnBinding,
) -> PendingNativeMessageStream {
    let mut stream = PendingNativeMessageStream::new(binding);
    for event in events {
        stream.observe(&observed(event), binding);
    }
    stream
}

pub(super) fn good_events() -> Vec<ServerNotification> {
    vec![
        turn_start(),
        item_start("answer", Some("final_answer")),
        item_complete("answer", "{\"action\":\"left\"}", Some("final_answer")),
    ]
}

fn seal(
    events: Vec<ServerNotification>,
) -> std::result::Result<NativeObservedFinalAnswerV1, Rejection> {
    let binding = binding();
    stream(events, &binding).seal(
        &binding,
        &completion(/*item*/ None),
        Digest32::of_bytes(b"original observed turn"),
        usize::MAX,
    )
}

#[test]
fn final_answer_preserves_exact_live_item_and_binds_ordered_stream_and_original_turn() {
    let binding = binding();
    let original = Digest32::of_bytes(b"original observed turn");
    let mut events = good_events();
    events.insert(/*index*/ 1, item_start("comment", Some("commentary")));
    events.insert(
        /*index*/ 2,
        item_complete("comment", "working", Some("commentary")),
    );
    let terminal = completion(Some(message(
        "answer",
        "{\"action\":\"left\"}",
        Some("final_answer"),
    )));
    let first = stream(events.clone(), &binding)
        .seal(&binding, &terminal, original, usize::MAX)
        .unwrap();
    assert_eq!(first.item_id(), "answer");
    assert_eq!(first.thread_id(), "thread-a");
    assert_eq!(first.turn_id(), "turn-a");
    assert_eq!(first.text(), "{\"action\":\"left\"}");
    assert_eq!(first.observed_turn_digest(), original);
    assert!(!first.authority().grants_any());
    assert_eq!(
        first.item_completed_digest(),
        Digest32::of_bytes(first.item_completed_payload())
    );
    let exact: ItemCompletedNotification =
        serde_json::from_slice(first.item_completed_payload()).unwrap();
    assert_eq!(&exact.item, first.item());
    events[2] = item_complete(
        "comment",
        "different observed commentary",
        Some("commentary"),
    );
    let changed_stream = stream(events.clone(), &binding)
        .seal(&binding, &terminal, original, usize::MAX)
        .unwrap();
    assert_eq!(
        first.item_completed_digest(),
        changed_stream.item_completed_digest()
    );
    assert_ne!(
        first.message_stream_digest(),
        changed_stream.message_stream_digest()
    );
    assert_ne!(first.digest(), changed_stream.digest());
    let changed_turn = stream(events, &binding)
        .seal(
            &binding,
            &terminal,
            Digest32::of_bytes(b"another original turn"),
            usize::MAX,
        )
        .unwrap();
    assert_ne!(changed_stream.digest(), changed_turn.digest());
}

#[test]
fn final_answer_refuses_duplicates_conflicts_multiple_finals_and_unknown_completed_phase() {
    let mut duplicate = good_events();
    duplicate.push(item_complete(
        "answer",
        "{\"action\":\"left\"}",
        Some("final_answer"),
    ));
    assert_eq!(seal(duplicate).unwrap_err(), Rejection::DuplicateItem);
    let mut conflict = good_events();
    conflict.push(item_complete("answer", "changed", Some("final_answer")));
    assert_eq!(seal(conflict).unwrap_err(), Rejection::ConflictingItem);
    let mut multiple = good_events();
    multiple.extend([
        item_start("another", Some("final_answer")),
        item_complete("another", "other", Some("final_answer")),
    ]);
    assert_eq!(seal(multiple).unwrap_err(), Rejection::MultipleFinalAnswers);
    assert_eq!(
        seal(vec![
            turn_start(),
            item_start("answer", /*phase*/ None),
            item_complete("answer", "legacy", /*phase*/ None)
        ])
        .unwrap_err(),
        Rejection::UnknownPhase
    );
    assert_eq!(
        seal(vec![
            turn_start(),
            item_start("answer", Some("commentary")),
            item_complete("answer", "changed phase", Some("final_answer"))
        ])
        .unwrap_err(),
        Rejection::ConflictingItem
    );
    assert_eq!(
        seal(vec![
            turn_start(),
            item_start("answer", /*phase*/ None),
            item_start("answer", /*phase*/ None)
        ])
        .unwrap_err(),
        Rejection::DuplicateItem
    );
    assert_eq!(
        seal(vec![
            turn_start(),
            item_start("answer", Some("final_answer")),
            item_complete("answer", "  ", Some("final_answer"))
        ])
        .unwrap_err(),
        Rejection::InvalidItem
    );
}

#[test]
fn final_answer_requires_start_boundary_complete_lifecycles_and_lossless_observation() {
    let mut events = good_events();
    events.remove(/*index*/ 0);
    assert_eq!(seal(events).unwrap_err(), Rejection::MissingTurnStart);
    let mut events = good_events();
    events.insert(/*index*/ 1, turn_start());
    assert_eq!(seal(events).unwrap_err(), Rejection::DuplicateTurnStart);
    assert_eq!(
        seal(vec![
            turn_start(),
            item_complete("answer", "unstarted", Some("final_answer"))
        ])
        .unwrap_err(),
        Rejection::MissingItemStart
    );
    let mut events = good_events();
    events.push(item_start("unfinished", Some("commentary")));
    assert_eq!(seal(events).unwrap_err(), Rejection::IncompleteItem);
    assert_eq!(
        seal(vec![turn_start()]).unwrap_err(),
        Rejection::MissingFinalAnswer
    );
    let binding = binding();
    let mut messages = stream(good_events(), &binding);
    messages.observe(
        &RemoteAppServerObservedEvent::from_test_event(
            AppServerEvent::Disconnected {
                message: "lost".into(),
            },
            7,
            Some("test-app-server".into()),
            Some("/home/agent".into()),
        ),
        &binding,
    );
    assert_eq!(
        messages
            .seal(
                &binding,
                &completion(/*item*/ None),
                Digest32::of_bytes(b"original"),
                usize::MAX
            )
            .unwrap_err(),
        Rejection::IncompleteStream
    );
}

#[test]
fn final_answer_never_uses_foreign_thread_turn_or_transport() {
    for identity in 0..3 {
        let binding = binding();
        let mut messages = stream(vec![turn_start()], &binding);
        let observed = RemoteAppServerObservedEvent::from_test_event(
            AppServerEvent::ServerNotification(Box::new(item_start(
                "answer",
                Some("final_answer"),
            ))),
            if identity == 0 { 8 } else { 7 },
            Some(
                if identity == 1 {
                    "other-server"
                } else {
                    "test-app-server"
                }
                .into(),
            ),
            Some(
                if identity == 2 {
                    "/another-home"
                } else {
                    "/home/agent"
                }
                .into(),
            ),
        );
        messages.observe(&observed, &binding);
        assert_eq!(
            messages
                .seal(
                    &binding,
                    &completion(/*item*/ None),
                    Digest32::of_bytes(b"original"),
                    usize::MAX
                )
                .unwrap_err(),
            Rejection::TransportMismatch
        );
    }
    for foreign_thread in [true, false] {
        let mut event = item_complete("answer", "foreign", Some("final_answer"));
        let ServerNotification::ItemCompleted(value) = &mut event else {
            unreachable!()
        };
        if foreign_thread {
            value.thread_id = "foreign-thread".into();
        } else {
            value.turn_id = "foreign-turn".into();
        }
        assert_eq!(
            seal(vec![turn_start(), event]).unwrap_err(),
            Rejection::MissingFinalAnswer
        );
    }
}

#[test]
fn final_answer_checks_terminal_consistency_without_claiming_summary_is_full() {
    let binding = binding();
    let original = Digest32::of_bytes(b"original");
    let terminal = completion(Some(message(
        "answer",
        "changed summary",
        Some("final_answer"),
    )));
    assert_eq!(
        stream(good_events(), &binding)
            .seal(&binding, &terminal, original, usize::MAX)
            .unwrap_err(),
        Rejection::TerminalMismatch
    );
    let mut terminal = completion(/*item*/ None);
    terminal.turn.items_view = TurnItemsView::Summary;
    assert_eq!(
        stream(good_events(), &binding)
            .seal(&binding, &terminal, original, usize::MAX)
            .unwrap_err(),
        Rejection::TerminalMismatch
    );
    let mut terminal = completion(Some(message(
        "answer",
        "{\"action\":\"left\"}",
        Some("final_answer"),
    )));
    terminal.turn.items.push(terminal.turn.items[0].clone());
    assert_eq!(
        stream(good_events(), &binding)
            .seal(&binding, &terminal, original, usize::MAX)
            .unwrap_err(),
        Rejection::TerminalMismatch
    );
    let mut terminal = completion(/*item*/ None);
    terminal.turn.status = TurnStatus::Failed;
    assert_eq!(
        stream(good_events(), &binding)
            .seal(&binding, &terminal, original, usize::MAX)
            .unwrap_err(),
        Rejection::TerminalMismatch
    );
}

#[test]
fn final_answer_bounds_event_count_serialized_bytes_and_retained_payload_budget() {
    let huge = "x".repeat(256 * 1024);
    assert_eq!(
        seal(vec![
            turn_start(),
            item_start("answer", Some("final_answer")),
            item_complete("answer", &huge, Some("final_answer"))
        ])
        .unwrap_err(),
        Rejection::CapacityExceeded
    );
    let mut events = vec![turn_start()];
    for i in 0..128 {
        let id = format!("comment-{i}");
        events.extend([
            item_start(&id, Some("commentary")),
            item_complete(&id, "x", Some("commentary")),
        ]);
    }
    assert_eq!(seal(events).unwrap_err(), Rejection::CapacityExceeded);
    let binding = binding();
    let answer = seal(good_events()).unwrap();
    assert_eq!(
        stream(good_events(), &binding)
            .seal(
                &binding,
                &completion(/*item*/ None),
                answer.observed_turn_digest(),
                answer.retained_bytes() - 1
            )
            .unwrap_err(),
        Rejection::CapacityExceeded
    );
}

#[test]
fn final_answer_owner_budget_and_refusal_count_preserve_the_settled_observation() {
    fn fixture() -> (PendingNativeTurn, NativeRunOutput) {
        let params = TurnStartParams {
            thread_id: "thread-a".into(),
            client_user_message_id: Some("message-a".into()),
            input: vec![UserInput::Text {
                text: "fixture".into(),
                text_elements: vec![],
            }],
            ..Default::default()
        };
        let payload = serde_json::to_vec(&params).unwrap();
        let mut binding = binding();
        binding.intent.payload_digest = Digest32::of_bytes(&payload);
        binding.intent.lease_payload_digest = binding.intent.payload_digest;
        binding
            .intent
            .app_server_binding
            .as_mut()
            .unwrap()
            .user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&params.input).unwrap());
        let messages = stream(good_events(), &binding);
        let event = observed(ServerNotification::TurnCompleted(completion(
            /*item*/ None,
        )));
        let mut output = output();
        let mut agent_output = AgentOutput::default();
        assert!(observe_event(&mut output, &mut agent_output, &event, &binding).unwrap());
        output.owner_authority = NativeOwnerAuthority::ObservedReady;
        (
            PendingNativeTurn {
                payload,
                binding,
                event,
                messages: Some(messages),
                teacher_answer: None,
                passive_answer: None,
                plain_without_cognitive_context: false,
            },
            output,
        )
    }
    let config = NativeWorkerConfig {
        agentd_socket: std::env::temp_dir().join("final-capture.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".into(),
        timeout: Duration::from_secs(/*secs*/ 20),
    };
    let make_owner = |bytes| {
        NativeTurnObservationOwnerV1::new(
            config.agent_id.clone(),
            config.generation,
            config.model.clone(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: bytes,
            },
        )
        .unwrap()
        .with_final_answer_capture()
    };
    let owner = make_owner(1024 * 1024);
    let (pending, output) = fixture();
    owner
        .publish(&config, "message-a", pending, &output)
        .unwrap();
    let actual = owner.get("message-a").unwrap().unwrap();
    assert_eq!(
        actual.final_answer().unwrap().observed_turn_digest(),
        actual.digest()
    );
    assert_eq!(owner.final_answer_refusals().unwrap(), 0);
    let baseline_bytes = actual.request_payload().len()
        + actual.terminal_payload().len()
        + actual.output_payload().len();
    let owner = make_owner(baseline_bytes);
    let (pending, output) = fixture();
    owner
        .publish(&config, "message-a", pending, &output)
        .unwrap();
    let actual = owner.get("message-a").unwrap().unwrap();
    assert_eq!(
        actual.final_answer().unwrap_err(),
        Rejection::CapacityExceeded
    );
    assert_eq!(owner.final_answer_refusals().unwrap(), 1);
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
    let retained: NativeRunOutput = serde_json::from_slice(actual.output_payload()).unwrap();
    assert!(retained.succeeded());
}
