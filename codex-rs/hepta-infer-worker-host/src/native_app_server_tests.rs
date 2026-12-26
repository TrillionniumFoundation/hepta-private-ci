use super::*;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_protocol::AgentMessageDeltaNotification;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStartedNotification;

fn binding() -> CodexTurnBinding {
    let payload_digest = Digest32::of_bytes(b"test-turn-payload");
    CodexTurnBinding {
        intent: CodexOperationIntent {
            operation_id: StableId::new("operation:test").unwrap(),
            thread_id: StableId::new("thread-a").unwrap(),
            method_id: StableId::new("turn.start").unwrap(),
            payload_digest,
            lease_payload_digest: payload_digest,
            deadline_ms: 10_000,
            app_server_binding: Some(AppServerRequestBinding {
                source_admission_digest: Digest32::of_bytes(b"test-durable-admission"),
                agent_generation: Generation::new(/*value*/ 1).unwrap(),
                session_id: StableId::new("session-a").unwrap(),
                client_user_message_id: StableId::new("message-a").unwrap(),
                user_input_digest: Digest32::of_bytes(b"test-user-input"),
                protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID).unwrap(),
                app_server_version: "test-app-server".to_string(),
                codex_home_digest: Digest32::of_bytes(b"/home/agent"),
                connection_id: 7,
            }),
        },
        turn_id: StableId::new("turn-a").unwrap(),
    }
}

fn observed(notification: ServerNotification) -> RemoteAppServerObservedEvent {
    RemoteAppServerObservedEvent::from_test_event(
        AppServerEvent::ServerNotification(Box::new(notification)),
        /*connection_id*/ 7,
        Some("test-app-server".to_string()),
        Some("/home/agent".to_string()),
    )
}

fn observe_for_test(
    output: &mut NativeRunOutput,
    agent_output: &mut AgentOutput,
    notification: ServerNotification,
) -> std::result::Result<bool, String> {
    let binding = binding();
    observe_event(output, agent_output, &observed(notification), &binding)
}

pub(super) fn output() -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "thread-a".to_string(),
        turn_id: "turn-a".to_string(),
        model: "provider-model".to_string(),
        model_provider: "provider".to_string(),
        status: NativeRunStatus::Indeterminate,
        boundary_status: NativeBoundaryStatus::Indeterminate,
        output: String::new(),
        observed_output_tokens: None,
        terminal_observed: false,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::Unverified,
        codex_terminal_correlation_digest: None,
    }
}

#[test]
fn native_turn_budget_cannot_be_extended_by_wall_clock_rollback() {
    let signed_deadline_ms = 10_000;
    assert_eq!(
        remaining_budget(
            /*wall_now_ms*/ 7_500,
            signed_deadline_ms,
            Duration::from_secs(1)
        ),
        Duration::from_secs(1)
    );
    assert_eq!(
        remaining_budget(
            /*wall_now_ms*/ 7_500,
            signed_deadline_ms,
            Duration::ZERO
        ),
        Duration::ZERO
    );
    assert_eq!(
        remaining_budget(
            /*wall_now_ms*/ 9_750,
            signed_deadline_ms,
            Duration::from_secs(1)
        ),
        Duration::from_millis(250)
    );
    assert_eq!(
        remaining_budget(
            /*wall_now_ms*/ 10_001,
            signed_deadline_ms,
            Duration::from_secs(1)
        ),
        Duration::ZERO
    );
}

#[test]
fn appended_reconciliation_reason_stays_within_durable_utf8_byte_limit() {
    let note = format!("grace observed: {}", "界".repeat(1024));
    let reason = append_stop_reason(
        Some(format!("provider interruption: {}", "界".repeat(1024))),
        note.clone(),
    );

    assert!(reason.len() <= MAX_STOP_REASON_BYTES);
    assert!(reason.is_char_boundary(reason.len()));
    assert!(reason.ends_with(truncate_utf8(&note, MAX_STOP_REASON_BYTES - 2)));
}

fn terminal(thread: &str, turn: &str, status: TurnStatus) -> ServerNotification {
    ServerNotification::TurnCompleted(TurnCompletedNotification {
        thread_id: thread.to_string(),
        turn: Turn {
            id: turn.to_string(),
            items: Vec::new(),
            items_view: TurnItemsView::Full,
            status,
            error: None,
            started_at: None,
            completed_at: None,
            duration_ms: None,
        },
    })
}

#[test]
fn lost_turn_start_ack_reconciles_only_the_exact_in_progress_thread() {
    let started = |thread: &str, turn: &str, status: TurnStatus| {
        ServerNotification::TurnStarted(TurnStartedNotification {
            thread_id: thread.to_string(),
            turn: Turn {
                id: turn.to_string(),
                items: Vec::new(),
                items_view: TurnItemsView::NotLoaded,
                status,
                error: None,
                started_at: None,
                completed_at: None,
                duration_ms: None,
            },
        })
    };

    assert_eq!(
        exact_reconciled_turn(
            "thread-a",
            &observed(started("thread-b", "turn-a", TurnStatus::InProgress)),
        )
        .unwrap(),
        None
    );
    let recovered = exact_reconciled_turn(
        "thread-a",
        &observed(started(
            "thread-a",
            "turn-recovered",
            TurnStatus::InProgress,
        )),
    )
    .unwrap()
    .expect("exact turn/started must reconcile");
    assert_eq!(recovered.id, "turn-recovered");

    assert!(
        exact_reconciled_turn(
            "thread-a",
            &observed(started("thread-a", "turn-a", TurnStatus::Completed)),
        )
        .is_err()
    );
}

#[test]
fn only_the_bound_turn_can_complete_the_native_request() {
    let mut output = output();
    let mut output_agent_output = AgentOutput::default();
    assert!(
        !observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-b", "turn-a", TurnStatus::Completed)
        )
        .unwrap()
    );
    assert!(
        !observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-a", "turn-b", TurnStatus::Completed)
        )
        .unwrap()
    );
    assert_eq!(output.status, NativeRunStatus::Indeterminate);
    assert!(
        observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-a", "turn-a", TurnStatus::Interrupted)
        )
        .unwrap()
    );
    assert_eq!(output.status, NativeRunStatus::Interrupted);
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Interrupted);
    assert!(output.terminal_observed);
    assert!(output.codex_terminal_correlation_digest.is_some());
}

#[test]
fn output_is_observed_bounded_and_never_predeclares_success() {
    let mut output = output();
    let mut output_agent_output = AgentOutput::default();
    let delta = |thread: &str, text: String| {
        ServerNotification::AgentMessageDelta(AgentMessageDeltaNotification {
            thread_id: thread.to_string(),
            turn_id: "turn-a".to_string(),
            item_id: "item".to_string(),
            delta: text,
        })
    };
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        delta("unrelated", "discard".to_string()),
    )
    .unwrap();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        delta("thread-a", "model output".to_string()),
    )
    .unwrap();
    assert_eq!(output.output, "model output");
    assert_eq!(output.status, NativeRunStatus::Indeterminate);
    assert!(
        observe_for_test(
            &mut output,
            &mut output_agent_output,
            delta("thread-a", "x".repeat(MAX_OUTPUT_BYTES))
        )
        .is_err()
    );
    assert_eq!(output.output, "model output");
    assert!(!output.terminal_observed);
}

#[test]
fn in_progress_is_not_a_terminal_observation() {
    let mut output = output();
    let mut output_agent_output = AgentOutput::default();
    assert!(
        observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-a", "turn-a", TurnStatus::InProgress)
        )
        .is_err()
    );
    assert!(!output.terminal_observed);
}

#[test]
fn actual_usage_is_bound_monotonic_and_survives_terminal_failure() {
    use codex_app_server_protocol::ThreadTokenUsage;
    use codex_app_server_protocol::ThreadTokenUsageUpdatedNotification;
    use codex_app_server_protocol::TokenUsageBreakdown;
    use codex_app_server_protocol::TurnError;
    let usage = |thread: &str, tokens| {
        let counts = TokenUsageBreakdown {
            total_tokens: tokens,
            input_tokens: 0,
            cached_input_tokens: 0,
            cache_write_input_tokens: 0,
            output_tokens: tokens,
            reasoning_output_tokens: 0,
        };
        ServerNotification::ThreadTokenUsageUpdated(ThreadTokenUsageUpdatedNotification {
            thread_id: thread.to_string(),
            turn_id: "turn-a".to_string(),
            token_usage: ThreadTokenUsage {
                total: counts.clone(),
                last: counts,
                model_context_window: None,
            },
        })
    };
    let mut output = output();
    let mut output_agent_output = AgentOutput::default();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        usage("unrelated", 99),
    )
    .unwrap();
    assert_eq!(output.observed_output_tokens, None);
    observe_for_test(&mut output, &mut output_agent_output, usage("thread-a", 42)).unwrap();
    assert!(
        observe_for_test(&mut output, &mut output_agent_output, usage("thread-a", -1)).is_err()
    );
    assert!(
        observe_for_test(&mut output, &mut output_agent_output, usage("thread-a", 41)).is_err()
    );
    assert_eq!(output.observed_output_tokens, Some(42));
    let mut failed = terminal("thread-a", "turn-a", TurnStatus::Failed);
    if let ServerNotification::TurnCompleted(ref mut notification) = failed {
        notification.turn.error = Some(TurnError {
            message: "provider error".to_string(),
            codex_error_info: None,
            additional_details: None,
        });
    }
    assert!(observe_for_test(&mut output, &mut output_agent_output, failed).unwrap());
    assert_eq!(output.status, NativeRunStatus::Failed);
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Failed);
    assert_eq!(output.observed_output_tokens, Some(42));
    assert_eq!(output.stop_reason.as_deref(), Some("provider error"));
    assert!(output.terminal_observed);
    assert!(output.codex_terminal_correlation_digest.is_some());
}

fn ready_owner() -> HealthSnapshot {
    HealthSnapshot {
        promotion_ready: true,
        ready: true,
        fenced: false,
        lifecycle: serde_json::from_value(serde_json::json!("running")).unwrap(),
        process_id: 1,
        workspace: PathBuf::from("/workspace"),
        home_root: PathBuf::from("/home/agent"),
        run_root: PathBuf::from("/run/agent"),
    }
}

#[tokio::test]
async fn owner_loss_stays_denied_after_interrupt_grace_observes_completed() {
    let mut not_ready = ready_owner();
    not_ready.ready = false;
    let mut fenced = ready_owner();
    fenced.fenced = true;
    for health in [
        Ok(not_ready),
        Ok(fenced),
        Err(AgentdError::GenerationFenced(
            "generation replaced".to_string(),
        )),
        Err(AgentdError::Protocol(
            "response generation mismatch".to_string(),
        )),
        Err(AgentdError::Io(std::io::Error::from(
            std::io::ErrorKind::ConnectionReset,
        ))),
    ] {
        // This output is bound to the started thread/turn. The same health
        // reducer runs in observe(), before its error triggers TurnInterrupt.
        let mut output = output();
        let mut output_agent_output = AgentOutput::default();
        verify_owner_health(
            &mut output,
            async { Ok(ready_owner()) },
            Instant::now() + RPC_TIMEOUT,
        )
        .await
        .unwrap();
        output.observed_output_tokens = Some(42);
        assert!(
            verify_owner_health(&mut output, async { health }, Instant::now() + RPC_TIMEOUT)
                .await
                .is_err()
        );
        let lost = output.owner_authority.clone();
        assert_eq!(output.boundary_status, NativeBoundaryStatus::Quarantined);
        // Grace has no owner parameter: it can still establish provider facts.
        assert!(
            observe_for_test(
                &mut output,
                &mut output_agent_output,
                terminal("thread-a", "turn-a", TurnStatus::Completed)
            )
            .unwrap()
        );
        assert_eq!(output.status, NativeRunStatus::Completed);
        assert_eq!(output.boundary_status, NativeBoundaryStatus::Quarantined);
        assert_eq!(output.observed_output_tokens, Some(42));
        assert!(output.terminal_observed);
        assert!(!output.succeeded());
        // A later ready response cannot restore authority for this attempt.
        assert!(
            verify_owner_health(
                &mut output,
                async { Ok(ready_owner()) },
                Instant::now() + RPC_TIMEOUT
            )
            .await
            .is_err()
        );
        assert_eq!(output.owner_authority, lost);
    }
}

#[tokio::test]
async fn owner_timeout_and_terminal_first_selection_cannot_authorize_success() {
    let mut timed_out = output();
    let mut timed_out_agent_output = AgentOutput::default();
    verify_owner_health(
        &mut timed_out,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .unwrap();
    assert!(
        verify_owner_health(&mut timed_out, std::future::pending(), Instant::now())
            .await
            .is_err()
    );
    observe_for_test(
        &mut timed_out,
        &mut timed_out_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .unwrap();
    assert_eq!(timed_out.status, NativeRunStatus::Completed);
    assert_eq!(timed_out.observed_output_tokens, None);
    assert!(!timed_out.succeeded());

    let mut terminal_first = output();
    let mut terminal_first_agent_output = AgentOutput::default();
    verify_owner_health(
        &mut terminal_first,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .unwrap();
    // select! can consume Completed before a simultaneously ready health tick.
    observe_for_test(
        &mut terminal_first,
        &mut terminal_first_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .unwrap();
    let mut fenced = ready_owner();
    fenced.fenced = true;
    // run_once always executes this final check after provider cleanup.
    assert!(
        verify_owner_health(
            &mut terminal_first,
            async { Ok(fenced) },
            Instant::now() + RPC_TIMEOUT
        )
        .await
        .is_err()
    );
    assert!(!terminal_first.succeeded());
    assert!(terminal_first.terminal_observed);
}

#[tokio::test]
async fn late_reconciliation_preserves_usage_and_durable_restrictions() {
    let mut completed = output();
    let mut completed_agent_output = AgentOutput::default();
    observe_for_test(
        &mut completed,
        &mut completed_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .unwrap();
    let mut previous = output();
    previous.observed_output_tokens = Some(19);
    previous.boundary_status = NativeBoundaryStatus::TimedOut;
    previous.stop_reason = Some("request deadline elapsed".to_string());
    let mut timed_out = completed.clone();
    retain_reconciled_native_facts(&mut timed_out, Some(&previous));
    verify_owner_health(
        &mut timed_out,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .unwrap();
    assert!(timed_out.terminal_observed);
    assert_eq!(timed_out.status, NativeRunStatus::Completed);
    assert_eq!(timed_out.observed_output_tokens, Some(19));
    assert_eq!(timed_out.boundary_status, NativeBoundaryStatus::TimedOut);
    assert_eq!(timed_out.stop_reason, previous.stop_reason);
    assert!(!timed_out.succeeded());

    previous.boundary_status = NativeBoundaryStatus::Quarantined;
    previous.owner_authority = NativeOwnerAuthority::Lost {
        reason: "original owner was fenced".to_string(),
    };
    retain_reconciled_native_facts(&mut completed, Some(&previous));
    assert_eq!(
        verify_owner_health(
            &mut completed,
            async { Ok(ready_owner()) },
            Instant::now() + RPC_TIMEOUT,
        )
        .await,
        Err("original owner was fenced".to_string())
    );
    assert_eq!(completed.owner_authority, previous.owner_authority);
    assert_eq!(completed.boundary_status, NativeBoundaryStatus::Quarantined);
    assert!(!completed.succeeded());
}

#[tokio::test]
async fn success_requires_both_matching_completion_and_final_ready_owner() {
    let mut output = output();
    let mut output_agent_output = AgentOutput::default();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .unwrap();
    assert!(!output.succeeded());
    verify_owner_health(
        &mut output,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .unwrap();
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Succeeded);
    assert!(output.succeeded());
    output.status = NativeRunStatus::Interrupted;
    assert!(!output.succeeded());
}

#[test]
fn cognitive_final_use_revalidation_follows_durable_dispatch_and_precedes_turn_start() {
    let source = include_str!("native_app_server.rs");
    let compact_source = source.split_whitespace().collect::<String>();
    let wire_admission = compact_source
        .find("letrequest_receipt=adapt_product_wire_v3(")
        .expect("product-bound wire admission");
    let authority_claim = compact_source
        .find("authorizer.claim(authority_binding.clone())")
        .expect("final-use authority claim");
    let durable_dispatch = compact_source
        .find("control.dispatch_native_with_pre_effect_abort(")
        .expect("durable native dispatch");
    let revalidation = compact_source
        .find("owner.revalidate_cognitive_context(snapshot).await")
        .expect("final-use cognitive revalidation");
    let final_use_entry = compact_source
        .find("verified_use.enter(&authority_binding)")
        .expect("final-use permit entry");
    let turn_start = compact_source
        .find("send_authorized_turn_start(&mutclient,entered_use,turn_params)")
        .expect("physical turn start");
    let durable_stop = compact_source[revalidation..]
        .find("control.abort_native_before_effect(")
        .map(|position| revalidation + position)
        .expect("durable stop after failed revalidation");
    let (run, authorized_sender) = source
        .split_once("async fn send_authorized_turn_start(")
        .expect("authorized turn start helper");
    let physical_request = ".request_typed_observed(ClientRequest::TurnStart";
    assert!(!run.contains(physical_request));
    assert!(authorized_sender.contains(physical_request));
    let helper = authorized_sender
        .split_once("\n}")
        .expect("bounded authorized helper body")
        .0;
    assert!(helper.contains("_entered: EnteredUseToken"));
    assert!(helper.contains(physical_request));
    assert!(wire_admission < authority_claim);
    assert!(authority_claim < durable_dispatch);
    assert!(durable_dispatch < revalidation);
    assert!(revalidation < durable_stop);
    assert!(durable_stop < final_use_entry);
    assert!(final_use_entry < turn_start);
    assert_eq!(source.matches("ClientRequest::TurnStart").count(), 1);
}

#[cfg(unix)]
fn native_worker_tempdir() -> std::io::Result<tempfile::TempDir> {
    if cfg!(target_os = "macos") {
        // Darwin's default temporary root leaves too little room for the
        // physical fleet socket. Keep each test's private directory short.
        tempfile::tempdir_in("/tmp")
    } else {
        tempfile::tempdir()
    }
}

#[cfg(unix)]
async fn run_native_worker_test_in_child(test: &str, completed: &str) -> Result<bool> {
    const CHILD_ENV: &str = "HEPTA_NATIVE_WORKER_TEST_CHILD";
    if std::env::var(CHILD_ENV).as_deref() == Ok(test) {
        return Ok(false);
    }
    // CognitiveTestHost installs the production process-scoped Codex home.
    // Isolate each physical test even when Bazel runs one libtest executable.
    let mut command = tokio::process::Command::new(std::env::current_exe()?);
    command
        .args(["--exact", test, "--nocapture", "--test-threads=1"])
        .env(CHILD_ENV, test)
        .kill_on_drop(true);
    let output = tokio::time::timeout(Duration::from_secs(180), command.output())
        .await
        .map_err(|_| format!("isolated native worker test timed out: {test}"))??;
    assert!(
        output.status.success(),
        "isolated native worker test failed: {test}\n{}\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
    );
    assert!(
        String::from_utf8_lossy(&output.stdout)
            .lines()
            .any(|line| line == completed),
        "isolated native worker test did not reach its completion marker: {test}",
    );
    Ok(true)
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone() -> Result<()> {
    const TEST: &str = "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone";
    const COMPLETED: &str = "native worker final-use regression completed";
    if run_native_worker_test_in_child(TEST, COMPLETED).await? {
        return Ok(());
    }

    use std::sync::Arc;

    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    use codex_hepta_infer_core::durable_control::native::NativeReservationState;
    use core_test_support::responses;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    const MODEL: &str = "mock-model";
    const ACCEPT_REQUEST_ID: &str = "cognitive-final-use-accept";
    const RACE_REQUEST_ID: &str = "cognitive-final-use-race";
    const CORRECTION_REQUEST_ID: &str = "cognitive-final-use-correction-race";
    const ACCEPT_MEMORY: &str = "verified lemon orchard worker positive marker";
    const RACE_MEMORY: &str = "verified nectarine orchard final-use marker";
    const CORRECTION_MEMORY: &str = "verified kumquat orchard final-use marker";
    const CORRECTED_MEMORY: &str = "corrected kumquat orchard final-use marker";

    let diagnostic_started = std::time::Instant::now();
    let report_stage = |stage: &'static str| {
        eprintln!(
            "INFER_TEST_STAGE stage={stage} elapsed_ms={}",
            diagnostic_started.elapsed().as_millis()
        );
    };
    report_stage("mock_setup");

    let server = responses::start_mock_server().await;
    let mut completed_usage = responses::ev_completed("resp-cognitive-worker");
    completed_usage["response"]["usage"]["output_tokens"] = 7.into();
    completed_usage["response"]["usage"]["total_tokens"] = 7.into();
    let response = responses::sse(vec![
        responses::ev_response_created("resp-cognitive-worker"),
        responses::ev_message_item_added("msg-cognitive-worker", ""),
        responses::ev_output_text_delta("fresh context accepted"),
        responses::ev_assistant_message("msg-cognitive-worker", "fresh context accepted"),
        completed_usage,
    ]);
    let response_mock = responses::mount_sse_once(&server, response).await;

    // Keep the real Unix socket within Darwin's address limit while retaining
    // independent sibling paths for the agent state and the worker journal.
    let temporary = native_worker_tempdir()?;
    let root = temporary.path().join("h");
    let agent_id = codex_hepta_contracts::AgentId::parse(AGENT_ID)?;
    // This is a physical Agentd/App Server integration test: a real
    // source-built Codex CLI is required for hidden exec-server helpers.
    // Never substitute the Rust test harness for the Codex executable.
    let codex_executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        std::path::PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        let binary_name = format!("codex{}", std::env::consts::EXE_SUFFIX);
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            std::path::Path::new(&binary_name),
        )?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    report_stage("host_start");
    let host = CognitiveTestHost::start(
        root.clone(),
        agent_id,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_executable,
    )
    .await?;
    report_stage("seed_accepted_memory");
    let _accepted_memory = host
        .seed_verified_memory("worker-final-use-accept", ACCEPT_MEMORY)
        .await?;

    report_stage("issuer_start");
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        authority_directory.path(),
        /*expected_claims*/ 5,
    )
    .await?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        host.agent_id().clone(),
        /*generation*/ 1,
        MODEL.to_string(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.to_string(),
        timeout: Duration::from_secs(20),
    })?
    .with_turn_start_authorizer(Arc::new(authorizer))
    .with_observation_owner(Arc::clone(&capture))?;
    let journal = temporary.path().join("journal");
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8)
        .map_err(|error| format!("open physical worker journal: {error}"))?;

    report_stage("accepted_run");
    let accepted = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: ACCEPT_REQUEST_ID.to_string(),
                maximum_in_flight: 1,
            },
            "answer from the verified memory".to_string(),
            Some("lemon".to_string()),
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        accepted.succeeded(),
        "fresh context must reach a successful real TurnStart"
    );
    assert!(accepted.output.contains("fresh context accepted"));
    assert_eq!(accepted.observed_output_tokens, Some(7));
    report_stage("accepted_run_assertions");
    let accepted_record = durable
        .native_record(ACCEPT_REQUEST_ID)
        .cloned()
        .ok_or("missing durable accepted native record")?;
    assert_eq!(accepted_record.state, NativeReservationState::Released);
    assert!(accepted_record.dispatch.is_some());
    assert!(accepted_record.turn_id.is_some());
    assert_eq!(accepted_record.observation.as_ref(), Some(&accepted));
    assert_eq!(accepted_record.pre_dispatch_stop, None);

    let captured = capture
        .get(ACCEPT_REQUEST_ID)?
        .ok_or("missing observed native turn")?;
    assert_eq!(captured.owner(), host.agent_id());
    assert_eq!(captured.generation(), 1);
    assert_eq!(
        captured.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let submitted: TurnStartParams = serde_json::from_slice(captured.request_payload())?;
    assert_eq!(submitted.thread_id, accepted.thread_id);
    assert_eq!(
        submitted.client_user_message_id.as_deref(),
        Some(ACCEPT_REQUEST_ID)
    );
    assert_eq!(
        submitted.input,
        vec![UserInput::Text {
            text: "answer from the verified memory".into(),
            text_elements: Vec::new(),
        }]
    );
    assert!(String::from_utf8_lossy(captured.request_payload()).contains(ACCEPT_MEMORY));
    let completed: TurnCompletedNotification = serde_json::from_slice(captured.terminal_payload())?;
    assert_eq!(completed.thread_id, accepted.thread_id);
    assert_eq!(completed.turn.id, accepted.turn_id);
    assert_eq!(completed.turn.status, TurnStatus::Completed);
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(captured.output_payload())?,
        accepted
    );
    assert_eq!(
        Digest32::of_bytes(captured.request_payload()).to_string(),
        accepted_record
            .dispatch
            .as_ref()
            .unwrap()
            .codex_payload_digest
            .as_ref()
            .unwrap()
            .as_str()
    );

    // Reuse this exact physical capture; the helper only writes test Memory
    // and performs current Replay reads, without another provider request.
    memory_tests::assert_capture_memory_round_trip(&captured).await?;

    persistent_history_tests::exercise_ephemeral_unavailable(
        &driver,
        &accepted_record,
        temporary.path(),
    )
    .await?;
    assert_eq!(
        capture.get(ACCEPT_REQUEST_ID)?.unwrap().digest(),
        captured.digest()
    );
    assert_eq!(capture.capacity_refusals()?, 0);
    assert_eq!(
        response_mock.requests().len(),
        1,
        "default ephemeral history refusal must not invoke the model again",
    );
    let requests = server.received_requests().await.unwrap_or_default();
    assert!(
        requests.iter().any(|request| {
            request.url.path().ends_with("/responses")
                && String::from_utf8_lossy(&request.body).contains(ACCEPT_MEMORY)
        }),
        "physical model request must contain the exact verified cognitive context"
    );

    report_stage("seed_tombstone_memory");
    let race_memory = host
        .seed_verified_memory("worker-final-use-race", RACE_MEMORY)
        .await?;
    report_stage("tombstone_race");
    let hook = Arc::new(FinalRevalidationTestHook {
        request_id: RACE_REQUEST_ID,
        reached: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    install_final_revalidation_test_hook(Arc::clone(&hook));
    let cancellation = CancellationToken::new();
    let worker = driver.run(
        &mut durable,
        NativeAdmission {
            request_id: RACE_REQUEST_ID.to_string(),
            maximum_in_flight: 1,
        },
        "answer using the verified context".to_string(),
        Some("nectarine".to_string()),
        &cancellation,
    );
    let mutation = async {
        report_stage("tombstone_hook_wait");
        hook.reached.notified().await;
        report_stage("tombstone_mutation");
        let result = host
            .tombstone(&race_memory, "revoked during final-use race")
            .await;
        report_stage("tombstone_hook_release");
        hook.release.notify_one();
        result
    };
    let coordinated = async {
        let (worker_result, mutation_result) = tokio::join!(worker, mutation);
        mutation_result?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(worker_result)
    };
    let worker_result = match tokio::time::timeout(Duration::from_secs(30), coordinated).await {
        Ok(result) => result?,
        Err(_) => return Err("timed out coordinating cognitive final-use race".into()),
    };
    assert!(
        worker_result.is_err(),
        "a tombstone committed after durable dispatch must stop the run before TurnStart"
    );

    let stopped = durable
        .native_record(RACE_REQUEST_ID)
        .cloned()
        .ok_or("missing durable native race record")?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert!(stopped.dispatch.is_some());
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert!(
        stopped
            .pre_dispatch_stop
            .as_deref()
            .is_some_and(|reason| reason.contains("cognitive final-use revalidation failed"))
    );

    report_stage("seed_correction_memory");
    let correction_memory = host
        .seed_verified_memory("worker-final-use-correction-race", CORRECTION_MEMORY)
        .await?;
    report_stage("correction_race");
    let correction_hook = Arc::new(FinalRevalidationTestHook {
        request_id: CORRECTION_REQUEST_ID,
        reached: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    install_final_revalidation_test_hook(Arc::clone(&correction_hook));
    let correction_cancellation = CancellationToken::new();
    let correction_worker = driver.run(
        &mut durable,
        NativeAdmission {
            request_id: CORRECTION_REQUEST_ID.to_string(),
            maximum_in_flight: 1,
        },
        "answer using the verified corrected context".to_string(),
        Some("kumquat".to_string()),
        &correction_cancellation,
    );
    let correction = async {
        report_stage("correction_hook_wait");
        correction_hook.reached.notified().await;
        report_stage("correction_mutation");
        let result = host.correct(&correction_memory, CORRECTED_MEMORY).await;
        report_stage("correction_hook_release");
        correction_hook.release.notify_one();
        result
    };
    let coordinated_correction = async {
        let (worker_result, correction_result) = tokio::join!(correction_worker, correction);
        correction_result?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(worker_result)
    };
    let correction_result =
        match tokio::time::timeout(Duration::from_secs(30), coordinated_correction).await {
            Ok(result) => result?,
            Err(_) => {
                return Err("timed out coordinating cognitive final-use correction race".into());
            }
        };
    assert!(
        correction_result.is_err(),
        "a correction committed after durable dispatch must stop the run before TurnStart"
    );
    let correction_stopped = durable
        .native_record(CORRECTION_REQUEST_ID)
        .cloned()
        .ok_or("missing durable native correction-race record")?;
    assert_eq!(correction_stopped.state, NativeReservationState::Released);
    assert!(correction_stopped.dispatch.is_some());
    assert_eq!(correction_stopped.turn_id, None);
    assert_eq!(correction_stopped.observation, None);
    assert!(
        correction_stopped
            .pre_dispatch_stop
            .as_deref()
            .is_some_and(|reason| reason.contains("cognitive final-use revalidation failed"))
    );
    let physical_provider_requests = server.received_requests().await.unwrap_or_default();
    assert_eq!(
        physical_provider_requests
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        1,
        "tombstone/correction races must not add a physical Responses API request",
    );

    report_stage("durable_reopen");
    drop(durable);
    let mut reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)
        .map_err(|error| format!("reopen journal after physical worker checks: {error}"))?;
    assert_eq!(
        reopened.native_record(ACCEPT_REQUEST_ID),
        Some(&accepted_record)
    );
    assert_eq!(reopened.native_record(RACE_REQUEST_ID), Some(&stopped));
    assert_eq!(
        reopened.native_record(CORRECTION_REQUEST_ID),
        Some(&correction_stopped)
    );

    assert!(capture.get(RACE_REQUEST_ID)?.is_none());
    assert!(capture.get(CORRECTION_REQUEST_ID)?.is_none());
    let second_response = responses::sse(vec![
        responses::ev_response_created("resp-native-capture-full"),
        // A completion-only item must reach output even without streamed deltas.
        responses::ev_assistant_message(
            "msg-native-capture-full",
            "capacity does not stop the model",
        ),
        responses::ev_completed("resp-native-capture-full"),
    ]);
    let second_mock = responses::mount_sse_once(&server, second_response).await;
    let full_id = "native-capture-capacity-refusal";
    let second = driver
        .run(
            &mut reopened,
            NativeAdmission {
                request_id: full_id.to_string(),
                maximum_in_flight: 1,
            },
            "a separately authorized second turn".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        second.succeeded(),
        "full observation cache must not stop the real ordinary turn"
    );
    assert_eq!(second.output, "capacity does not stop the model");
    assert_eq!(second_mock.requests().len(), 1);
    assert!(capture.get(full_id)?.is_none());
    assert_eq!(capture.capacity_refusals()?, 1);
    assert_eq!(
        capture.get(ACCEPT_REQUEST_ID)?.unwrap().digest(),
        captured.digest()
    );
    let replay = driver
        .run(
            &mut reopened,
            NativeAdmission {
                request_id: full_id.to_string(),
                maximum_in_flight: 1,
            },
            "a separately authorized second turn".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(replay, second);
    assert_eq!(second_mock.requests().len(), 1);
    assert!(
        capture.get(full_id)?.is_none(),
        "journal replay must not synthesize provenance"
    );
    assert_eq!(capture.capacity_refusals()?, 1);
    drop(reopened);
    let plain_response = responses::sse(vec![
        responses::ev_response_created("resp-native-plain-replay"),
        responses::ev_message_item_added("msg-native-plain-replay", ""),
        responses::ev_output_text_delta("observed response without a correctness claim"),
        responses::ev_assistant_message(
            "msg-native-plain-replay",
            "observed response without a correctness claim",
        ),
        responses::ev_completed("resp-native-plain-replay"),
    ]);
    let plain_mock = responses::mount_sse_once(&server, plain_response).await;
    let mut for_replay = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    replay_physical_tests::exercise_physical_replay(
        &driver,
        &mut for_replay,
        &capture,
        &captured,
        &root,
    )
    .await?;
    assert_eq!(plain_mock.requests().len(), 1);
    drop(for_replay);
    let _ = std::fs::remove_file(&journal);
    report_stage("issuer_join");
    issuer.await??;
    report_stage("host_shutdown");
    host.shutdown().await;
    report_stage("complete");
    println!("\n{COMPLETED}");
    Ok(())
}

#[test]
fn late_completed_cannot_upgrade_cancelled_or_timed_out_boundary() {
    for boundary_status in [
        NativeBoundaryStatus::Cancelled,
        NativeBoundaryStatus::TimedOut,
    ] {
        let mut value = output();
        let mut value_agent_output = AgentOutput::default();
        value.boundary_status = boundary_status;
        value.stop_reason = Some(match boundary_status {
            NativeBoundaryStatus::Cancelled => LOCAL_CANCELLED.to_string(),
            NativeBoundaryStatus::TimedOut => LOCAL_DEADLINE_ELAPSED.to_string(),
            _ => unreachable!(),
        });
        assert!(
            observe_for_test(
                &mut value,
                &mut value_agent_output,
                terminal("thread-a", "turn-a", TurnStatus::Completed),
            )
            .unwrap()
        );
        assert_eq!(value.status, NativeRunStatus::Completed);
        assert_eq!(value.boundary_status, boundary_status);
        assert!(value.terminal_observed);
        assert!(!value.succeeded());
    }
}

#[test]
fn disconnect_event_lag_cancel_and_deadline_have_explicit_boundary_statuses() {
    assert_eq!(
        classify_observation_failure("provider events lost"),
        NativeBoundaryStatus::Quarantined
    );
    assert_eq!(
        classify_observation_failure("App Server socket disconnected"),
        NativeBoundaryStatus::Quarantined
    );
    assert_eq!(
        classify_observation_failure(LOCAL_CANCELLED),
        NativeBoundaryStatus::Cancelled
    );
    assert_eq!(
        classify_observation_failure(LOCAL_DEADLINE_ELAPSED),
        NativeBoundaryStatus::TimedOut
    );
}

#[test]
fn final_use_fence_rejects_owner_ingress_cancel_and_deadline_drift() {
    use std::path::Path;

    let ready = ready_owner();
    assert!(
        validate_post_authority_fence(
            &ready,
            Path::new("/tmp/hepta-app.sock"),
            Path::new("/tmp/hepta-app.sock"),
            /*cancelled*/ false,
            /*now_ms*/ 99,
            /*deadline_ms*/ 100,
        )
        .is_ok()
    );

    let mut fenced = ready.clone();
    fenced.fenced = true;
    assert!(
        validate_post_authority_fence(
            &fenced,
            Path::new("/tmp/hepta-app.sock"),
            Path::new("/tmp/hepta-app.sock"),
            /*cancelled*/ false,
            /*now_ms*/ 99,
            /*deadline_ms*/ 100,
        )
        .is_err()
    );
    assert!(
        validate_post_authority_fence(
            &ready,
            Path::new("/tmp/hepta-app.sock"),
            Path::new("/tmp/other.sock"),
            /*cancelled*/ false,
            /*now_ms*/ 99,
            /*deadline_ms*/ 100,
        )
        .is_err()
    );
    assert!(
        validate_post_authority_fence(
            &ready,
            Path::new("/tmp/hepta-app.sock"),
            Path::new("/tmp/hepta-app.sock"),
            /*cancelled*/ true,
            /*now_ms*/ 99,
            /*deadline_ms*/ 100,
        )
        .is_err()
    );
    assert!(
        validate_post_authority_fence(
            &ready,
            Path::new("/tmp/hepta-app.sock"),
            Path::new("/tmp/hepta-app.sock"),
            /*cancelled*/ false,
            /*now_ms*/ 100,
            /*deadline_ms*/ 100,
        )
        .is_err()
    );
}

#[path = "native_turn_capture_tests.rs"]
mod capture_tests;

#[path = "native_turn_memory_tests.rs"]
mod memory_tests;
#[cfg(unix)]
#[path = "native_persistent_history_tests.rs"]
mod persistent_history_tests;
#[cfg(unix)]
#[path = "native_reconciliation_physical_tests.rs"]
mod reconciliation_physical_tests;
#[cfg(unix)]
#[path = "native_turn_record_tests.rs"]
mod record_tests;
#[cfg(unix)]
#[path = "native_turn_remote_memory_tests.rs"]
mod remote_memory_tests;
#[path = "native_turn_replay_physical_tests.rs"]
mod replay_physical_tests;
#[path = "native_turn_replay_tests.rs"]
mod replay_tests;

#[path = "native_lexical_input_tests.rs"]
mod lexical_input_tests;
#[path = "native_plain_replay_tests.rs"]
mod plain_replay_tests;
#[path = "native_cell_sample_tests.rs"]
mod cell_sample_tests;
#[path = "native_passive_source_tests.rs"]
mod passive_source_tests;
#[path = "native_original_material_tests.rs"]
mod original_material_tests;

#[test]
fn completed_message_without_streamed_deltas_is_retained() {
    use codex_app_server_protocol::ItemCompletedNotification;
    use codex_app_server_protocol::ThreadItem;

    let mut output = output();
    let message = ServerNotification::ItemCompleted(ItemCompletedNotification {
        item: ThreadItem::AgentMessage {
            id: "item-1".to_string(),
            text: "Completed response".to_string(),
            phase: None,
            memory_citation: None,
            delivery: None,
        },
        thread_id: "thread-a".to_string(),
        turn_id: "turn-a".to_string(),
        completed_at_ms: 2,
    });

    assert!(!observe_for_test(&mut output, &mut AgentOutput::default(), message).unwrap());
    assert!(!output.terminal_observed);
    assert_eq!(output.output, "Completed response");
}

#[test]
fn completed_only_output_is_bound_deduplicated_and_never_predeclares_success() {
    let mut output = output();
    let binding = binding();
    let mut messages = AgentOutput::default();
    let item = ThreadItem::AgentMessage {
        id: "message-final".to_string(),
        text: "fresh context accepted".to_string(),
        phase: None,
        memory_citation: None,
        delivery: None,
    };
    let completed = |thread: &str| {
        observed(ServerNotification::ItemCompleted(
            codex_app_server_protocol::ItemCompletedNotification {
                thread_id: thread.to_string(),
                turn_id: "turn-a".to_string(),
                completed_at_ms: 0,
                item: item.clone(),
            },
        ))
    };
    assert!(!observe_event(&mut output, &mut messages, &completed("foreign"), &binding).unwrap());
    assert!(output.output.is_empty());
    for _ in 0..2 {
        assert!(
            !observe_event(&mut output, &mut messages, &completed("thread-a"), &binding).unwrap()
        );
        assert_eq!(output.output, "fresh context accepted");
        assert!(!output.terminal_observed);
        assert!(!output.succeeded());
    }
    let mut notification = terminal("thread-a", "turn-a", TurnStatus::Completed);
    if let ServerNotification::TurnCompleted(value) = &mut notification {
        value.turn.items.push(item);
    }
    assert!(
        observe_event(
            &mut output,
            &mut messages,
            &observed(notification),
            &binding
        )
        .unwrap()
    );
    assert_eq!(output.output, "fresh context accepted");
    assert!(output.terminal_observed);
    assert!(output.codex_terminal_correlation_digest.is_some());
}
