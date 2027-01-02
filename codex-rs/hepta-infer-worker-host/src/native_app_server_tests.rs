use super::*;
use crate::tests::FixtureValue as _;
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
            operation_id: StableId::new("operation:test").required_value(),
            thread_id: StableId::new("thread-a").required_value(),
            method_id: StableId::new("turn.start").required_value(),
            payload_digest,
            lease_payload_digest: payload_digest,
            deadline_ms: 10_000,
            app_server_binding: Some(AppServerRequestBinding {
                source_admission_digest: Digest32::of_bytes(b"test-durable-admission"),
                agent_generation: Generation::new(/*value*/ 1).required_value(),
                session_id: StableId::new("session-a").required_value(),
                client_user_message_id: StableId::new("message-a").required_value(),
                user_input_digest: Digest32::of_bytes(b"test-user-input"),
                protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID).required_value(),
                app_server_version: "test-app-server".to_string(),
                codex_home_digest: Digest32::of_bytes(b"/home/agent"),
                connection_id: 7,
            }),
        },
        turn_id: StableId::new("turn-a").required_value(),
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
    agent_output: &mut AgentMessageOutput,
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
        .required_value(),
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
    .required_value()
    .fixture_value("exact turn/started must reconcile");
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
    let mut output_agent_output = AgentMessageOutput::default();
    assert!(
        !observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-b", "turn-a", TurnStatus::Completed)
        )
        .required_value()
    );
    assert!(
        !observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-a", "turn-b", TurnStatus::Completed)
        )
        .required_value()
    );
    assert_eq!(output.status, NativeRunStatus::Indeterminate);
    assert!(
        observe_for_test(
            &mut output,
            &mut output_agent_output,
            terminal("thread-a", "turn-a", TurnStatus::Interrupted)
        )
        .required_value()
    );
    assert_eq!(output.status, NativeRunStatus::Interrupted);
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Interrupted);
    assert!(output.terminal_observed);
    assert!(output.codex_terminal_correlation_digest.is_some());
}

#[test]
fn output_is_observed_bounded_and_never_predeclares_success() {
    let mut output = output();
    let mut output_agent_output = AgentMessageOutput::default();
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
    .required_value();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        delta("thread-a", "model output".to_string()),
    )
    .required_value();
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
    let mut output_agent_output = AgentMessageOutput::default();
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
    let mut output_agent_output = AgentMessageOutput::default();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        usage("unrelated", 99),
    )
    .required_value();
    assert_eq!(output.observed_output_tokens, None);
    observe_for_test(&mut output, &mut output_agent_output, usage("thread-a", 42)).required_value();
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
    assert!(observe_for_test(&mut output, &mut output_agent_output, failed).required_value());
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
        lifecycle: serde_json::from_value(serde_json::json!("running")).required_value(),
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
        let mut output_agent_output = AgentMessageOutput::default();
        verify_owner_health(
            &mut output,
            async { Ok(ready_owner()) },
            Instant::now() + RPC_TIMEOUT,
        )
        .await
        .required_value();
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
            .required_value()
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
    let mut timed_out_agent_output = AgentMessageOutput::default();
    verify_owner_health(
        &mut timed_out,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .required_value();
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
    .required_value();
    assert_eq!(timed_out.status, NativeRunStatus::Completed);
    assert_eq!(timed_out.observed_output_tokens, None);
    assert!(!timed_out.succeeded());

    let mut terminal_first = output();
    let mut terminal_first_agent_output = AgentMessageOutput::default();
    verify_owner_health(
        &mut terminal_first,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .required_value();
    // select! can consume Completed before a simultaneously ready health tick.
    observe_for_test(
        &mut terminal_first,
        &mut terminal_first_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .required_value();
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
    let mut completed_agent_output = AgentMessageOutput::default();
    observe_for_test(
        &mut completed,
        &mut completed_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .required_value();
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
    .required_value();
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
    let mut output_agent_output = AgentMessageOutput::default();
    observe_for_test(
        &mut output,
        &mut output_agent_output,
        terminal("thread-a", "turn-a", TurnStatus::Completed),
    )
    .required_value();
    assert!(!output.succeeded());
    verify_owner_health(
        &mut output,
        async { Ok(ready_owner()) },
        Instant::now() + RPC_TIMEOUT,
    )
    .await
    .required_value();
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Succeeded);
    assert!(output.succeeded());
    output.status = NativeRunStatus::Interrupted;
    assert!(!output.succeeded());
}

#[path = "native_app_server_source_order_tests.rs"]
mod source_order;

#[test]
fn cognitive_final_use_revalidation_follows_durable_dispatch_and_precedes_turn_start() {
    source_order::validate_source(include_str!("native_app_server.rs"))
        .fixture_value("durable final-use dispatch order");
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
    let root = temporary.path().canonicalize()?.join("h");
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
    let mut host = CognitiveTestHost::start(
        root.clone(),
        agent_id,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_executable,
    )
    .await
    .map_err(|error| format!("physical worker host startup: {error}"))?;
    let _accepted_memory = host
        .seed_verified_memory("worker-final-use-accept", ACCEPT_MEMORY)
        .await
        .map_err(|error| format!("physical worker accepted memory seed: {error}"))?;

    let authority_directory = native_worker_tempdir()?;
    let authority_root = authority_directory.path().canonicalize()?;
    let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        &authority_root,
        /*expected_claims*/ 5,
    )
    .await
    .map_err(|error| format!("physical worker original authority issuer startup: {error}"))?;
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
        .await
        .map_err(|error| format!("physical worker accepted native turn: {error}"))?;
    assert!(
        accepted.succeeded(),
        "fresh context must reach a successful real TurnStart"
    );
    assert!(accepted.output.contains("fresh context accepted"));
    assert_eq!(accepted.observed_output_tokens, Some(7));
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
            .required_value()
            .codex_payload_digest
            .as_ref()
            .required_value()
            .as_str()
    );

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

    let race_memory = host
        .seed_verified_memory("worker-final-use-race", RACE_MEMORY)
        .await
        .map_err(|error| format!("physical worker tombstone race memory seed: {error}"))?;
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
        hook.reached.notified().await;
        let result = host
            .tombstone(&race_memory, "revoked during final-use race")
            .await;
        hook.release.notify_one();
        result
    };
    let coordinated = async {
        let (worker_result, mutation_result) = tokio::join!(worker, mutation);
        mutation_result.map_err(|error| format!("physical worker tombstone mutation: {error}"))?;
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

    let correction_memory = host
        .seed_verified_memory("worker-final-use-correction-race", CORRECTION_MEMORY)
        .await
        .map_err(|error| format!("physical worker correction race memory seed: {error}"))?;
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
        correction_hook.reached.notified().await;
        let result = host.correct(&correction_memory, CORRECTED_MEMORY).await;
        correction_hook.release.notify_one();
        result
    };
    let coordinated_correction = async {
        let (worker_result, correction_result) = tokio::join!(correction_worker, correction);
        correction_result
            .map_err(|error| format!("physical worker correction mutation: {error}"))?;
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
        .await
        .map_err(|error| format!("physical worker observation capacity native turn: {error}"))?;
    assert!(
        second.succeeded(),
        "full observation cache must not stop the real ordinary turn"
    );
    assert_eq!(second.output, "capacity does not stop the model");
    assert_eq!(second_mock.requests().len(), 1);
    assert!(capture.get(full_id)?.is_none());
    assert_eq!(capture.capacity_refusals()?, 1);
    assert_eq!(
        capture.get(ACCEPT_REQUEST_ID)?.required_value().digest(),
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
        .await
        .map_err(|error| format!("physical worker existing journal replay: {error}"))?;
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
    issuer
        .await
        .map_err(|error| format!("physical worker authority issuer task join: {error}"))?
        .map_err(|error| format!("physical worker authority issuer completion: {error}"))?;
    // Reuse this real host: the process-wide Codex home cannot be rebound to a
    // second temporary host. Original legacy-context checks above stay intact.
    let retrieval = super::retrieval_learning_tests::exercise(&mut host, &server)
        .await
        .map_err(|error| format!("physical worker retrieval ACK exercise: {error}"))?;
    host.shutdown().await;
    retrieval
        .verify_closed()
        .map_err(|error| format!("physical worker cold retrieval owner verification: {error}"))?;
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
        let mut value_agent_output = AgentMessageOutput::default();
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
            .required_value()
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

#[test]
fn completed_message_without_streamed_deltas_is_retained() {
    use codex_app_server_protocol::ItemCompletedNotification;
    use codex_app_server_protocol::ThreadItem;

    let mut output = output();
    let mut output_agent_output = AgentMessageOutput::default();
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

    assert!(!observe_for_test(&mut output, &mut output_agent_output, message).required_value());
    assert!(!output.terminal_observed);
    assert_eq!(output.output, "Completed response");
}

#[test]
fn verified_terminal_summary_merges_started_items_without_promoting_local_authority() {
    use codex_app_server_protocol::ItemStartedNotification;
    use codex_app_server_protocol::ThreadItem;

    let message = |id: &str, text: &str| ThreadItem::AgentMessage {
        id: id.to_string(),
        text: text.to_string(),
        phase: None,
        memory_citation: None,
        delivery: None,
    };
    let started = |id: &str| {
        ServerNotification::ItemStarted(ItemStartedNotification {
            item: message(id, ""),
            thread_id: "thread-a".to_string(),
            turn_id: "turn-a".to_string(),
            started_at_ms: 1,
        })
    };
    let mut value = output();
    value.boundary_status = NativeBoundaryStatus::TimedOut;
    value.observed_output_tokens = Some(17);
    value.stop_reason = Some(LOCAL_DEADLINE_ELAPSED.to_string());
    let mut messages = AgentMessageOutput::default();
    let binding = binding();
    for event in [
        started("first"),
        started("second"),
        ServerNotification::AgentMessageDelta(AgentMessageDeltaNotification {
            thread_id: "thread-a".to_string(),
            turn_id: "turn-a".to_string(),
            item_id: "second".to_string(),
            delta: "second".to_string(),
        }),
    ] {
        assert!(
            !observe_event(&mut value, &mut messages, &observed(event), &binding).required_value()
        );
    }
    let mut event = terminal("thread-a", "turn-a", TurnStatus::Completed);
    if let ServerNotification::TurnCompleted(completed) = &mut event {
        // A partial terminal summary must retain the earlier second message.
        completed.turn.items = vec![message("first", "first "), message("third", ";third")];
    }
    assert!(observe_event(&mut value, &mut messages, &observed(event), &binding).required_value());
    assert_eq!(value.output, "first second;third");
    assert_eq!(value.status, NativeRunStatus::Completed);
    assert_eq!(value.boundary_status, NativeBoundaryStatus::TimedOut);
    assert_eq!(value.observed_output_tokens, Some(17));
    assert_eq!(value.stop_reason.as_deref(), Some(LOCAL_DEADLINE_ELAPSED));
    assert_eq!(value.owner_authority, NativeOwnerAuthority::Unverified);
    assert!(value.terminal_observed);
    assert!(value.codex_terminal_correlation_digest.is_some());
    assert!(!value.succeeded());
}

#[test]
fn rejected_terminal_summary_preserves_output_and_terminal_state_until_a_valid_summary() {
    use codex_app_server_protocol::ItemCompletedNotification;
    use codex_app_server_protocol::ThreadItem;

    let message = |id: &str, text: &str| ThreadItem::AgentMessage {
        id: id.to_string(),
        text: text.to_string(),
        phase: None,
        memory_citation: None,
        delivery: None,
    };
    for conflicting_completion in [false, true] {
        let mut value = output();
        value.observed_output_tokens = Some(17);
        let mut messages = AgentMessageOutput::default();
        let binding = binding();
        let completed = ServerNotification::ItemCompleted(ItemCompletedNotification {
            item: message("locked", "retained "),
            thread_id: "thread-a".to_string(),
            turn_id: "turn-a".to_string(),
            completed_at_ms: 1,
        });
        assert!(
            !observe_event(&mut value, &mut messages, &observed(completed), &binding)
                .required_value()
        );
        let before = value.clone();
        let mut event = terminal("thread-a", "turn-a", TurnStatus::Completed);
        if let ServerNotification::TurnCompleted(completed) = &mut event {
            let rejected = if conflicting_completion {
                message("locked", "conflicting completion")
            } else {
                message("oversized", &"x".repeat(MAX_OUTPUT_BYTES))
            };
            completed.turn.items = vec![message("new", "candidate "), rejected];
        }
        assert!(observe_event(&mut value, &mut messages, &observed(event), &binding).is_err());
        assert_eq!(value, before);

        let retry = ServerNotification::AgentMessageDelta(AgentMessageDeltaNotification {
            thread_id: "thread-a".to_string(),
            turn_id: "turn-a".to_string(),
            item_id: "new".to_string(),
            delta: "retry".to_string(),
        });
        assert!(
            !observe_event(&mut value, &mut messages, &observed(retry), &binding).required_value()
        );
        assert_eq!(value.output, "retained retry");
        assert_eq!(value.status, NativeRunStatus::Indeterminate);
        assert!(!value.terminal_observed);
        assert!(value.codex_terminal_correlation_digest.is_none());

        let mut valid = terminal("thread-a", "turn-a", TurnStatus::Completed);
        if let ServerNotification::TurnCompleted(completed) = &mut valid {
            completed.turn.items = vec![message("locked", "retained "), message("new", "retry")];
        }
        assert!(
            observe_event(&mut value, &mut messages, &observed(valid), &binding).required_value()
        );
        assert_eq!(value.output, "retained retry");
        assert_eq!(value.status, NativeRunStatus::Completed);
        assert_eq!(value.observed_output_tokens, Some(17));
        assert!(value.terminal_observed);
        assert!(value.codex_terminal_correlation_digest.is_some());
        assert!(!value.succeeded());
    }
}
