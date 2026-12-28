use super::*;

#[path = "native_passive_output_tests.rs"]
mod passive_tests;
#[path = "native_teacher_capture_tests.rs"]
mod teacher_tests;

pub(super) fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: std::env::temp_dir().join("native-capture-control.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".to_string(),
        timeout: Duration::from_secs(20),
    }
}

pub(super) fn owner(maximum_payload_bytes: usize) -> NativeTurnObservationOwnerV1 {
    let config = config();
    NativeTurnObservationOwnerV1::new(
        config.agent_id,
        config.generation,
        config.model,
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes,
        },
    )
    .unwrap()
}

pub(super) fn pending() -> (PendingNativeTurn, NativeRunOutput) {
    pending_with_text("bounded fixture input", "fixture observed output")
}

fn pending_with_text(input_text: &str, output_text: &str) -> (PendingNativeTurn, NativeRunOutput) {
    let params = TurnStartParams {
        thread_id: "thread-a".into(),
        client_user_message_id: Some("message-a".into()),
        input: vec![UserInput::Text {
            text: input_text.into(),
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
    let event = observed(terminal("thread-a", "turn-a", TurnStatus::Completed));
    let mut output = output();
    let mut agent_output = AgentOutput::default();
    assert!(observe_event(&mut output, &mut agent_output, &event, &binding).unwrap());
    output.owner_authority = NativeOwnerAuthority::ObservedReady;
    output.output = output_text.into();
    (
        PendingNativeTurn {
            payload,
            binding,
            event,
            teacher_answer: None,
            passive_answer: None,
            messages: None,
            plain_without_cognitive_context: false,
        },
        output,
    )
}

#[test]
fn capture_rejects_changed_payload_identity_transport_and_terminal() {
    for change in 0..5 {
        let owner = owner(1024 * 1024);
        let (mut pending, output) = pending();
        match change {
            0 => pending.payload.push(b' '),
            1 => pending.binding.intent.thread_id = StableId::new("wrong-thread").unwrap(),
            2 => {
                pending.event = observed(terminal("thread-a", "wrong-turn", TurnStatus::Completed))
            }
            3 => pending.event = observed(terminal("thread-a", "turn-a", TurnStatus::Failed)),
            _ => {
                pending.event = RemoteAppServerObservedEvent::from_test_event(
                    AppServerEvent::ServerNotification(Box::new(terminal(
                        "thread-a",
                        "turn-a",
                        TurnStatus::Completed,
                    ))),
                    8,
                    Some("test-app-server".into()),
                    Some("/home/agent".into()),
                )
            }
        }
        assert!(
            owner
                .publish(&config(), "message-a", pending, &output)
                .is_err()
        );
        assert!(owner.get("message-a").unwrap().is_none());
    }
    let mut wrong = config();
    wrong.generation = 2;
    assert!(
        AppServerModelDriver::new(wrong)
            .unwrap()
            .with_observation_owner(Arc::new(owner(1024)))
            .is_err()
    );
}

#[test]
fn unsuccessful_settlement_and_capacity_never_publish_a_success_sample() {
    for change in 0..5 {
        let owner = owner(1024 * 1024);
        let (pending, mut output) = pending();
        match change {
            0 => output.status = NativeRunStatus::Failed,
            1 => output.boundary_status = NativeBoundaryStatus::Cancelled,
            2 => {
                output.owner_authority = NativeOwnerAuthority::Lost {
                    reason: "revoked".into(),
                }
            }
            3 => output.stop_reason = Some("settlement rejected".into()),
            _ => output.terminal_observed = false,
        }
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        assert!(owner.get("message-a").unwrap().is_none());
    }
    let bounded = owner(1);
    let (pending, output) = pending();
    bounded
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    let available = owner(1024 * 1024);
    let (pending, output) = self::pending();
    available
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    let captured = available.take("message-a").unwrap().unwrap();
    assert_eq!(
        captured.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(captured.output_payload()).unwrap(),
        output
    );
    assert!(available.get("message-a").unwrap().is_none());
    let (pending, output) = self::pending();
    available
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    assert!(available.get("message-a").unwrap().is_some());
}

#[test]
fn final_capture_is_opt_in_and_absence_preserves_the_original_settled_output() {
    for enabled in [false, true] {
        let owner = owner(1024 * 1024);
        let owner = if enabled {
            owner.with_final_answer_capture()
        } else {
            owner
        };
        let (pending, output) = pending();
        owner
            .publish(&config(), "message-a", pending, &output)
            .unwrap();
        let captured = owner.take("message-a").unwrap().unwrap();
        pretty_assertions::assert_eq!(
            captured.final_answer().err(),
            Some(NativeFinalAnswerRejectionV1::StreamUnavailable)
        );
        pretty_assertions::assert_eq!(owner.final_answer_refusals().unwrap(), u64::from(enabled));
        pretty_assertions::assert_eq!(owner.capacity_refusals().unwrap(), 0);
        pretty_assertions::assert_eq!(
            serde_json::from_slice::<NativeRunOutput>(captured.output_payload()).unwrap(),
            output
        );
    }
}

// Shared authored transport fixture; the existing real Agentd/App Server test
// separately supplies the ordinary physical observation for the same round trip.
pub(super) fn captured_turn(input_text: &str, output_text: &str) -> NativeObservedTurnV1 {
    let available = owner(/*maximum_payload_bytes*/ 1024 * 1024);
    let (pending, output) = pending_with_text(input_text, output_text);
    available
        .publish(&config(), "message-a", pending, &output)
        .unwrap();
    available.take("message-a").unwrap().unwrap()
}
