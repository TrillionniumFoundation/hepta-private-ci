//! Authored protocol/capture fixtures, not a provider call or current authority.
//! This file is a child of native_app_server::tests and reuses its existing
//! physical binding/event fixture helpers without exporting new test APIs.
use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ItemStartedNotification;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStartedNotification;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: std::env::temp_dir().join("native-choice-control.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".into(),
        timeout: Duration::from_secs(/*secs*/ 20),
    }
}

fn spec() -> NativeActionTaskSpecV1 {
    NativeActionTaskSpecV1 {
        ordered_candidates: [
            NativeActionOptionV1 {
                candidate_id: StableId::new("accept").unwrap(),
                meaning: "Accept the reviewed patch".into(),
            },
            NativeActionOptionV1 {
                candidate_id: StableId::new("reject").unwrap(),
                meaning: "Reject the reviewed patch".into(),
            },
        ],
        instruction: "Choose the patch disposition".into(),
        complete_input: "Original bounded patch and complete decision input".into(),
    }
}

fn task() -> FrozenNativeActionTaskV1 {
    FrozenNativeActionTaskV1::new(&config(), StableId::new("message-a").unwrap(), spec()).unwrap()
}

fn message(id: &str, phase: Option<&str>, text: &str) -> ThreadItem {
    serde_json::from_value(serde_json::json!({
        "type":"agentMessage", "id":id, "phase":phase, "text":text,
    }))
    .unwrap()
}

fn capture(
    task: &FrozenNativeActionTaskV1,
    items: Vec<ThreadItem>,
    view: TurnItemsView,
    aggregate: &str,
) -> NativeObservedTurnV1 {
    let owner = NativeTurnObservationOwnerV1::new(
        config().agent_id,
        /*generation*/ 1,
        config().model,
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1_048_576,
        },
    )
    .unwrap()
    .with_final_answer_capture();
    let params = TurnStartParams {
        thread_id: "thread-a".into(),
        client_user_message_id: Some(task.request_id().to_string()),
        input: vec![UserInput::Text {
            text: task.prompt().into(),
            text_elements: vec![],
        }],
        ..Default::default()
    };
    let payload = serde_json::to_vec(&params).unwrap();
    let mut binding = binding();
    binding.intent.operation_id = StableId::new(format!(
        "native:{}",
        Digest32::of_bytes(task.request_id().as_str().as_bytes())
    ))
    .unwrap();
    binding.intent.payload_digest = Digest32::of_bytes(&payload);
    binding.intent.lease_payload_digest = binding.intent.payload_digest;
    let physical = binding.intent.app_server_binding.as_mut().unwrap();
    physical.client_user_message_id = task.request_id().clone();
    physical.user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&params.input).unwrap());
    let mut notification = terminal("thread-a", "turn-a", TurnStatus::Completed);
    let ServerNotification::TurnCompleted(completed) = &mut notification else {
        panic!("fixture terminal");
    };
    let mut started = completed.turn.clone();
    started.status = TurnStatus::InProgress;
    started.items.clear();
    started.items_view = TurnItemsView::NotLoaded;
    let mut messages = PendingNativeMessageStream::new(&binding);
    messages.observe(
        &observed(ServerNotification::TurnStarted(TurnStartedNotification {
            thread_id: "thread-a".into(),
            turn: started,
        })),
        &binding,
    );
    for item in &items {
        messages.observe(
            &observed(ServerNotification::ItemStarted(ItemStartedNotification {
                thread_id: "thread-a".into(),
                turn_id: "turn-a".into(),
                item: item.clone(),
                started_at_ms: 1,
            })),
            &binding,
        );
        messages.observe(
            &observed(ServerNotification::ItemCompleted(
                ItemCompletedNotification {
                    thread_id: "thread-a".into(),
                    turn_id: "turn-a".into(),
                    item: item.clone(),
                    completed_at_ms: 2,
                },
            )),
            &binding,
        );
    }
    completed.turn.items = match view {
        TurnItemsView::Full => items,
        TurnItemsView::Summary => items.last().cloned().into_iter().collect(),
        TurnItemsView::NotLoaded => vec![],
    };
    completed.turn.items_view = view;
    let event = observed(notification);
    let mut output = output();
    output.output = aggregate.into();
    output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let mut agent_output = AgentOutput::default();
    assert!(observe_event(&mut output, &mut agent_output, &event, &binding).unwrap());
    owner
        .publish(
            &config(),
            task.request_id().as_str(),
            PendingNativeTurn {
                payload,
                binding,
                event,
                messages: Some(messages),
                teacher_answer: None,
                passive_answer: None,
                plain_without_cognitive_context: false,
            },
            &output,
        )
        .unwrap();
    owner.take(task.request_id().as_str()).unwrap().unwrap()
}

#[test]
fn action_choice_uses_only_unique_typed_final_and_binds_complete_capture() {
    let task = task();
    let original = capture(
        &task,
        vec![
            message(
                "commentary",
                Some("commentary"),
                "{\"action_id\":\"reject\"}",
            ),
            message("final", Some("final_answer"), "{\"action_id\":\"accept\"}"),
        ],
        TurnItemsView::Summary,
        "{\"action_id\":\"reject\"}{\"action_id\":\"accept\"}",
    );
    let selected = task.observe(&original).unwrap();
    assert_eq!(
        (
            selected.action_id().as_str(),
            selected.final_item_id(),
            selected.task_digest(),
            selected.native_turn().digest(),
            selected.authority()
        ),
        (
            "accept",
            "final",
            task.digest(),
            original.digest(),
            AuthorityPosture::DENY_ALL
        )
    );
    let changed_aggregate = capture(
        &task,
        vec![message(
            "final",
            Some("final_answer"),
            "{\"action_id\":\"accept\"}",
        )],
        TurnItemsView::Full,
        "different retained aggregate",
    );
    assert_ne!(
        selected.source_digest(),
        task.observe(&changed_aggregate).unwrap().source_digest()
    );
    let changed_messages = capture(
        &task,
        vec![
            message(
                "commentary",
                Some("commentary"),
                "different actual commentary item",
            ),
            message("final", Some("final_answer"), "{\"action_id\":\"accept\"}"),
        ],
        TurnItemsView::Summary,
        "{\"action_id\":\"reject\"}{\"action_id\":\"accept\"}",
    );
    // Same old terminal/output digest cannot hide a changed actual event stream.
    assert_eq!(original.digest(), changed_messages.digest());
    let changed = task.observe(&changed_messages).unwrap();
    assert_ne!(
        selected.final_answer_digest(),
        changed.final_answer_digest()
    );
    assert_ne!(selected.source_digest(), changed.source_digest());
}

#[test]
fn action_choice_rejects_posthoc_meaning_order_input_and_owner_changes() {
    let original_task = task();
    let original = capture(
        &original_task,
        vec![message(
            "final",
            Some("final_answer"),
            "{\"action_id\":\"accept\"}",
        )],
        TurnItemsView::Full,
        "actual final",
    );
    for change in 0..7 {
        let mut spec = spec();
        let mut config = config();
        let mut request_id = "message-a";
        match change {
            0 => spec.ordered_candidates[0].meaning = "Reject the reviewed patch".into(),
            1 => spec.ordered_candidates.swap(/*a*/ 0, /*b*/ 1),
            2 => spec.complete_input.push_str(" additional input"),
            3 => spec.instruction.push_str(" with another rule"),
            4 => config.generation = 2,
            5 => config.model = "different-model".into(),
            _ => request_id = "another-request",
        }
        let changed =
            FrozenNativeActionTaskV1::new(&config, StableId::new(request_id).unwrap(), spec)
                .unwrap();
        assert_eq!(
            changed.observe(&original).err(),
            Some(NativeActionCaptureErrorV1::CaptureMismatch)
        );
        if [0, 1, 3].contains(&change) {
            assert_ne!(
                changed.interpretation_digest(),
                original_task.interpretation_digest()
            );
        } else {
            assert_eq!(
                changed.interpretation_digest(),
                original_task.interpretation_digest()
            );
        }
    }
}

#[test]
fn action_choice_refuses_missing_unknown_and_multiple_final_items() {
    let task = task();
    let final_item = || message("final", Some("final_answer"), "{\"action_id\":\"accept\"}");
    let cases = [
        (TurnItemsView::NotLoaded, vec![]),
        (TurnItemsView::Full, vec![]),
        (
            TurnItemsView::Full,
            vec![message(
                "unknown",
                /*phase*/ None,
                "{\"action_id\":\"accept\"}",
            )],
        ),
        (
            TurnItemsView::Full,
            vec![message(
                "commentary",
                Some("commentary"),
                "{\"action_id\":\"accept\"}",
            )],
        ),
        (
            TurnItemsView::Full,
            vec![
                final_item(),
                message(
                    "another-final",
                    Some("final_answer"),
                    "{\"action_id\":\"accept\"}",
                ),
            ],
        ),
        (
            TurnItemsView::Summary,
            vec![
                final_item(),
                message(
                    "another-final",
                    Some("final_answer"),
                    "{\"action_id\":\"accept\"}",
                ),
            ],
        ),
        (
            TurnItemsView::Full,
            vec![message("unknown", /*phase*/ None, "interim"), final_item()],
        ),
    ];
    for (view, items) in cases {
        let original = capture(&task, items, view, "{\"action_id\":\"accept\"}");
        assert_eq!(
            task.observe(&original).err(),
            Some(NativeActionCaptureErrorV1::UnavailableFinalAnswer)
        );
    }
}

#[test]
fn action_choice_refuses_json_extraction_ambiguous_keys_and_unknown_actions() {
    let task = task();
    for text in [
        "accept",
        "Here: {\"action_id\":\"accept\"}",
        "```json\n{\"action_id\":\"accept\"}\n```",
        "{\"action_id\":\"accept\",\"action_id\":\"reject\"}",
        "{\"action_id\":\"accept\",\"extra\":1}",
        "{\"action_id\":\"unknown\"}",
        "{\"action_id\":[\"accept\",\"reject\"]}",
    ] {
        let original = capture(
            &task,
            vec![message("final", Some("final_answer"), text)],
            TurnItemsView::Full,
            text,
        );
        assert_eq!(
            task.observe(&original).err(),
            Some(NativeActionCaptureErrorV1::InvalidChoice)
        );
    }
}
