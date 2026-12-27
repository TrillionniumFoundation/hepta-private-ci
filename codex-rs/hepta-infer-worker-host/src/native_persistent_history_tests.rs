use super::*;
use codex_app_server_client::RemoteAppServerObservedResponse;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;
use std::path::Path;

type ReadOutcome = std::result::Result<
    RemoteAppServerObservedResponse<ThreadReadResponse>,
    RemoteObservedTypedRequestError,
>;

/// A separate real read for fixture diagnostics, never a substitute for the
/// production reconciler's evidence. Transport/decode failures stay failures.
pub(super) async fn observe_thread_read(
    driver: &AppServerModelDriver,
    actual: &NativeRunRecord,
    label: &str,
) -> Result<ReadOutcome> {
    let config = &driver.config;
    let dispatch = actual.dispatch.as_ref().ok_or("missing actual dispatch")?;
    let owner = AgentdClient::new(
        config.agentd_socket.clone(),
        config.agent_id.clone(),
        config.generation,
    )?;
    let health = owner.health().await?;
    assert!(
        health.ready && !health.fenced,
        "{label}: owner must be ready"
    );
    let ingress = owner.session_ingress().await?;
    let client = timeout(
        RPC_TIMEOUT,
        RemoteAppServerClient::connect_with_bounded_events(
            RemoteAppServerConnectArgs {
                endpoint: RemoteAppServerEndpoint::UnixSocket {
                    socket_path: AbsolutePathBuf::from_absolute_path(ingress.socket_path)?,
                },
                client_name: "hepta-history-fixture-observer".into(),
                client_version: env!("CARGO_PKG_VERSION").into(),
                experimental_api: true,
                mcp_server_openai_form_elicitation: false,
                opt_out_notification_methods: Vec::new(),
                channel_capacity: 32,
            },
            /*event_channel_capacity*/ 64,
        ),
    )
    .await??;
    assert_eq!(
        client.server_version(),
        dispatch.app_server_version.as_deref()
    );
    let home = client.codex_home().ok_or("missing observed Codex home")?;
    assert_eq!(Some(home), health.home_root.to_str());
    assert_eq!(
        Some(Digest32::of_bytes(home.as_bytes()).to_string()),
        dispatch.codex_home_digest,
    );
    let read = timeout(
        RPC_TIMEOUT,
        client.request_typed_observed_response::<ThreadReadResponse>(ClientRequest::ThreadRead {
            request_id: RequestId::Integer(30),
            params: ThreadReadParams {
                thread_id: dispatch.thread_id.clone(),
                include_turns: true,
            },
        }),
    )
    .await?;
    let details = match &read {
        Ok(value) => serde_json::to_string(value.response())?,
        Err(error) => error.to_string(),
    };
    eprintln!(
        "fixture thread/read {label}: bytes={} sha256={} value={}",
        details.len(),
        Digest32::of_bytes(details.as_bytes()),
        truncate_utf8(&details, 16 * 1024),
    );
    // Emit the real read outcome before attempting cleanup.
    timeout(RPC_TIMEOUT, client.shutdown()).await??;
    Ok(read)
}

pub(super) async fn exercise_ephemeral_unavailable(
    host: &mut codex_hepta_agentd::test_support::CognitiveTestHost,
    driver: &AppServerModelDriver,
    actual: &NativeRunRecord,
    directory: &Path,
) -> Result<()> {
    assert!(!driver.persistent_thread_history);
    let read = observe_thread_read(driver, actual, "ephemeral-unavailable").await?;
    let Err(RemoteObservedTypedRequestError::Server { observed }) = read else {
        return Err("ephemeral history must have an actual server refusal".into());
    };
    assert_eq!(observed.method(), "thread/read");
    assert_eq!(observed.error().code, -32600);
    assert_eq!(
        observed.error().message,
        "ephemeral threads do not support includeTurns",
        "the default thread must reach the actual includeTurns policy refusal",
    );
    // The same live session still permits the modern readLive recovery.
    // This read grants no fresh dispatch or capture and does not touch a journal.
    let live = driver
        .reconcile_existing(actual, "answer from the verified memory")
        .await?
        .ok_or("the original live session lost its terminal observations")?;
    live.codex_terminal_correlation_digest
        .as_ref()
        .ok_or("live reconciliation omitted exact terminal correlation")?
        .parse::<Digest32>()?;
    let mut expected_live = actual.observation.clone().ok_or("missing real output")?;
    expected_live.codex_terminal_correlation_digest =
        live.codex_terminal_correlation_digest.clone();
    assert_eq!(live, expected_live);

    // The ordinary thread/read refusal above is preserved in its original
    // loaded-session domain. Only after the real complete server shutdown may
    // this fixture test unavailable ephemeral history across a cold restart.
    host.restart_app_server().await?;
    let mut previous = actual.observation.clone().ok_or("missing real output")?;
    assert_eq!(previous.observed_output_tokens, Some(7));
    previous.status = NativeRunStatus::Indeterminate;
    previous.boundary_status = NativeBoundaryStatus::Indeterminate;
    previous.terminal_observed = false;
    previous.codex_terminal_correlation_digest = None;
    previous.output.clear();
    let path = directory.join("ephemeral-recovery.journal");
    let record = reconciliation_physical_tests::seed_history(
        &path,
        actual,
        actual.turn_id.as_deref(),
        Some(previous.clone()),
        /*cancel*/ false,
    )?;
    let before = std::fs::read(&path)?;
    let config = &driver.config;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    let recovery = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: config.agentd_socket.clone(),
        agent_id: config.agent_id.clone(),
        generation: config.generation,
        model: config.model.clone(),
        timeout: config.timeout,
    })?
    .with_observation_owner(Arc::clone(&capture))?;
    let mut journal = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    let recovered = recovery
        .run(
            &mut journal,
            NativeAdmission {
                request_id: actual.request.request_id.clone(),
                maximum_in_flight: 1,
            },
            "answer from the verified memory".into(),
            Some("lemon".into()),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(recovered, previous);
    assert!(!recovered.terminal_observed && !recovered.succeeded());
    assert!(recovered.codex_terminal_correlation_digest.is_none());
    assert_eq!(
        journal.native_record(&actual.request.request_id),
        Some(&record)
    );
    assert_eq!(record.state, NativeReservationState::Indeterminate);
    assert_eq!(std::fs::read(&path)?, before);
    let mut probe = actual.request.clone();
    probe.request_id = "ephemeral-must-retain-slot".into();
    assert_eq!(
        journal.reserve_native(probe, /*maximum_in_flight*/ 1),
        Err(ControlError::CapacityExceeded)
    );
    assert!(capture.get(&actual.request.request_id)?.is_none());
    assert_eq!(capture.capacity_refusals()?, 0);
    drop(journal);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    assert_eq!(
        reopened.native_record(&actual.request.request_id),
        Some(&record)
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn persistent_history_reconciles_real_authorized_turn_without_redrive() -> Result<()> {
    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use core_test_support::responses;
    use std::os::unix::fs::PermissionsExt;

    const REQUEST: &str = "persistent-history-physical-turn";
    const MODEL: &str = "mock-model";
    let server = responses::start_mock_server().await;
    let mut usage = responses::ev_completed("resp-persistent-history");
    usage["response"]["usage"]["output_tokens"] = 7.into();
    usage["response"]["usage"]["total_tokens"] = 7.into();
    let response = responses::sse(vec![
        responses::ev_response_created("resp-persistent-history"),
        responses::ev_message_item_added("msg-persistent-history", ""),
        responses::ev_output_text_delta("fresh context accepted"),
        responses::ev_assistant_message("msg-persistent-history", "fresh context accepted"),
        usage,
    ]);
    let response_mock = responses::mount_sse_once(&server, response).await;
    // Keep the canonical Agentd socket below Darwin's sockaddr_un pathname limit.
    let temporary = tempfile::Builder::new()
        .prefix("hw")
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir_in("/tmp")?;
    let executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            Path::new(&format!("codex{}", std::env::consts::EXE_SUFFIX)),
        )?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let mut host = CognitiveTestHost::start(
        temporary.path().join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        MODEL,
        &format!("{}/v1", server.uri()),
        &executable,
    )
    .await?;
    host.seed_verified_memory(
        "persistent-history-fixture",
        "verified lemon history fixture",
    )
    .await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        authority_directory.path(),
        /*expected_claims*/ 1,
    )
    .await?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.into(),
        timeout: Duration::from_secs(20),
    })?
    .with_persistent_thread_history()
    .with_turn_start_authorizer(Arc::new(authorizer));
    assert!(
        driver.observation_owner.is_none(),
        "history opt-in grants no capture"
    );
    let mut journal = DurableInferenceControl::open(
        temporary.path().join("actual.journal"),
        /*capacity*/ 8,
    )?;
    let accepted = driver
        .run(
            &mut journal,
            NativeAdmission {
                request_id: REQUEST.into(),
                maximum_in_flight: 1,
            },
            "answer from the verified memory".into(),
            Some("lemon".into()),
            &CancellationToken::new(),
        )
        .await?;
    assert!(accepted.succeeded(), "actual persistent turn: {accepted:?}");
    assert_eq!(accepted.observed_output_tokens, Some(7));
    let actual = journal
        .native_record(REQUEST)
        .cloned()
        .ok_or("missing actual persisted turn")?;
    assert_eq!(actual.state, NativeReservationState::Released);
    drop(journal);
    let read = observe_thread_read(&driver, &actual, "persistent-before-matrix").await??;
    assert!(!read.response().thread.ephemeral);
    let turn = read
        .response()
        .thread
        .turns
        .iter()
        .find(|turn| turn.id == accepted.turn_id)
        .ok_or("missing actual stored turn")?;
    assert_eq!(turn.status, TurnStatus::Completed);
    assert!(turn.items.iter().any(|item| matches!(
        item, ThreadItem::UserMessage { client_id: Some(id), content, .. }
            if id == REQUEST && content == &vec![UserInput::Text {
                text: "answer from the verified memory".into(), text_elements: Vec::new(),
            }]
    )));
    // Keep the original warm read above, then exercise every original recovery
    // case against a genuinely new App Server over the same persistent home.
    host.restart_app_server().await?;
    reconciliation_physical_tests::exercise_reconciliation(&driver, &actual, temporary.path())
        .await?;
    assert_eq!(
        response_mock.requests().len(),
        1,
        "recovery cannot issue another model request"
    );
    let requests = server.received_requests().await.unwrap_or_default();
    assert_eq!(
        requests
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        1
    );
    issuer.await??;
    host.shutdown().await;
    Ok(())
}
