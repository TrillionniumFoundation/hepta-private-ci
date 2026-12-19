use codex_core::NotSubmittedReason;
use codex_core::RecoverTurnRequest;
use codex_core::StartIfIdleSubmission;
use codex_core::SteerSubmission;
use codex_core::TurnInput;
use codex_core::TurnInputRequest;
use codex_core::TurnInputSubmission;
use codex_core::TurnStartOptions;
use codex_core::config::Constrained;
use codex_features::Feature;
use codex_protocol::config_types::CollaborationMode;
use codex_protocol::config_types::ModeKind;
use codex_protocol::config_types::Settings;
use codex_protocol::error::CodexErrorDetails;
use codex_protocol::protocol::AskForApproval;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::protocol::ThreadSettingsOverrides;
use codex_protocol::protocol::TurnEnvironmentSelections;
use codex_protocol::user_input::UserInput;
use core_test_support::responses;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::streaming_sse::StreamingSseChunk;
use core_test_support::streaming_sse::start_streaming_sse_server;
use core_test_support::test_codex::local;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use serde_json::Value;
use std::sync::Arc;
use std::time::Duration;
use tokio::sync::Barrier;
use tokio::sync::oneshot;
use tokio::time::timeout;

fn user_message_request(text: &str) -> TurnInputRequest {
    TurnInputRequest::user_input(vec![UserInput::Text {
        text: text.to_string(),
        text_elements: Vec::new(),
    }])
}

async fn submit_user_message(
    codex: &codex_core::CodexThread,
    text: &str,
) -> codex_protocol::error::Result<TurnInputSubmission> {
    codex.start_or_steer_turn(user_message_request(text)).await
}

#[tokio::test]
async fn start_turn_if_idle_rejects_non_user_input_that_requests_plan_mode() {
    let server = responses::start_mock_server().await;
    let test = test_codex()
        .build_with_auto_env(&server)
        .await
        .expect("build turn-input submission session");
    let original_collaboration_mode = test.codex.config_snapshot().await.collaboration_mode;

    let submission = test
        .codex
        .start_turn_if_idle(
            TurnInputRequest::new(TurnInput::ResponseItem(responses::user_message_item(
                "automatic input",
            )))
            .with_thread_settings(ThreadSettingsOverrides {
                collaboration_mode: Some(CollaborationMode {
                    mode: ModeKind::Plan,
                    settings: Settings {
                        model: test.session_configured.model.clone(),
                        reasoning_effort: None,
                        developer_instructions: None,
                    },
                }),
                ..Default::default()
            }),
        )
        .await
        .expect("idle turn submission should return a typed rejection");

    assert_eq!(
        submission,
        StartIfIdleSubmission::NotSubmitted {
            reason: NotSubmittedReason::PlanMode,
        }
    );
    assert_eq!(
        test.codex.config_snapshot().await.collaboration_mode,
        original_collaboration_mode
    );
}

#[tokio::test]
async fn recover_turn_if_idle_requires_hepta_turn_recovery_feature() {
    let server = responses::start_mock_server().await;
    let test = test_codex()
        .build_with_auto_env(&server)
        .await
        .expect("build feature-off recovery session");

    let error = test
        .codex
        .recover_turn_if_idle(RecoverTurnRequest {
            turn_id: "feature-off-turn".to_string(),
            expected_epoch: 0,
            thread_settings: ThreadSettingsOverrides::default(),
            trace: None,
        })
        .await
        .expect_err("feature-off turn recovery must fail closed");
    assert!(matches!(
        error.details(),
        CodexErrorDetails::InvalidRequest(message)
            if message == "turn recovery requires features.hepta_turn_recovery=true"
    ));
}

#[tokio::test]
async fn recover_turn_if_idle_preserves_id_and_resumes_plan_mode() {
    let server = responses::start_mock_server().await;
    // Withhold headers as well as the body: an HTTP header can generate a
    // provider event, which must revoke recovery just like an SSE body event.
    let initial_response = responses::mount_response_once(
        &server,
        responses::sse_response(responses::sse(vec![
            ev_response_created("resp-interrupted"),
            ev_completed("resp-interrupted"),
        ]))
        .set_delay(Duration::from_secs(30)),
    )
    .await;
    let test = test_codex()
        .with_config(|config| {
            let _ = config.features.enable(Feature::HeptaTurnRecovery);
        })
        .build_with_auto_env(&server)
        .await
        .expect("build recovered turn session");

    let plan_settings = ThreadSettingsOverrides {
        collaboration_mode: Some(CollaborationMode {
            mode: ModeKind::Plan,
            settings: Settings {
                model: test.session_configured.model.clone(),
                reasoning_effort: None,
                developer_instructions: None,
            },
        }),
        ..Default::default()
    };
    let original_plan_mode = plan_settings
        .collaboration_mode
        .clone()
        .expect("original Plan settings");
    let initial_submission = test
        .codex
        .start_or_steer_turn(
            user_message_request("recoverable user input")
                .with_thread_settings(plan_settings.clone()),
        )
        .await
        .expect("initial turn should start");
    assert_eq!(
        test.codex.config_snapshot().await.collaboration_mode,
        original_plan_mode
    );
    let TurnInputSubmission::Started { turn_id } = initial_submission else {
        panic!("initial recovery fixture turn must start: {initial_submission:?}");
    };
    timeout(Duration::from_secs(5), async {
        while initial_response.requests().is_empty() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("initial turn should reach the model");
    let rollout_path = test.codex.rollout_path().expect("recovery rollout path");
    let (rollout_items, _, parse_errors) =
        codex_rollout::RolloutRecorder::load_rollout_items(&rollout_path)
            .await
            .expect("read recovery rollout at the physical-send boundary");
    assert_eq!(parse_errors, 0);
    let user_index = rollout_items
        .iter()
        .position(|item| {
            serde_json::to_string(item).is_ok_and(|json| json.contains("recoverable user input"))
        })
        .expect("original user input must be durable before sampling");
    let ready_index = rollout_items
        .iter()
        .position(|item| {
            matches!(
                item,
                codex_rollout::RolloutItem::EventMsg(EventMsg::TurnRecoveryCandidate(marker))
                    if marker.turn_id == turn_id
                        && marker.state
                            == codex_protocol::protocol::TurnRecoveryCandidateState::Ready
            )
        })
        .expect("Ready marker must be durable before physical sampling");
    let last_recovery_state = rollout_items.iter().rev().find_map(|item| match item {
        codex_rollout::RolloutItem::EventMsg(EventMsg::TurnRecoveryCandidate(marker))
            if marker.turn_id == turn_id =>
        {
            Some(marker.state)
        }
        _ => None,
    });
    assert_eq!(
        last_recovery_state,
        Some(codex_protocol::protocol::TurnRecoveryCandidateState::Ready),
        "no response headers or body may consume Ready before the interrupt"
    );
    assert!(
        user_index < ready_index,
        "Ready must follow the durable original input"
    );
    assert!(
        rollout_items[..ready_index]
            .iter()
            .any(|item| matches!(
                item,
                codex_rollout::RolloutItem::TurnContext(context)
                    if context.collaboration_mode.as_ref().is_some_and(|mode| mode.mode == ModeKind::Plan)
            )),
        "Ready must follow the durable Plan-mode TurnContext"
    );
    test.codex
        .submit(Op::Interrupt)
        .await
        .expect("interrupt initial turn");
    wait_for_event(&test.codex, |event| {
        matches!(event, EventMsg::TurnAborted(_))
    })
    .await;
    let expected_epoch = timeout(Duration::from_secs(5), async {
        loop {
            if let Some(epoch) = test.codex.recovery_epoch_if_idle(&turn_id).await {
                break epoch;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await;
    let expected_epoch = match expected_epoch {
        Ok(epoch) => epoch,
        Err(error) => {
            let (items, _, _) = codex_rollout::RolloutRecorder::load_rollout_items(&rollout_path)
                .await
                .expect("read recovery state after interrupt");
            let states: Vec<_> = items
                .iter()
                .filter_map(|item| match item {
                    codex_rollout::RolloutItem::EventMsg(EventMsg::TurnRecoveryCandidate(
                        marker,
                    )) if marker.turn_id == turn_id => Some(&marker.state),
                    _ => None,
                })
                .collect();
            panic!(
                "interrupted idle turn should expose its recovery epoch: {error}; persisted states: {states:?}"
            );
        }
    };

    let override_error = test
        .codex
        .recover_turn_if_idle(RecoverTurnRequest {
            turn_id: turn_id.clone(),
            expected_epoch,
            thread_settings: plan_settings,
            trace: None,
        })
        .await
        .expect_err("recovery must use the durable settings, not caller overrides");
    assert!(matches!(
        override_error.details(),
        CodexErrorDetails::InvalidRequest(message)
            if message == "turn recovery cannot override the interrupted turn settings"
    ));

    assert_eq!(
        test.codex.config_snapshot().await.collaboration_mode,
        original_plan_mode
    );
    assert_eq!(
        test.codex.recovery_epoch_if_idle(&turn_id).await,
        Some(expected_epoch)
    );
    let physical_requests = server
        .received_requests()
        .await
        .expect("recorded physical requests after rejected recovery");
    assert_eq!(
        physical_requests
            .iter()
            .filter(|request| {
                request.method == wiremock::http::Method::POST
                    && request.url.path() == "/v1/responses"
            })
            .count(),
        1,
        "rejected recovery must not send another response request"
    );

    let recovered_response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            ev_response_created("resp-recovered"),
            ev_completed("resp-recovered"),
        ]),
    )
    .await;
    let submission = test
        .codex
        .recover_turn_if_idle(RecoverTurnRequest {
            turn_id: turn_id.clone(),
            expected_epoch,
            thread_settings: ThreadSettingsOverrides::default(),
            trace: None,
        })
        .await
        .expect("recovered turn should start");
    assert_eq!(
        submission,
        StartIfIdleSubmission::Started {
            turn_id: turn_id.clone(),
        }
    );

    let started = wait_for_event(&test.codex, |event| {
        matches!(event, EventMsg::TurnStarted(_))
    })
    .await;
    let EventMsg::TurnStarted(started) = started else {
        unreachable!("wait_for_event returned unexpected event");
    };
    assert_eq!(started.turn_id, turn_id);
    assert_eq!(
        test.codex.config_snapshot().await.collaboration_mode.mode,
        ModeKind::Plan
    );
    wait_for_event(&test.codex, |event| {
        matches!(event, EventMsg::TurnComplete(_))
    })
    .await;

    assert_eq!(
        test.codex.config_snapshot().await.collaboration_mode,
        original_plan_mode
    );
    let physical_requests = server
        .received_requests()
        .await
        .expect("recorded physical requests after completed recovery");
    assert_eq!(
        physical_requests
            .iter()
            .filter(|request| {
                request.method == wiremock::http::Method::POST
                    && request.url.path() == "/v1/responses"
            })
            .count(),
        2,
        "recovery must retain exactly the original and recovered response requests"
    );
    assert_eq!(initial_response.requests().len(), 1);
    let recovered_request = recovered_response.single_request().body_json().to_string();
    assert_eq!(
        recovered_request.matches("recoverable user input").count(),
        1
    );
}

/// Concurrent submissions must start exactly one turn and steer the other message.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn turn_input_submission_reports_started_and_steered_for_concurrent_submissions() {
    let (release_response, response_gate) = oneshot::channel();
    let (server, _completions) = start_streaming_sse_server(vec![
        vec![
            StreamingSseChunk {
                gate: None,
                body: responses::sse(vec![ev_response_created("resp-1")]),
            },
            StreamingSseChunk {
                gate: Some(response_gate),
                body: responses::sse(vec![ev_completed("resp-1")]),
            },
        ],
        vec![StreamingSseChunk {
            gate: None,
            body: responses::sse(vec![ev_response_created("resp-2"), ev_completed("resp-2")]),
        }],
    ])
    .await;
    let test = test_codex()
        .with_model("gpt-5.4")
        .build_with_streaming_server(&server)
        .await
        .expect("build turn-input submission session");
    let codex = Arc::clone(&test.codex);
    let barrier = Arc::new(Barrier::new(3));

    let first_submission = tokio::spawn({
        let codex = Arc::clone(&codex);
        let barrier = Arc::clone(&barrier);
        async move {
            barrier.wait().await;
            submit_user_message(codex.as_ref(), "first message").await
        }
    });
    let second_submission = tokio::spawn({
        let codex = Arc::clone(&codex);
        let barrier = Arc::clone(&barrier);
        async move {
            barrier.wait().await;
            submit_user_message(codex.as_ref(), "second message").await
        }
    });
    barrier.wait().await;

    timeout(
        Duration::from_secs(5),
        server.wait_for_request_count(/*count*/ 1),
    )
    .await
    .expect("the started turn should reach its first model request");
    release_response
        .send(())
        .expect("response gate should remain open");

    let (first_submission, second_submission) = timeout(Duration::from_secs(5), async {
        tokio::join!(first_submission, second_submission)
    })
    .await
    .expect("both concurrent submissions should resolve once their messages are submitted");
    let first_submission = first_submission
        .expect("first submission task should finish")
        .expect("first user message should be submitted");
    let second_submission = second_submission
        .expect("second submission task should finish")
        .expect("second user message should be submitted");
    let (started_turn_id, steered_turn_id, started_message) =
        match (&first_submission, &second_submission) {
            (
                TurnInputSubmission::Started { turn_id: started },
                TurnInputSubmission::Steered { turn_id: steered },
            ) => (started, steered, "first message"),
            (
                TurnInputSubmission::Steered { turn_id: steered },
                TurnInputSubmission::Started { turn_id: started },
            ) => (started, steered, "second message"),
            _ => panic!(
                "concurrent messages must start exactly one turn and steer the other: \
             {first_submission:?}, {second_submission:?}"
            ),
        };
    assert_eq!(started_turn_id, steered_turn_id);

    wait_for_event(codex.as_ref(), |event| {
        matches!(event, EventMsg::TurnComplete(_))
    })
    .await;

    let requests = server.requests().await;
    assert_eq!(requests.len(), 2);
    let request_bodies: Vec<Value> = requests
        .iter()
        .map(|request| serde_json::from_slice(request).expect("parse model request"))
        .collect();
    assert!(request_bodies[0].to_string().contains(started_message));
    assert!(request_bodies[1].to_string().contains("first message"));
    assert!(request_bodies[1].to_string().contains("second message"));

    server.shutdown().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn turn_input_submission_applies_thread_settings_only_after_accepted_input() {
    let (release_response, response_gate) = oneshot::channel();
    let (server, _completions) = start_streaming_sse_server(vec![
        vec![
            StreamingSseChunk {
                gate: None,
                body: responses::sse(vec![ev_response_created("resp-1")]),
            },
            StreamingSseChunk {
                gate: Some(response_gate),
                body: responses::sse(vec![ev_completed("resp-1")]),
            },
        ],
        vec![StreamingSseChunk {
            gate: None,
            body: responses::sse(vec![ev_response_created("resp-2"), ev_completed("resp-2")]),
        }],
    ])
    .await;
    let test = test_codex()
        .with_model("gpt-5.4")
        .with_config(|config| {
            config.permissions.approval_policy = Constrained::allow_any(AskForApproval::OnRequest);
        })
        .build_with_streaming_server(&server)
        .await
        .expect("build approval-constrained turn-input submission session");
    let codex = &test.codex;

    let started = submit_user_message(codex, "start turn")
        .await
        .expect("first message should start a turn");
    let TurnInputSubmission::Started { turn_id } = started else {
        panic!("first message should start a turn");
    };
    timeout(
        Duration::from_secs(5),
        server.wait_for_request_count(/*count*/ 1),
    )
    .await
    .expect("started turn should reach its first model request");

    let steered_cwd = test.config.cwd.join("steered-environment");
    let steered_environments =
        TurnEnvironmentSelections::new(steered_cwd.clone(), vec![local(steered_cwd)]);
    let steered = codex
        .start_or_steer_turn(
            user_message_request("steer active turn").with_thread_settings(
                ThreadSettingsOverrides {
                    approval_policy: Some(AskForApproval::Never),
                    environments: Some(steered_environments.clone()),
                    ..Default::default()
                },
            ),
        )
        .await
        .expect("persistent settings should not reject a steer");
    assert_eq!(steered, TurnInputSubmission::Steered { turn_id });
    assert_eq!(
        codex.config_snapshot().await.approval_policy,
        AskForApproval::Never
    );
    assert_eq!(
        codex.environment_selections().await,
        steered_environments.environments
    );

    release_response
        .send(())
        .expect("response gate should remain open");
    wait_for_event(codex, |event| matches!(event, EventMsg::TurnComplete(_))).await;

    let rejected_cwd = test.config.cwd.join("rejected-environment");
    let rejected = codex
        .steer_turn(
            user_message_request("no active turn").with_thread_settings(ThreadSettingsOverrides {
                approval_policy: Some(AskForApproval::OnRequest),
                environments: Some(TurnEnvironmentSelections::new(
                    rejected_cwd.clone(),
                    vec![local(rejected_cwd)],
                )),
                ..Default::default()
            }),
            "missing-turn".to_string(),
        )
        .await
        .expect("idle steer should return a typed rejection");
    assert_eq!(
        rejected,
        SteerSubmission::NotSubmitted {
            reason: NotSubmittedReason::NoActiveTurn,
        }
    );
    assert_eq!(
        codex.config_snapshot().await.approval_policy,
        AskForApproval::Never
    );
    assert_eq!(
        codex.environment_selections().await,
        steered_environments.environments
    );
    server.shutdown().await;
}

#[tokio::test]
async fn start_or_steer_turn_requires_matching_active_output_schema() {
    let (release_response, response_gate) = oneshot::channel();
    let (server, _completions) = start_streaming_sse_server(vec![
        vec![
            StreamingSseChunk {
                gate: None,
                body: responses::sse(vec![ev_response_created("resp-1")]),
            },
            StreamingSseChunk {
                gate: Some(response_gate),
                body: responses::sse(vec![ev_completed("resp-1")]),
            },
        ],
        vec![StreamingSseChunk {
            gate: None,
            body: responses::sse(vec![ev_response_created("resp-2"), ev_completed("resp-2")]),
        }],
    ])
    .await;
    let test = test_codex()
        .with_config(|config| {
            config.permissions.approval_policy = Constrained::allow_any(AskForApproval::OnRequest);
        })
        .build_with_streaming_server(&server)
        .await
        .expect("build turn-input submission session");
    let codex = &test.codex;
    let active_schema: Value = serde_json::from_str(
        r#"{"type":"object","properties":{"answer":{"type":"string"},"count":{"type":"number"}},"required":["answer","count"]}"#,
    )
    .expect("parse active schema");
    let matching_schema_with_different_object_order: Value = serde_json::from_str(
        r#"{"required":["answer","count"],"properties":{"count":{"type":"number"},"answer":{"type":"string"}},"type":"object"}"#,
    )
    .expect("parse matching schema");
    let different_schema: Value = serde_json::from_str(
        r#"{"type":"object","properties":{"answer":{"type":"number"}},"required":["answer"]}"#,
    )
    .expect("parse different schema");

    let started = codex
        .start_or_steer_turn(
            user_message_request("start turn").on_start(TurnStartOptions {
                final_output_json_schema: Some(active_schema),
                ..Default::default()
            }),
        )
        .await
        .expect("first message should start a turn");
    let TurnInputSubmission::Started { turn_id } = started else {
        panic!("first message should start a turn");
    };
    timeout(
        Duration::from_secs(5),
        server.wait_for_request_count(/*count*/ 1),
    )
    .await
    .expect("started turn should reach its first model request");

    let rejected = codex
        .start_or_steer_turn(
            user_message_request("rejected steer")
                .with_thread_settings(ThreadSettingsOverrides {
                    approval_policy: Some(AskForApproval::Never),
                    ..Default::default()
                })
                .on_start(TurnStartOptions {
                    final_output_json_schema: Some(different_schema),
                    ..Default::default()
                }),
        )
        .await
        .expect("schema mismatch should return a typed rejection");
    assert_eq!(
        rejected,
        TurnInputSubmission::NotSubmitted {
            reason: NotSubmittedReason::ActiveTurnOutputSchemaMismatch,
        }
    );
    assert_eq!(
        codex.config_snapshot().await.approval_policy,
        AskForApproval::OnRequest
    );

    let steered = codex
        .start_or_steer_turn(
            user_message_request("accepted steer").on_start(TurnStartOptions {
                final_output_json_schema: Some(matching_schema_with_different_object_order),
                ..Default::default()
            }),
        )
        .await
        .expect("matching schema should steer");
    assert_eq!(steered, TurnInputSubmission::Steered { turn_id });

    release_response
        .send(())
        .expect("response gate should remain open");
    wait_for_event(codex, |event| matches!(event, EventMsg::TurnComplete(_))).await;

    let requests = server.requests().await;
    assert_eq!(requests.len(), 2);
    let second_request = String::from_utf8_lossy(&requests[1]);
    assert!(second_request.contains("accepted steer"));
    assert!(!second_request.contains("rejected steer"));
    server.shutdown().await;
}

#[path = "turn_input_idle_terminalization.rs"]
mod idle_terminalization;
