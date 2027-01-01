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
