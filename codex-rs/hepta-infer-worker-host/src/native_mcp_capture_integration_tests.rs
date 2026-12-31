use super::*;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Stdio;

use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use core_test_support::responses;
use serde_json::json;

const MODEL: &str = "mock-model";
const CALL_ID: &str = "native-visible-mcp-call";
const MESSAGE: &str = "native visible MCP transport marker";

fn fixture_binary(name: &str, package: &str) -> Result<PathBuf> {
    if codex_utils_cargo_bin::runfiles_available() {
        let name = format!("{name}{}", std::env::consts::EXE_SUFFIX);
        Ok(codex_utils_cargo_bin::resolve_bazel_runfile(
            Some(package),
            Path::new(&name),
        )?)
    } else {
        Ok(codex_utils_cargo_bin::cargo_bin(name)?)
    }
}

fn codex_fixture_binary() -> Result<PathBuf> {
    match std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        Some(path) => Ok(PathBuf::from(path)),
        None => fixture_binary("codex", "codex-rs/cli"),
    }
}

async fn start_http_fixture(directory: &Path) -> Result<(tokio::process::Child, String)> {
    let address_file = directory.join("mcp-address");
    let mut child = tokio::process::Command::new(fixture_binary(
        "test_streamable_http_server",
        "codex-rs/rmcp-client",
    )?)
    .env_clear()
    .env("MCP_STREAMABLE_HTTP_BIND_ADDR", "127.0.0.1:0")
    .env("MCP_STREAMABLE_HTTP_BOUND_ADDR_FILE", &address_file)
    .stdin(Stdio::null())
    .stdout(Stdio::null())
    .stderr(Stdio::inherit())
    .kill_on_drop(true)
    .spawn()?;
    let deadline = Instant::now() + Duration::from_secs(10);
    while !address_file.exists() {
        if let Some(status) = child.try_wait()? {
            return Err(format!("MCP fixture exited before readiness: {status}").into());
        }
        if Instant::now() >= deadline {
            return Err("MCP fixture readiness timeout".into());
        }
        tokio::time::sleep(Duration::from_millis(20)).await;
    }
    Ok((child, std::fs::read_to_string(address_file)?))
}

async fn configure_http_fixture(host: &CognitiveTestHost, address: &str) -> Result<()> {
    let health = AgentdClient::new(
        host.control_socket().to_path_buf(),
        host.agent_id().clone(),
        1,
    )?
    .health()
    .await?;
    let mut config = std::fs::OpenOptions::new()
        .append(true)
        .open(health.home_root.join("config.toml"))?;
    // Required startup makes fixture availability a checked precondition. It
    // does not alter approval policy, environment selection, or client identity.
    writeln!(
        config,
        "\n[mcp_servers.observed_fixture]\nurl = \"http://{}/mcp\"\nrequired = true\nstartup_timeout_sec = 5",
        address.trim()
    )?;
    config.flush()?;
    Ok(())
}

fn model_replies() -> Vec<String> {
    vec![
        responses::sse(vec![
            responses::ev_response_created("response-visible-mcp-call"),
            responses::ev_function_call_with_namespace(
                CALL_ID,
                "mcp__observed_fixture",
                "echo",
                &json!({"message": MESSAGE}).to_string(),
            ),
            responses::ev_completed("response-visible-mcp-call"),
        ]),
        responses::sse(vec![
            responses::ev_response_created("response-visible-mcp-done"),
            responses::ev_assistant_message("message-visible-mcp-done", "fixture turn completed"),
            responses::ev_completed("response-visible-mcp-done"),
        ]),
    ]
}

fn scoped_owner(host: &CognitiveTestHost) -> Result<Arc<NativeTurnObservationOwnerV1>> {
    Ok(Arc::new(
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            1,
            MODEL.to_string(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: 1024 * 1024,
            },
        )?
        .with_mcp_scope(NativeMcpCaptureScopeV1 {
            maximum_calls_per_turn: 4,
            maximum_pending_payload_bytes: 64 * 1024,
        })?,
    ))
}

/// The real worker is intentionally model-only. Recording scope must not give
/// that identity tools or change its original settlement/publication contract.
#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_model_only_worker_rejects_mcp_and_preserves_empty_settled_capture() -> Result<()> {
    const REQUEST_ID: &str = "native-model-only-mcp-rejection";
    let temporary = tempfile::tempdir()?;
    let (mut mcp_server, address) = start_http_fixture(temporary.path()).await?;
    let server = responses::start_mock_server().await;
    let model_requests = responses::mount_sse_sequence(&server, model_replies()).await;
    let host = CognitiveTestHost::start(
        temporary.path().join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_fixture_binary()?,
    )
    .await?;
    configure_http_fixture(&host, &address).await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, _issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        authority_directory.path(),
        4,
    )
    .await?;
    let capture = scoped_owner(&host)?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.into(),
        timeout: Duration::from_secs(30),
    })?
    .with_turn_start_authorizer(Arc::new(authorizer))
    .with_observation_owner(Arc::clone(&capture))?;
    let mut durable = DurableInferenceControl::open(temporary.path().join("journal"), 8)?;
    assert!(capture.get(REQUEST_ID)?.is_none());
    let output = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: REQUEST_ID.into(),
                maximum_in_flight: 1,
            },
            "Call the configured read-only echo tool once.".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(output.succeeded(), "{output:?}");
    let requests = model_requests.requests();
    assert_eq!(requests.len(), 2);
    let first_body = requests[0].body_json();
    assert!(
        first_body
            .get("tools")
            .is_none_or(|tools| { tools.as_array().is_some_and(Vec::is_empty) })
    );
    let rejected = requests[1].function_call_output(CALL_ID).to_string();
    assert!(rejected.contains("unsupported call"), "{rejected}");
    assert!(!rejected.contains("ECHOING:"));
    let record = durable
        .native_record(REQUEST_ID)
        .ok_or("missing native settlement")?;
    assert_eq!(record.state, NativeReservationState::Released);
    assert_eq!(record.observation.as_ref(), Some(&output));
    let captured = capture
        .get(REQUEST_ID)?
        .ok_or("missing settled observation")?;
    let mcp = captured.mcp_observation().ok_or("missing empty sidecar")?;
    assert_eq!(mcp.call_count(), 0);
    assert_eq!(mcp.parent_turn_digest(), captured.digest());
    assert_eq!(
        mcp.request_context_digest(),
        Digest32::of_bytes(captured.request_payload())
    );
    assert_eq!(
        mcp.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(capture.mcp_capture_refusals()?, 0);
    host.shutdown().await;
    mcp_server.kill().await?;
    mcp_server.wait().await?;
    Ok(())
}

/// This is the existing ordinary App Server client API, with the existing
/// client-test identity (app-server-client/src/lib.rs). It does not invoke or
/// rename AppServerModelDriver. Only its real transport events are exercised
/// against the same owner's private collector; no native row is published.
#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn ordinary_app_server_events_reach_public_trace_and_private_collector_without_native_publication()
-> Result<()> {
    const REQUEST_ID: &str = "ordinary-client-visible-mcp";
    let temporary = tempfile::tempdir()?;
    let (mut mcp_server, address) = start_http_fixture(temporary.path()).await?;
    let server = responses::start_mock_server().await;
    let model_requests = responses::mount_sse_sequence(&server, model_replies()).await;
    let host = CognitiveTestHost::start(
        temporary.path().join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_fixture_binary()?,
    )
    .await?;
    configure_http_fixture(&host, &address).await?;
    let agent = AgentdClient::new(
        host.control_socket().to_path_buf(),
        host.agent_id().clone(),
        1,
    )?;
    let health = agent.health().await?;
    let ingress = agent.session_ingress().await?;
    let mut client = RemoteAppServerClient::connect_with_bounded_events(
        RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::UnixSocket {
                socket_path: AbsolutePathBuf::from_absolute_path(ingress.socket_path)?,
            },
            client_name: "codex-app-server-client-test".into(),
            client_version: "0.0.0-test".into(),
            experimental_api: true,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 32,
        },
        256,
    )
    .await?;
    let home = client
        .codex_home()
        .ok_or("missing observed home")?
        .to_string();
    assert_eq!(Some(home.as_str()), health.home_root.to_str());
    let version = client
        .server_version()
        .ok_or("missing observed version")?
        .to_string();
    let started = client
        .request_typed_observed_response::<ThreadStartResponse>(ClientRequest::ThreadStart {
            request_id: RequestId::Integer(1),
            params: ThreadStartParams {
                model: Some(MODEL.into()),
                cwd: health.workspace.to_str().map(str::to_string),
                approval_policy: Some(AskForApproval::Never),
                sandbox: Some(SandboxMode::ReadOnly),
                ephemeral: Some(true),
                environments: Some(Vec::new()),
                ..Default::default()
            },
        })
        .await?;
    let params = TurnStartParams {
        thread_id: started.response().thread.id.clone(),
        client_user_message_id: Some(REQUEST_ID.into()),
        input: vec![UserInput::Text {
            text: "Call the configured read-only echo tool once.".into(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        ..Default::default()
    };
    let payload = serde_json::to_vec(&params)?;
    let payload_digest = Digest32::of_bytes(&payload);
    let intent = CodexOperationIntent {
        operation_id: StableId::new(REQUEST_ID)?,
        thread_id: StableId::new(started.response().thread.id.clone())?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest,
        lease_payload_digest: payload_digest,
        deadline_ms: unix_time_ms()?
            .checked_add(30_000)
            .ok_or("deadline overflow")?,
        app_server_binding: Some(AppServerRequestBinding {
            // A test caller declaration, not a native admission or authority grant.
            source_admission_digest: Digest32::of_bytes(b"ordinary-client-transport-fixture.v1"),
            agent_generation: Generation::new(1)?,
            session_id: StableId::new(started.response().thread.session_id.clone())?,
            client_user_message_id: StableId::new(REQUEST_ID)?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&params.input)?),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
            app_server_version: version,
            codex_home_digest: Digest32::of_bytes(home.as_bytes()),
            connection_id: client.connection_id(),
        }),
    };
    let owner = scoped_owner(&host)?;
    let mut pending = owner
        .begin_mcp_capture(&intent, &payload)
        .ok_or("missing scoped collector")?;
    assert!(owner.get(REQUEST_ID)?.is_none());
    let mut trace = codex_hepta_codex_adapter::OrdinaryMcpTraceCaptureV1::freeze(
        codex_hepta_codex_adapter::OrdinaryMcpTraceScopeV1 {
            maximum_request_bytes: 64 * 1024,
            maximum_calls: 4,
            maximum_capture_bytes: 64 * 1024,
            maximum_duration: Duration::from_secs(30),
        },
        intent.clone(),
        &started,
        params,
        RequestId::Integer(2),
        codex_hepta_codex_adapter::OrdinaryMcpTraceRevocationV1::default(),
    )?;
    let response = trace.dispatch(&client).await?;
    assert_eq!(response.connection_id(), client.connection_id());
    let binding = CodexTurnBinding {
        intent,
        turn_id: StableId::new(response.response().turn.id.clone())?,
    };
    let deadline = Instant::now() + Duration::from_secs(30);
    let mut starts = 0;
    let mut completions = 0;
    let terminal = loop {
        let event = tokio::time::timeout_at(deadline, client.next_observed_event())
            .await?
            .ok_or("ordinary client stream ended")?;
        pending.observe(&binding, &event);
        trace.observe(&event)?;
        match event.event() {
            AppServerEvent::ServerNotification(notification) => match notification.as_ref() {
                ServerNotification::ItemStarted(item)
                    if item.thread_id == binding.intent.thread_id.as_str()
                        && item.turn_id == binding.turn_id.as_str()
                        && matches!(&item.item, ThreadItem::McpToolCall { id, .. } if id == CALL_ID) =>
                {
                    starts += 1;
                }
                ServerNotification::ItemCompleted(item)
                    if item.thread_id == binding.intent.thread_id.as_str()
                        && item.turn_id == binding.turn_id.as_str()
                        && matches!(&item.item, ThreadItem::McpToolCall { id, .. } if id == CALL_ID) =>
                {
                    completions += 1;
                }
                ServerNotification::TurnCompleted(completed)
                    if completed.thread_id == binding.intent.thread_id.as_str()
                        && completed.turn.id == binding.turn_id.as_str() =>
                {
                    assert_eq!(completed.turn.status, TurnStatus::Completed);
                    break event;
                }
                _ => {}
            },
            AppServerEvent::ServerRequest(_) => {
                return Err(
                    "unexpected server request; no approval is granted by this test".into(),
                );
            }
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Err("ordinary client event stream lost".into());
            }
        }
    };
    assert_eq!((starts, completions), (1, 1));
    let terminal_receipt = adapt_observed_event(&binding.intent, &binding.turn_id, &terminal)?
        .ok_or("missing exact transport terminal")?;
    assert_eq!(terminal_receipt.status, AdapterStatus::Succeeded);
    // This qualified inspection digest is not a NativeObservedTurnV1 digest.
    // No NativeRunOutput, durable settlement, or native owner row is fabricated.
    let inspection_parent = Digest32::of_parts(&[
        b"qualification.ordinary-mcp-collector.v1",
        terminal_receipt.request_digest.as_array(),
        payload_digest.as_array(),
    ]);
    let selected = pending.finish(inspection_parent, 64 * 1024)?;
    assert!(owner.get(REQUEST_ID)?.is_none());
    assert_eq!(selected.call_count(), 1);
    assert_eq!(selected.request_context_digest(), payload_digest);
    assert_eq!(
        selected.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let selected_payload: serde_json::Value = serde_json::from_slice(selected.payload())?;
    let ordinary_artifact = trace.finish()?;
    assert_eq!(ordinary_artifact.call_count(), 1);
    assert_eq!(
        ordinary_artifact.source_terminal(),
        codex_hepta_codex_adapter::TerminalOutcome::Completed
    );
    assert_eq!(
        ordinary_artifact.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert!(owner.get(REQUEST_ID)?.is_none());
    let ordinary_payload: serde_json::Value = serde_json::from_slice(ordinary_artifact.payload())?;
    assert_eq!(ordinary_payload["observedMcp"], selected_payload);
    assert_eq!(
        ordinary_payload["contextDigest"],
        payload_digest.to_string()
    );
    assert_eq!(ordinary_payload["turnId"], binding.turn_id.as_str());
    let call = &selected_payload["calls"][0];
    assert_eq!(
        call["preAction"]["threadId"],
        binding.intent.thread_id.as_str()
    );
    assert_eq!(call["preAction"]["turnId"], binding.turn_id.as_str());
    assert_eq!(call["preAction"]["callId"], CALL_ID);
    assert_eq!(
        call["action"],
        json!({"server": "observed_fixture", "tool": "echo", "argumentsJson": json!({"message": MESSAGE}).to_string()})
    );
    assert_eq!(call["outcome"]["status"], "completed");
    assert_eq!(call["outcome"]["resultFieldsOmitted"], true);
    let requests = model_requests.requests();
    assert_eq!(requests.len(), 2);
    assert!(
        responses::namespace_child_tool(&requests[0].body_json(), "mcp__observed_fixture", "echo")
            .is_some()
    );
    assert!(
        requests[1]
            .function_call_output(CALL_ID)
            .to_string()
            .contains(&format!("ECHOING: {MESSAGE}"))
    );
    client.shutdown().await?;
    host.shutdown().await;
    mcp_server.kill().await?;
    mcp_server.wait().await?;
    Ok(())
}
