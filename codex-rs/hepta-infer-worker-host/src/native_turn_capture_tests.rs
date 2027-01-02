use super::*;

pub(super) fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: std::env::temp_dir().join("native-capture-control.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").required_value(),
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
    .required_value()
}

pub(super) fn pending() -> (PendingNativeTurn, NativeRunOutput) {
    let params = TurnStartParams {
        thread_id: "thread-a".into(),
        client_user_message_id: Some("message-a".into()),
        input: vec![UserInput::Text {
            text: "bounded fixture input".into(),
            text_elements: vec![],
        }],
        ..Default::default()
    };
    let payload = serde_json::to_vec(&params).required_value();
    let mut binding = binding();
    binding.intent.payload_digest = Digest32::of_bytes(&payload);
    binding.intent.lease_payload_digest = binding.intent.payload_digest;
    binding
        .intent
        .app_server_binding
        .as_mut()
        .required_value()
        .user_input_digest =
        Digest32::of_bytes(&serde_json::to_vec(&params.input).required_value());
    let event = observed(terminal("thread-a", "turn-a", TurnStatus::Completed));
    let mut output = output();
    let mut messages = AgentMessageOutput::default();
    assert!(observe_event(&mut output, &mut messages, &event, &binding).required_value());
    output.owner_authority = NativeOwnerAuthority::ObservedReady;
    output.output = "fixture observed output".into();
    (
        PendingNativeTurn {
            payload,
            binding,
            event,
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
            1 => pending.binding.intent.thread_id = StableId::new("wrong-thread").required_value(),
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
                    /*connection_id*/ 8,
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
        assert!(owner.get("message-a").required_value().is_none());
    }
    let mut wrong = config();
    wrong.generation = 2;
    assert!(
        AppServerModelDriver::new(wrong)
            .required_value()
            .with_observation_owner(Arc::new(owner(/*maximum_payload_bytes*/ 1024)))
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
            .required_value();
        assert!(owner.get("message-a").required_value().is_none());
    }
    let bounded = owner(/*maximum_payload_bytes*/ 1);
    let (pending, output) = pending();
    bounded
        .publish(&config(), "message-a", pending, &output)
        .required_value();
    assert!(bounded.get("message-a").required_value().is_none());
    assert_eq!(bounded.capacity_refusals().required_value(), 1);
    let available = owner(1024 * 1024);
    let (pending, output) = self::pending();
    available
        .publish(&config(), "message-a", pending, &output)
        .required_value();
    let captured = available
        .take("message-a")
        .required_value()
        .required_value();
    assert_eq!(
        captured.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(captured.output_payload()).required_value(),
        output
    );
    assert!(available.get("message-a").required_value().is_none());
    let (pending, output) = self::pending();
    available
        .publish(&config(), "message-a", pending, &output)
        .required_value();
    assert!(available.get("message-a").required_value().is_some());
}

#[test]
fn capture_replay_retains_exact_payload_arcs_and_rejects_changed_output() {
    let config = config();
    let owner = NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 2,
            maximum_payload_bytes: 1024 * 1024,
        },
    )
    .unwrap();
    let (first, output) = pending();
    owner.publish(&config, "message-a", first, &output).unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    let (again, same_output) = pending();
    owner
        .publish(&config, "message-a", again, &same_output)
        .unwrap();
    let same = owner.get("message-a").unwrap().unwrap();
    assert_eq!(same.digest(), captured.digest());
    assert_eq!(
        same.request_payload().as_ptr(),
        captured.request_payload().as_ptr()
    );
    assert_eq!(
        same.terminal_payload().as_ptr(),
        captured.terminal_payload().as_ptr()
    );
    assert_eq!(
        same.output_payload().as_ptr(),
        captured.output_payload().as_ptr()
    );
    let (changed, mut changed_output) = pending();
    changed_output.output.push_str(" changed");
    assert!(
        owner
            .publish(&config, "message-a", changed, &changed_output)
            .is_err()
    );
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
    let retained = owner.take("message-a").unwrap().unwrap();
    assert_eq!(retained.digest(), captured.digest());
    assert_eq!(retained.output_payload(), captured.output_payload());
    assert!(owner.get("").unwrap().is_none());
    assert!(owner.get(&"x".repeat(129)).unwrap().is_none());
    assert!(owner.take("absent").unwrap().is_none());
}

#[test]
fn capture_capacity_precedes_replay_and_take_releases_only_owner_budget() {
    let owner = owner(1024 * 1024);
    let (first, output) = pending();
    owner
        .publish(&config(), "message-a", first, &output)
        .unwrap();
    let outside = owner.get("message-a").unwrap().unwrap();
    let (replay, mut changed) = pending();
    changed.output.push_str(" would differ");
    owner
        .publish(&config(), "message-a", replay, &changed)
        .unwrap();
    assert_eq!(owner.capacity_refusals().unwrap(), 1);
    assert_eq!(
        owner.get("message-a").unwrap().unwrap().digest(),
        outside.digest()
    );
    let removed = owner.take("message-a").unwrap().unwrap();
    assert_eq!(
        removed.output_payload().as_ptr(),
        outside.output_payload().as_ptr()
    );
    assert!(owner.take("message-a").unwrap().is_none());
    let (next, mut next_output) = pending();
    next_output.output.push_str(" newly observed");
    owner
        .publish(&config(), "message-a", next, &next_output)
        .unwrap();
    let next = owner.get("message-a").unwrap().unwrap();
    assert_ne!(next.digest(), outside.digest());
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(outside.output_payload()).unwrap(),
        output
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(next.output_payload()).unwrap(),
        next_output
    );
    assert_eq!(owner.capacity_refusals().unwrap(), 1);
}

#[test]
fn capture_serialized_payload_ceiling_refuses_without_publishing() {
    let (probe, output) = pending();
    let request_bytes = probe.payload.len();
    let bounded = owner(request_bytes + 1);
    bounded
        .publish(&config(), "message-a", probe, &output)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    let available = owner(1024 * 1024);
    let (probe, output) = pending();
    available
        .publish(&config(), "message-a", probe, &output)
        .unwrap();
    let captured = available.get("message-a").unwrap().unwrap();
    let exact_bytes = captured.request_payload().len()
        + captured.terminal_payload().len()
        + captured.output_payload().len();
    let exact = owner(exact_bytes);
    let (probe, output) = pending();
    exact
        .publish(&config(), "message-a", probe, &output)
        .unwrap();
    assert!(exact.get("message-a").unwrap().is_some());
    assert_eq!(exact.capacity_refusals().unwrap(), 0);
}

#[test]
fn capture_one_shared_owner_serializes_concurrent_replays_gets_and_take() {
    let config = config();
    let owner = Arc::new(
        NativeTurnObservationOwnerV1::new(
            config.agent_id.clone(),
            config.generation,
            config.model.clone(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 2,
                maximum_payload_bytes: 1024 * 1024,
            },
        )
        .unwrap(),
    );
    let (first, output) = pending();
    owner.publish(&config, "message-a", first, &output).unwrap();
    let before = owner.get("message-a").unwrap().unwrap();
    let threads: Vec<_> = (0..8)
        .map(|_| {
            let owner = owner.clone();
            std::thread::spawn(move || {
                for _ in 0..8 {
                    let (replay, output) = pending();
                    owner
                        .publish(&self::config(), "message-a", replay, &output)
                        .unwrap();
                    assert!(owner.get("message-a").unwrap().is_some());
                }
            })
        })
        .collect();
    for thread in threads {
        thread.join().unwrap();
    }
    let after = owner.take("message-a").unwrap().unwrap();
    assert_eq!(before.digest(), after.digest());
    assert_eq!(
        before.request_payload().as_ptr(),
        after.request_payload().as_ptr()
    );
    assert!(owner.get("message-a").unwrap().is_none());
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
}

#[test]
fn capture_large_replay_uses_complete_payloads_beyond_generic_buffer_capacity() {
    let config = config();
    let owner = NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 2,
            maximum_payload_bytes: 16 * 1024 * 1024,
        },
    )
    .unwrap();
    let (first, mut output) = pending();
    output.output = "x".repeat(1_100_000);
    owner.publish(&config, "message-a", first, &output).unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    assert!(captured.output_payload().len() > 1024 * 1024);
    let (replay, _) = pending();
    owner
        .publish(&config, "message-a", replay, &output)
        .unwrap();
    let same = owner.get("message-a").unwrap().unwrap();
    assert_eq!(same.digest(), captured.digest());
    assert_eq!(
        same.output_payload().as_ptr(),
        captured.output_payload().as_ptr()
    );
    let (changed, _) = pending();
    output.output.replace_range(1_099_999.., "y");
    let error = owner
        .publish(&config, "message-a", changed, &output)
        .unwrap_err();
    assert_eq!(error.to_string(), "native capture changed request replay");
    let retained = owner.take("message-a").unwrap().unwrap();
    assert_eq!(retained.output_payload(), captured.output_payload());
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
}
