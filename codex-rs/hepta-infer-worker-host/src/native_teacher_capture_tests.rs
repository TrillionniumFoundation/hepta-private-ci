//! Protocol fixtures prove provenance checks, not teacher quality or usefulness.
use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ThreadItem;

fn profile() -> NativeTeacherProfileV1 {
    NativeTeacherProfileV1::new(vec![
        StableId::new("read").unwrap(),
        StableId::new("abstain").unwrap(),
    ])
    .unwrap()
}

fn physical(profile: &NativeTeacherProfileV1) -> (PendingNativeTurn, NativeRunOutput) {
    let (mut pending, _) = pending();
    let mut params: TurnStartParams = serde_json::from_slice(&pending.payload).unwrap();
    params.output_schema = Some(profile.output_schema().clone());
    pending.payload = serde_json::to_vec(&params).unwrap();
    pending.binding.intent.payload_digest = Digest32::of_bytes(&pending.payload);
    pending.binding.intent.lease_payload_digest = pending.binding.intent.payload_digest;
    let mut output = super::super::output();
    let mut agent_output = AgentOutput::default();
    assert!(
        observe_event(
            &mut output,
            &mut agent_output,
            &pending.event,
            &pending.binding
        )
        .unwrap()
    );
    output.owner_authority = NativeOwnerAuthority::ObservedReady;
    output.output = "fixture observed output".into();
    (pending, output)
}

fn completed(text: &str, phase: serde_json::Value) -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: serde_json::from_value::<ThreadItem>(serde_json::json!({
            "type": "agentMessage", "id": "final-item", "text": text, "phase": phase,
        }))
        .unwrap(),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        completed_at_ms: 100,
    })
}

#[test]
fn teacher_profile_refuses_ambiguous_or_unbounded_action_spaces() {
    assert!(StableId::new("not an identifier").is_err());
    for actions in [
        vec!["read".to_string()],
        vec!["read".to_string(), "read".to_string()],
        (0..17).map(|index| format!("action{index}")).collect(),
        vec!["read".to_string(), "a".repeat(/*n*/ 33)],
        vec!["read".to_string(), "action:read".to_string()],
    ] {
        assert!(
            NativeTeacherProfileV1::new(
                actions
                    .into_iter()
                    .map(|id| StableId::new(id).unwrap())
                    .collect(),
            )
            .is_err()
        );
    }
}

#[test]
fn visible_label_requires_one_exact_completed_final_message() {
    for change in 0..16 {
        let profile = profile();
        let owner = owner(1024 * 1024).with_teacher_profile(profile.clone());
        let (mut pending, output) = physical(&profile);
        let mut capture = TeacherAnswerCapture::new(&profile);
        let mut notification =
            completed(r#"{"action_id":"read"}"#, serde_json::json!("final_answer"));
        match change {
            1 => {
                if let ServerNotification::ItemCompleted(value) = &mut notification {
                    value.thread_id = "other-thread".into();
                }
            }
            2 => {
                if let ServerNotification::ItemCompleted(value) = &mut notification {
                    value.turn_id = "other-turn".into();
                }
            }
            3 => {
                notification = completed(r#"{"action_id":"read"}"#, serde_json::json!("commentary"))
            }
            4 => notification = completed(r#"{"action_id":"read"}"#, serde_json::Value::Null),
            5 => {
                notification = completed(
                    r#"{"action_id":"unknown"}"#,
                    serde_json::json!("final_answer"),
                )
            }
            6 => {
                notification = completed(
                    r#"{"action_id":"read","extra":1}"#,
                    serde_json::json!("final_answer"),
                )
            }
            7 => {
                notification = completed(
                    r#"{"action_id":"read","action_id":"abstain"}"#,
                    serde_json::json!("final_answer"),
                )
            }
            8 => {
                notification = completed(&" ".repeat(/*n*/ 1025), serde_json::json!("final_answer"))
            }
            9 => {
                notification =
                    ServerNotification::AgentMessageDelta(AgentMessageDeltaNotification {
                        thread_id: "thread-a".into(),
                        turn_id: "turn-a".into(),
                        item_id: "final-item".into(),
                        delta: r#"{"action_id":"read"}"#.into(),
                    })
            }
            15 => {
                if let ServerNotification::ItemCompleted(value) = &mut notification
                    && let ThreadItem::AgentMessage { id, .. } = &mut value.item
                {
                    *id = "x".repeat(/*n*/ 8192);
                }
            }
            _ => {}
        }
        let event = if change == 10 {
            RemoteAppServerObservedEvent::from_test_event(
                AppServerEvent::ServerNotification(Box::new(notification)),
                /*connection_id*/ 8,
                Some("test-app-server".into()),
                Some("/home/agent".into()),
            )
        } else {
            observed(notification)
        };
        if change != 12 {
            capture.observe(&event, &pending.binding);
        }
        if change == 11 {
            capture.observe(&event, &pending.binding);
        }
        if change == 13 {
            capture.observe(
                &observed(ServerNotification::AgentMessageDelta(
                    AgentMessageDeltaNotification {
                        thread_id: "thread-a".into(),
                        turn_id: "turn-a".into(),
                        item_id: "final-item".into(),
                        delta: "changed after completion".into(),
                    },
                )),
                &pending.binding,
            );
        }
        if change == 14 {
            capture.observe(
                &observed(completed(
                    r#"{"action_id":"read"}"#,
                    serde_json::json!("commentary"),
                )),
                &pending.binding,
            );
        }
        pending.teacher_answer = capture.finish();
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        let captured = owner.get("message-a").unwrap().unwrap();
        assert_eq!(captured.teacher_profile_digest(), Some(profile.digest()));
        assert_eq!(
            captured.teacher_answer().is_some(),
            change == 0,
            "case {change}"
        );
        assert_eq!(
            serde_json::from_slice::<NativeRunOutput>(captured.output_payload()).unwrap(),
            output
        );
        if let Some(answer) = captured.teacher_answer() {
            assert_eq!(answer.action_id().as_str(), "read");
            assert_eq!(answer.item_id().as_str(), "final-item");
            assert_eq!(answer.profile_digest(), profile.digest());
            assert_eq!(
                answer.request_digest(),
                codex_request_digest(captured.binding())
            );
            assert_eq!(
                Some(answer.terminal_correlation_digest().to_string()),
                output.codex_terminal_correlation_digest
            );
            assert_eq!(
                answer.authority(),
                codex_hepta_types::AuthorityPosture::DENY_ALL
            );
        }
    }
}

#[test]
fn schema_mismatch_and_added_message_capacity_refuse_capture() {
    let profile = profile();
    let (pending, output) = pending();
    let owner = owner(1024 * 1024).with_teacher_profile(profile.clone());
    assert!(
        owner
            .publish(&config(), "message-a", pending, &output)
            .is_err()
    );
    assert!(owner.get("message-a").unwrap().is_none());

    // Refusal must precede decoding a request that cannot fit the capture.
    let (mut oversized, output) = physical(&profile);
    oversized.payload = vec![b'!'; 1025];
    oversized.binding.intent.payload_digest = Digest32::of_bytes(&oversized.payload);
    let small = super::owner(/*maximum_payload_bytes*/ 1024).with_teacher_profile(profile.clone());
    small
        .publish(&config(), "message-a", oversized, &output)
        .unwrap();
    assert_eq!(small.capacity_refusals().unwrap(), 1);
    assert!(small.get("message-a").unwrap().is_none());

    let (mut pending, output) = physical(&profile);
    let mut capture = TeacherAnswerCapture::new(&profile);
    capture.observe(
        &observed(completed(
            r#"{"action_id":"read"}"#,
            serde_json::json!("final_answer"),
        )),
        &pending.binding,
    );
    pending.teacher_answer = capture.finish();
    let AppServerEvent::ServerNotification(notification) = pending.event.event() else {
        panic!("terminal fixture");
    };
    let ServerNotification::TurnCompleted(terminal) = notification.as_ref() else {
        panic!("terminal fixture");
    };
    let original_bytes = pending.payload.len()
        + serde_json::to_vec(terminal).unwrap().len()
        + serde_json::to_vec(&output).unwrap().len();
    let bounded = super::owner(original_bytes).with_teacher_profile(profile);
    bounded
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    assert!(output.succeeded());
}
