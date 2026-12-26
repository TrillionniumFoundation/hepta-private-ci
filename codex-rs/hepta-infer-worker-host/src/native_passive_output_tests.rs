//! Protocol fixtures exercise refusal and settlement; provider quality is not measured.
use super::*;
use codex_app_server_protocol::ItemCompletedNotification;
use codex_app_server_protocol::ThreadItem;

fn completed(id: &str, text: &str, phase: serde_json::Value) -> ServerNotification {
    ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: serde_json::from_value::<ThreadItem>(serde_json::json!({
            "type": "agentMessage", "id": id, "text": text, "phase": phase,
        }))
        .unwrap(),
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        completed_at_ms: 100,
    })
}

fn physical(text: &str) -> (PendingNativeTurn, NativeRunOutput) {
    let (mut pending, output) = super::pending();
    let mut capture = PassiveAnswerCapture::new();
    capture.observe(
        &observed(completed(
            "passive-final",
            text,
            serde_json::json!("final_answer"),
        )),
        &pending.binding,
    );
    pending.passive_answer = capture.finish();
    (pending, output)
}

#[test]
fn passive_projection_requires_one_explicit_final_at_the_observed_terminal_cut() {
    for change in 0..16 {
        let capture_owner = owner(1024 * 1024).with_passive_visible_capture();
        let (mut pending, output) = super::pending();
        let mut collector = PassiveAnswerCapture::new();
        let text = "原样保留，without an action schema.\n\"quoted\"";
        let mut notification = completed("passive-final", text, serde_json::json!("final_answer"));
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
            3 => notification = completed("passive-final", text, serde_json::json!("commentary")),
            4 => notification = completed("passive-final", text, serde_json::Value::Null),
            5 => notification = completed("passive-final", "", serde_json::json!("final_answer")),
            6 => {
                notification = completed(
                    "passive-final",
                    &"中".repeat(/*n*/ 2731),
                    serde_json::json!("final_answer"),
                )
            }
            7 => {
                if let ServerNotification::ItemCompleted(value) = &mut notification {
                    value.completed_at_ms = -1;
                }
            }
            14 => {
                notification = completed(
                    &"x".repeat(/*n*/ 8192),
                    text,
                    serde_json::json!("final_answer"),
                )
            }
            _ => {}
        }
        if change == 13 {
            for index in 0..64 {
                collector.observe(
                    &observed(completed(
                        &format!("comment-{index}"),
                        "visible commentary",
                        serde_json::json!("commentary"),
                    )),
                    &pending.binding,
                );
            }
        }
        let event = if change == 8 {
            RemoteAppServerObservedEvent::from_test_event(
                AppServerEvent::ServerNotification(Box::new(notification)),
                /*connection_id*/ 8,
                Some("test-app-server".into()),
                Some("/home/agent".into()),
            )
        } else {
            observed(notification)
        };
        if change != 15 {
            collector.observe(&event, &pending.binding);
        }
        match change {
            9 => collector.observe(&event, &pending.binding),
            10 => collector.observe(
                &observed(completed(
                    "second-final",
                    "another answer",
                    serde_json::json!("final_answer"),
                )),
                &pending.binding,
            ),
            11 => collector.observe(
                &observed(ServerNotification::AgentMessageDelta(
                    AgentMessageDeltaNotification {
                        thread_id: "thread-a".into(),
                        turn_id: "turn-a".into(),
                        item_id: "passive-final".into(),
                        delta: "late change before terminal".into(),
                    },
                )),
                &pending.binding,
            ),
            12 => collector.observe(
                &observed(completed(
                    "passive-final",
                    text,
                    serde_json::json!("commentary"),
                )),
                &pending.binding,
            ),
            _ => {}
        }
        pending.passive_answer = collector.finish();
        capture_owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        let captured = capture_owner.get("message-a").unwrap().unwrap();
        assert_eq!(
            captured.passive_answer().is_some(),
            change == 0,
            "case {change}"
        );
        assert!(captured.teacher_profile_digest().is_none());
        assert!(captured.teacher_answer().is_none());
        assert_eq!(
            serde_json::from_slice::<NativeRunOutput>(captured.output_payload()).unwrap(),
            output
        );
        if let Some(answer) = captured.passive_answer() {
            let projection: serde_json::Value =
                serde_json::from_slice(answer.message_payload()).unwrap();
            assert_eq!(projection[4], text);
            assert_eq!(answer.item_id().as_str(), "passive-final");
            assert_eq!(
                answer.request_digest(),
                codex_request_digest(captured.binding())
            );
            assert_eq!(
                Some(answer.terminal_correlation_digest().to_string()),
                output.codex_terminal_correlation_digest
            );
            assert_eq!(
                answer.terminal_payload_digest(),
                Digest32::of_bytes(captured.terminal_payload())
            );
            assert_eq!(
                answer.authority(),
                codex_hepta_types::AuthorityPosture::DENY_ALL
            );
            assert_ne!(answer.digest(), captured.digest());
        }
    }
}

#[test]
fn passive_capture_is_opt_in_schema_free_and_counts_encoded_projection_bytes() {
    let (pending, output) = physical("ordinary visible answer");
    assert!(
        owner(1024 * 1024)
            .publish(&config(), "message-a", pending, &output)
            .is_err()
    );
    let profile = NativeTeacherProfileV1::new(vec![
        StableId::new("read").unwrap(),
        StableId::new("abstain").unwrap(),
    ])
    .unwrap();
    assert!(
        AppServerModelDriver::new(config())
            .unwrap()
            .with_observation_owner(Arc::new(
                owner(1024 * 1024)
                    .with_passive_visible_capture()
                    .with_teacher_profile(profile)
            ))
            .is_err()
    );
    let passive_owner = owner(1024 * 1024).with_passive_visible_capture();
    let (mut pending, _) = physical("ordinary visible answer");
    let mut request: TurnStartParams = serde_json::from_slice(&pending.payload).unwrap();
    request.output_schema = Some(serde_json::json!({"type":"string"}));
    pending.payload = serde_json::to_vec(&request).unwrap();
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
    assert!(
        passive_owner
            .publish(&config(), "message-a", pending, &output)
            .is_err()
    );

    let text = "\"".repeat(/*n*/ 8192);
    let available = owner(1024 * 1024).with_passive_visible_capture();
    let (pending, output) = physical(&text);
    assert!(pending.passive_answer.as_ref().unwrap().bytes() > text.len());
    available
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let captured = available.get("message-a").unwrap().unwrap();
    let projection: serde_json::Value =
        serde_json::from_slice(captured.passive_answer().unwrap().message_payload()).unwrap();
    assert_eq!(projection[4], text);
    let base_bytes = captured.request_payload().len()
        + captured.terminal_payload().len()
        + captured.output_payload().len();
    let bounded = owner(base_bytes).with_passive_visible_capture();
    let (pending, output) = physical(&text);
    bounded
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);

    let (pending, mut output) = physical("already observed but not successful");
    output.boundary_status = NativeBoundaryStatus::Cancelled;
    let unsuccessful = owner(1024 * 1024).with_passive_visible_capture();
    unsuccessful
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(unsuccessful.get("message-a").unwrap().is_none());
}
