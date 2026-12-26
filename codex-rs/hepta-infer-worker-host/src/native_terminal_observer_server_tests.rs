//! Transport/recovery qualification fixtures, not real user observations or
//! cryptographic authority qualification. The ledger still verifies signatures.
use super::super::*;
use super::*;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_hepta_agentd::NativeTerminalBoundaryV1;
use codex_hepta_agentd::NativeTerminalObservationV1;
use codex_hepta_agentd::NativeTerminalPhysicalStatusV1;
use codex_hepta_agentd::NativeTerminalRunBindingV1;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct Fixture {
    _directory: tempfile::TempDir,
    config: UnixNativeObserverConfigV1,
    owner: Arc<NativeTurnObservationOwnerV1>,
    payload: NativeObserverPayloadV1,
}

fn fixture() -> Fixture {
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .unwrap();
    let root = directory.path().canonicalize().unwrap();
    let config = UnixNativeObserverConfigV1 {
        socket: root.join("observer.sock"),
        uid: rustix::process::geteuid().as_raw(),
        principal_id: StableId::new("fixture-observer").unwrap(),
        timeout: Duration::from_secs(/*secs*/ 2),
    };
    let native = NativeWorkerConfig {
        agentd_socket: root.join("agentd.sock"),
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
        generation: 1,
        model: "fixture-model".into(),
        timeout: Duration::from_secs(/*secs*/ 2),
    };
    let owner = Arc::new(
        NativeTurnObservationOwnerV1::new(
            native.agent_id.clone(),
            /*generation*/ 1,
            native.model.clone(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 2,
                maximum_payload_bytes: 64 * 1024,
            },
        )
        .unwrap(),
    );
    let params = TurnStartParams {
        thread_id: "thread-a".into(),
        client_user_message_id: Some("request-a".into()),
        input: vec![UserInput::Text {
            text: "qualification input".into(),
            text_elements: vec![],
        }],
        ..Default::default()
    };
    let payload = serde_json::to_vec(&params).unwrap();
    let digest = Digest32::of_bytes(b"fixture-source-admission");
    let intent = CodexOperationIntent {
        operation_id: StableId::new(format!("native:{}", Digest32::of_bytes(b"request-a")))
            .unwrap(),
        thread_id: StableId::new("thread-a").unwrap(),
        method_id: StableId::new(TURN_START_METHOD_ID).unwrap(),
        payload_digest: Digest32::of_bytes(&payload),
        lease_payload_digest: Digest32::of_bytes(&payload),
        deadline_ms: 10_000,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: digest,
            agent_generation: Generation::new(/*value*/ 1).unwrap(),
            session_id: StableId::new("session-a").unwrap(),
            client_user_message_id: StableId::new("request-a").unwrap(),
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&params.input).unwrap()),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID).unwrap(),
            app_server_version: "fixture-server".into(),
            codex_home_digest: Digest32::of_bytes(b"/fixture/home"),
            connection_id: 7,
        }),
    };
    let binding = CodexTurnBinding {
        intent: intent.clone(),
        turn_id: StableId::new("turn-a").unwrap(),
    };
    let event = RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::ServerNotification(Box::new(ServerNotification::TurnCompleted(
            TurnCompletedNotification {
                thread_id: "thread-a".into(),
                turn: Turn {
                    id: "turn-a".into(),
                    items: vec![],
                    items_view: TurnItemsView::Full,
                    status: TurnStatus::Completed,
                    error: None,
                    started_at: None,
                    completed_at: None,
                    duration_ms: None,
                },
            },
        ))),
        /*connection_id*/ 7,
        /*server_version*/ Some("fixture-server".into()),
        /*codex_home*/ Some("/fixture/home".into()),
    );
    let mut output = NativeRunOutput {
        thread_id: "thread-a".into(),
        turn_id: "turn-a".into(),
        model: native.model.clone(),
        model_provider: "fixture-provider".into(),
        status: NativeRunStatus::Indeterminate,
        boundary_status: NativeBoundaryStatus::Indeterminate,
        output: "qualification output".into(),
        observed_output_tokens: None,
        terminal_observed: false,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: None,
    };
    let mut agent_output = agent_output::AgentOutput::default();
    assert!(observe_event(&mut output, &mut agent_output, &event, &binding).unwrap());
    owner
        .publish(
            &native,
            "request-a",
            PendingNativeTurn {
                payload,
                binding,
                event,
                teacher_answer: None,
                passive_answer: None,
                plain_without_cognitive_context: false,
            },
            &output,
        )
        .unwrap();
    let binding = NativeTerminalCaptureBindingV1 {
        observation: NativeTerminalObservationV1 {
            agent_id: native.agent_id.clone(),
            spawn_generation: 1,
            run_id: StableId::new("different-intelligence-run").unwrap(),
            handoff_revision: 1,
            context_digest: digest,
            envelope_digest: digest,
            operation_id: StableId::new("request-a").unwrap(),
            native_payload_digest: digest,
            thread_id: intent.thread_id.clone(),
            turn_id: StableId::new("turn-a").unwrap(),
            model: native.model,
            model_provider: output.model_provider.clone(),
            codex_request_digest: codex_request_digest(&intent),
            source_admission_digest: digest,
            correlation_digest: output
                .codex_terminal_correlation_digest
                .as_ref()
                .unwrap()
                .parse()
                .unwrap(),
            output_digest: Digest32::of_bytes(output.output.as_bytes()),
            output_tokens: None,
            physical_status: NativeTerminalPhysicalStatusV1::Completed,
            boundary: NativeTerminalBoundaryV1::Succeeded,
        },
        run: NativeTerminalRunBindingV1 {
            terminal_revision: 2,
            generation: 1,
            authority_epoch: 1,
            fence_digest: digest,
            deadline_ms: 10_000,
        },
        decision_record_id: StableId::new("decision-a").unwrap(),
        decision_event_digest: digest,
        decision_support_digest: digest,
        decision_snapshot_digest: digest,
        source_owner: native.agent_id.clone(),
        source_policy_id: digest,
        source_policy_revision: 1,
        source_support_digest: digest,
        consumer: native.agent_id.clone(),
        consumer_workspace_digest: digest,
        parameter_scope: "fixture".into(),
        artifact_consumer: native.agent_id,
    };
    Fixture {
        _directory: directory,
        config: config.clone(),
        owner,
        payload: NativeObserverPayloadV1 {
            schema_version: 1,
            binding_bytes: native_terminal_capture_payload_v1(&binding).unwrap(),
            expected_predecessor: digest.to_string(),
            ledger_binding_digest: digest.to_string(),
            native_record_digest: digest.to_string(),
            observer_endpoint_digest: UnixNativeTerminalObserverV1::new(config)
                .unwrap()
                .endpoint_digest()
                .to_string(),
            output,
        },
    }
}

fn request(payload: &NativeObserverPayloadV1) -> NativeCaptureRequestV1 {
    let body = serde_json::to_string(payload).unwrap();
    let digest = Digest32::of_bytes(body.as_bytes()).to_string();
    let id = payload
        .binding()
        .unwrap()
        .observation
        .operation_id
        .to_string();
    let tuple = serde_json::to_vec(&(
        &id,
        &payload.native_record_digest,
        &payload.ledger_binding_digest,
        &payload.observer_endpoint_digest,
        &payload.expected_predecessor,
        &digest,
        &body,
    ))
    .unwrap();
    NativeCaptureRequestV1 {
        attempt_id: Digest32::of_parts(&[b"hepta.native-capture.attempt.v1\0", &tuple]).to_string(),
        native_request_id: id,
        native_record_digest: payload.native_record_digest.clone(),
        ledger_binding_digest: payload.ledger_binding_digest.clone(),
        observer_endpoint_digest: payload.observer_endpoint_digest.clone(),
        expected_predecessor: payload.expected_predecessor.clone(),
        request_digest: digest,
        request_json: body,
    }
}

#[derive(Clone, Copy)]
enum Mode {
    SignedClaim,
    Unknown,
    Blocked,
}
struct Authority {
    calls: Arc<AtomicUsize>,
    mode: Mode,
}
impl NativeObservedOutcomeAuthorityV1 for Authority {
    async fn observe(
        &self,
        _: &NativeObserverRequestV1,
        payload: &NativeObserverPayloadV1,
        observed: &NativeObservedTurnV1,
    ) -> Result<SignedNativeTerminalOutcomeV1> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        assert_eq!(
            observed.output_payload(),
            serde_json::to_vec(&payload.output)?
        );
        if matches!(self.mode, Mode::Unknown) {
            return Err("fixture unknown authority completion".into());
        }
        if matches!(self.mode, Mode::Blocked) {
            std::future::pending::<()>().await;
        }
        // This deliberately untrusted wire fixture tests exact persistence, not
        // signatures or utility. Production Commit must reject its zero signature.
        let binding = payload.binding()?;
        let d = Digest32::of_bytes(b"fixture").to_string();
        let evidence = serde_json::json!({"evidence_id":"fixture-evidence","principal_id":"fixture-observer","role":"observer","trust_digest":d,"scope_digest":d,"objective_digest":d,"authority_epoch":1,"issued_at":1,"expires_at":10,"payload_digest":d,"signature":vec![0;64]});
        let wire: NativeTerminalSignedOutcomeWireV1 = serde_json::from_value(serde_json::json!({
            "outcome":{"record_id":"fixture-record","outcome_id":"fixture-outcome","episode_id":binding.observation.run_id.to_string(),
                "observer":{"principal_id":"fixture-observer","credential_chain_digest":d,"signing_key_digest":d,"scope_digest":d,"authority_epoch":1,"authenticated_at":1,"expires_at":10},
                "observed_at":2,"value_q32_raw":null,"unit_profile_digest":d,"support_digest":binding.outcome_support_digest()?.to_string(),
                "watermark":{"latest_observable_at":2,"expected_delay_profile_digest":d,"terminality":"censored","censoring_reason":"qualification-only","correction_predecessor":null,"finalized_at":null}},
            "outcome_evidence":evidence,"relation_evidence":evidence}))?;
        let mut signed = wire.into_signed()?;
        signed.relation_evidence.payload_digest = Digest32::of_bytes(
            &native_terminal_outcome_relation_payload_v1(&binding, &signed.outcome)?,
        );
        Ok(signed)
    }
}

fn server(
    f: &Fixture,
    calls: Arc<AtomicUsize>,
    mode: Mode,
) -> UnixNativeTerminalObserverServerV1<Authority> {
    let listener = UnixListener::bind(&f.config.socket).unwrap();
    std::fs::set_permissions(
        &f.config.socket,
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    )
    .unwrap();
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(f.config.socket.with_extension("attempts"))
        .unwrap();
    UnixNativeTerminalObserverServerV1::new(
        listener,
        f.config.clone(),
        f.config.uid,
        f.owner.clone(),
        Authority { calls, mode },
        NativeObserverAttemptStorageV1 {
            file,
            witness: witness(f),
            maximum_attempts: 4,
        },
    )
    .unwrap()
}

fn witness(f: &Fixture) -> Box<dyn AnchorWitnessStore + Send> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(f.config.socket.with_extension("witness"))
        .unwrap();
    Box::new(
        FileAnchorWitnessStore::open(
            file,
            JournalScope {
                scope_digest: UnixNativeTerminalObserverV1::new(f.config.clone())
                    .unwrap()
                    .endpoint_digest(),
                objective_digest: Digest32::of_bytes(b"fixture-objective"),
            },
            Generation::new(/*value*/ 1).unwrap(),
            /*max_records*/ 8,
        )
        .unwrap(),
    )
}

#[tokio::test]
async fn observer_serves_original_bytes_and_cold_query_never_invokes_authority() {
    let f = fixture();
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let endpoint = UnixNativeTerminalObserverV1::new(f.config.clone()).unwrap();
    let cancellation = CancellationToken::new();
    let task =
        tokio::spawn(server(&f, calls.clone(), Mode::SignedClaim).serve(cancellation.clone()));
    let original = request(&f.payload);
    let sent = endpoint
        .submit(
            &original,
            Instant::now() + Duration::from_secs(/*secs*/ 2),
            &CancellationToken::new(),
        )
        .await
        .unwrap();
    assert!(matches!(
        sent.decoded.result,
        NativeObserverResponseStateV1::Signed { .. }
    ));
    let bytes = std::fs::read(f.config.socket.with_extension("attempts")).unwrap();
    let repeated = endpoint
        .submit(
            &original,
            Instant::now() + Duration::from_secs(/*secs*/ 2),
            &CancellationToken::new(),
        )
        .await
        .unwrap();
    assert_eq!(sent.exact_json, repeated.exact_json);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        bytes,
        std::fs::read(f.config.socket.with_extension("attempts")).unwrap()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
    f.owner.take("request-a").unwrap();
    std::fs::remove_file(&f.config.socket).unwrap();
    let cold_calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let cancellation = CancellationToken::new();
    let task =
        tokio::spawn(server(&f, cold_calls.clone(), Mode::SignedClaim).serve(cancellation.clone()));
    let recovered = endpoint
        .query(
            &original,
            Instant::now() + Duration::from_secs(/*secs*/ 2),
            &CancellationToken::new(),
        )
        .await
        .unwrap();
    assert_eq!(sent.exact_json, recovered.exact_json);
    assert_eq!(cold_calls.load(Ordering::SeqCst), 0);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn observer_response_retains_peer_until_close_and_rejects_extra_bytes() {
    for send_extra_byte in [false, true] {
        let f = fixture();
        let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let mut running = server(&f, calls.clone(), Mode::SignedClaim);
        let mut client = UnixStream::connect(&f.config.socket).await.unwrap();
        let (peer, _) = running.listener.accept().await.unwrap();
        let original = request(&f.payload);
        let incoming = NativeObserverRequestV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            operation: NativeObserverOperationV1::Query,
            attempt_id: original.attempt_id,
            request_digest: original.request_digest,
            request_json: None,
        };
        let request_bytes = serde_json::to_vec(&incoming).unwrap();
        let mut exchange = std::pin::pin!(running.exchange(peer));
        let read_reply = async {
            client
                .write_all(&u32::try_from(request_bytes.len()).unwrap().to_be_bytes())
                .await
                .unwrap();
            client.write_all(&request_bytes).await.unwrap();
            let mut prefix = [0_u8; 4];
            client.read_exact(&mut prefix).await.unwrap();
            let mut bytes = vec![0; usize::try_from(u32::from_be_bytes(prefix)).unwrap()];
            client.read_exact(&mut bytes).await.unwrap();
            assert_eq!(client.peer_cred().unwrap().uid(), f.config.uid);
            bytes
        };
        let response = tokio::time::timeout(f.config.timeout, async {
            tokio::select! {
                biased;
                result = &mut exchange => {
                    panic!("Observer closed before the caller checked its peer: {result:?}");
                }
                response = read_reply => response,
            }
        })
        .await
        .unwrap();
        let response: NativeObserverResponseV1 = serde_json::from_slice(&response).unwrap();
        assert!(matches!(
            response.result,
            NativeObserverResponseStateV1::Pending
        ));
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        if send_extra_byte {
            client.write_all(b"x").await.unwrap();
            assert!(
                tokio::time::timeout(f.config.timeout, exchange)
                    .await
                    .unwrap()
                    .is_err()
            );
        } else {
            drop(client);
            tokio::time::timeout(f.config.timeout, exchange)
                .await
                .unwrap()
                .unwrap();
        }
    }
}

#[tokio::test]
async fn observer_pending_is_retained_after_unknown_owner_and_reopen() {
    for mode in [Mode::Unknown, Mode::Blocked] {
        let f = fixture();
        let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let original = request(&f.payload);
        let incoming = NativeObserverRequestV1 {
            schema_version: 1,
            operation: NativeObserverOperationV1::Submit,
            attempt_id: original.attempt_id.clone(),
            request_digest: original.request_digest.clone(),
            request_json: Some(original.request_json.clone()),
        };
        let mut running = server(&f, calls.clone(), mode);
        let first = tokio::time::timeout(
            Duration::from_millis(/*millis*/ 20),
            running.process(incoming.clone()),
        )
        .await;
        assert_eq!(first.is_err(), matches!(mode, Mode::Blocked));
        let mut query = incoming.clone();
        query.operation = NativeObserverOperationV1::Query;
        query.request_json = None;
        let pending = running.process(query.clone()).await.unwrap();
        assert!(matches!(
            serde_json::from_str::<NativeObserverResponseV1>(&pending)
                .unwrap()
                .result,
            NativeObserverResponseStateV1::Pending
        ));
        assert_eq!(running.process(incoming.clone()).await.unwrap(), pending);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        drop(running);
        std::fs::remove_file(&f.config.socket).unwrap();
        let mut running = server(&f, calls.clone(), Mode::SignedClaim);
        assert_eq!(running.process(query).await.unwrap(), pending);
        assert_eq!(running.process(incoming).await.unwrap(), pending);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}

#[tokio::test]
async fn observer_rejects_self_consistent_relabelled_capture_before_owner() {
    for mutation in 0..3 {
        let mut f = fixture();
        if mutation == 0 {
            f.owner.take("request-a").unwrap();
        } else {
            let mut binding = f.payload.binding().unwrap();
            if mutation == 1 {
                binding.observation.spawn_generation = 2;
            } else {
                f.payload.output.output = "changed claim".into();
                binding.observation.output_digest =
                    Digest32::of_bytes(f.payload.output.output.as_bytes());
            }
            f.payload.binding_bytes = native_terminal_capture_payload_v1(&binding).unwrap();
        }
        let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let mut running = server(&f, calls.clone(), Mode::SignedClaim);
        let r = request(&f.payload);
        let incoming = NativeObserverRequestV1 {
            schema_version: 1,
            operation: NativeObserverOperationV1::Submit,
            attempt_id: r.attempt_id,
            request_digest: r.request_digest,
            request_json: Some(r.request_json),
        };
        let result = running.process(incoming.clone()).await.unwrap();
        assert!(matches!(
            serde_json::from_str::<NativeObserverResponseV1>(&result)
                .unwrap()
                .result,
            NativeObserverResponseStateV1::Refused { .. }
        ));
        assert_eq!(running.process(incoming).await.unwrap(), result);
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

#[tokio::test]
async fn observer_file_lock_identity_and_partial_write_are_fail_closed() {
    use std::io::Write;
    let f = fixture();
    let running = server(&f, Arc::new(AtomicUsize::new(/*v*/ 0)), Mode::SignedClaim);
    let path = f.config.socket.with_extension("attempts");
    let open = || {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(&path)
            .unwrap()
    };
    assert!(open().try_lock().is_err());
    let endpoint = running.endpoint;
    drop(running);
    assert!(
        AttemptStore::open(
            open(),
            witness(&f),
            Digest32::of_bytes(b"wrong endpoint"),
            /*maximum_attempts*/ 4
        )
        .is_err()
    );
    assert!(AttemptStore::open(open(), witness(&f), endpoint, /*maximum_attempts*/ 5).is_err());
    let original = std::fs::read(&path).unwrap();
    OpenOptions::new()
        .append(true)
        .open(&path)
        .unwrap()
        .write_all(b"{partial")
        .unwrap();
    assert!(AttemptStore::open(open(), witness(&f), endpoint, /*maximum_attempts*/ 4).is_err());
    assert!(std::fs::read(&path).unwrap().starts_with(&original));
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o644)).unwrap();
    assert!(AttemptStore::open(open(), witness(&f), endpoint, /*maximum_attempts*/ 4).is_err());
}

#[tokio::test]
async fn observer_valid_boundary_rollback_and_added_hardlink_are_fenced() {
    let f = fixture();
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut running = server(&f, calls.clone(), Mode::Unknown);
    let path = f.config.socket.with_extension("attempts");
    let header = std::fs::read(&path).unwrap();
    let r = request(&f.payload);
    let incoming = NativeObserverRequestV1 {
        schema_version: 1,
        operation: NativeObserverOperationV1::Submit,
        attempt_id: r.attempt_id,
        request_digest: r.request_digest,
        request_json: Some(r.request_json),
    };
    running.process(incoming.clone()).await.unwrap();
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let alias = path.with_extension("alias");
    std::fs::hard_link(&path, &alias).unwrap();
    assert!(running.process(incoming).await.is_err());
    assert!(running.store.poisoned);
    let endpoint = running.endpoint;
    drop(running);
    std::fs::remove_file(alias).unwrap();
    std::fs::write(&path, &header).unwrap();
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .unwrap();
    assert!(AttemptStore::open(file, witness(&f), endpoint, /*maximum_attempts*/ 4).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), header);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}
