use super::*;

fn config() -> NativeWorkerConfig {
    NativeWorkerConfig {
        agentd_socket: std::env::temp_dir().join("native-capture-control.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "provider-model".to_string(),
        timeout: Duration::from_secs(20),
    }
}

fn owner(maximum_payload_bytes: usize) -> NativeTurnObservationOwnerV1 {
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

fn pending() -> (PendingNativeTurn, NativeRunOutput) {
    let params = TurnStartParams {
        thread_id: "thread-a".into(),
        client_user_message_id: Some("message-a".into()),
        input: vec![UserInput::Text {
            text: "bounded fixture input".into(),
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
    assert!(observe_event(&mut output, &event, &binding).unwrap());
    output.owner_authority = NativeOwnerAuthority::ObservedReady;
    output.output = "fixture observed output".into();
    (
        PendingNativeTurn {
            payload,
            binding,
            event,
            intelligence_source: None,
        },
        output,
    )
}

fn journal(
    output: Option<NativeRunOutput>,
) -> (tempfile::TempDir, DurableInferenceControl, NativeRunRecord) {
    let directory = tempfile::tempdir().unwrap();
    let capacity = 8;
    let maximum_in_flight = 1;
    let mut control =
        DurableInferenceControl::open(directory.path().join("native"), capacity).unwrap();
    let (pending, _) = pending();
    let intent = &pending.binding.intent;
    let app = intent.app_server_binding.as_ref().unwrap();
    let config = config();
    control
        .reserve_native(
            codex_hepta_infer_core::durable_control::native::NativeRequest {
                request_id: "message-a".into(),
                principal_id: config.agent_id.to_string(),
                worker_generation: config.generation,
                model: config.model,
                payload_digest: app.source_admission_digest.to_string(),
            },
            maximum_in_flight,
        )
        .unwrap();
    let dispatched = control
        .dispatch_native(
            "message-a",
            NativeDispatch {
                thread_id: intent.thread_id.to_string(),
                model_provider: "provider".into(),
                context_digest: Digest32::of_bytes(b"fixture context").to_string(),
                owner_context_digest: None,
                codex_payload_digest: Some(intent.payload_digest.to_string()),
                codex_request_digest: Some(codex_request_digest(intent).to_string()),
                app_server_version: Some(app.app_server_version.clone()),
                protocol_id: Some(app.protocol_id.to_string()),
                codex_source_admission_digest: Some(app.source_admission_digest.to_string()),
                codex_home_digest: Some(app.codex_home_digest.to_string()),
                codex_connection_id: Some(app.connection_id),
                codex_session_id: Some(app.session_id.to_string()),
                codex_deadline_ms: Some(intent.deadline_ms),
                codex_authority_epoch: Some(1),
                codex_revocation_revision: Some(1),
                codex_revocation_head_sha256: Some(
                    Digest32::of_bytes(b"fixture revocation").to_string(),
                ),
                codex_authority_witness_sha256: Some(
                    Digest32::of_bytes(b"fixture witness").to_string(),
                ),
            },
        )
        .unwrap();
    if let Some(output) = output {
        control
            .native_started("message-a", output.turn_id.clone())
            .unwrap();
        control.settle_native("message-a", output).unwrap();
    }
    (directory, control, dispatched)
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
        let (_directory, control, _) = journal(Some(output.clone()));
        assert!(
            owner
                .publish(&config(), "message-a", pending, &control)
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
    for change in 0..4 {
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
            _ => output.stop_reason = Some("settlement rejected".into()),
        }
        let (_directory, control, _) = journal(Some(output.clone()));
        owner
            .publish(&config(), "message-a", pending, &control)
            .unwrap();
        assert!(owner.get("message-a").unwrap().is_none());
    }
    let bounded = owner(1);
    let (pending, output) = pending();
    let (_bounded_directory, control, _) = journal(Some(output));
    bounded
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    let available = owner(1024 * 1024);
    let (pending, output) = self::pending();
    available
        .publish(&config(), "message-a", pending, &control)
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
    let (pending, _) = self::pending();
    available
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    assert!(available.get("message-a").unwrap().is_some());
}

#[path = "native_turn_source_tests.rs"]
mod source_tests;

// Field order closes the owned journal before removing its directory on all OSes.
struct SettledJournal {
    control: DurableInferenceControl,
    _directory: tempfile::TempDir,
}

fn settled(output: &NativeRunOutput) -> SettledJournal {
    let (directory, control, _) = journal(Some(output.clone()));
    SettledJournal {
        control,
        _directory: directory,
    }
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
    owner
        .publish(&config, "message-a", first, &settled(&output).control)
        .unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    let (again, same_output) = pending();
    owner
        .publish(&config, "message-a", again, &settled(&same_output).control)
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
            .publish(
                &config,
                "message-a",
                changed,
                &settled(&changed_output).control
            )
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
        .publish(&config(), "message-a", first, &settled(&output).control)
        .unwrap();
    let outside = owner.get("message-a").unwrap().unwrap();
    let (replay, mut changed) = pending();
    changed.output.push_str(" would differ");
    owner
        .publish(&config(), "message-a", replay, &settled(&changed).control)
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
        .publish(&config(), "message-a", next, &settled(&next_output).control)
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
        .publish(&config(), "message-a", probe, &settled(&output).control)
        .unwrap();
    assert!(bounded.get("message-a").unwrap().is_none());
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    let available = owner(1024 * 1024);
    let (probe, output) = pending();
    available
        .publish(&config(), "message-a", probe, &settled(&output).control)
        .unwrap();
    let captured = available.get("message-a").unwrap().unwrap();
    let exact_bytes = captured.request_payload().len()
        + captured.terminal_payload().len()
        + captured.output_payload().len();
    let exact = owner(exact_bytes);
    let (probe, output) = pending();
    exact
        .publish(&config(), "message-a", probe, &settled(&output).control)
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
    owner
        .publish(&config, "message-a", first, &settled(&output).control)
        .unwrap();
    let before = owner.get("message-a").unwrap().unwrap();
    let threads: Vec<_> = (0..8)
        .map(|_| {
            let owner = owner.clone();
            std::thread::spawn(move || {
                for _ in 0..8 {
                    let (replay, output) = pending();
                    owner
                        .publish(
                            &self::config(),
                            "message-a",
                            replay,
                            &settled(&output).control,
                        )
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
    // The original durable admission permits at most 1 MiB of raw output.
    // Its complete serialized NativeRunOutput still exceeds the generic 1 MiB
    // buffer, preserving this capture-state regression without bypassing settle.
    output.output = "x".repeat(1024 * 1024);
    owner
        .publish(&config, "message-a", first, &settled(&output).control)
        .unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    assert!(captured.output_payload().len() > 1024 * 1024);
    let (replay, _) = pending();
    owner
        .publish(&config, "message-a", replay, &settled(&output).control)
        .unwrap();
    let same = owner.get("message-a").unwrap().unwrap();
    assert_eq!(same.digest(), captured.digest());
    assert_eq!(
        same.output_payload().as_ptr(),
        captured.output_payload().as_ptr()
    );
    let (changed, _) = pending();
    output.output.replace_range(1024 * 1024 - 1.., "y");
    let error = owner
        .publish(&config, "message-a", changed, &settled(&output).control)
        .unwrap_err();
    assert_eq!(error.to_string(), "native capture changed request replay");
    let retained = owner.take("message-a").unwrap().unwrap();
    assert_eq!(retained.output_payload(), captured.output_payload());
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
}
