//! Actual ordinary HTTP thread, original Session/router and built-in plan tool.
//! SSE and policy leases are authored local transport fixtures, not a real
//! provider, independent consent, signed row, training or external tool effect.
use super::*;
use codex_core::ProviderBoundToolRecordV1;
use codex_core::ToolAttemptCaptureV1;
use codex_core::ToolAttemptTextV1;
use codex_core::ToolHandlerObservationV1;
use codex_core::TurnInputRequest;
use codex_core::VisibleProviderCaptureV1;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::user_input::UserInput;
use core_test_support::responses::mount_sse_sequence;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

const PLAN_ARGS: &str =
    r#"{"plan":[{"step":"observe the actual plan handler","status":"completed"}]}"#;

fn plan_item(id: Option<&str>) -> serde_json::Value {
    let mut item = serde_json::json!({
        "type":"function_call", "call_id":"reused-call", "name":"update_plan", "arguments":PLAN_ARGS,
    });
    if let Some(id) = id {
        item["id"] = serde_json::json!(id);
    }
    serde_json::json!({"type":"response.output_item.done", "item":item})
}

fn tool_response(id: &str, item_id: Option<&str>) -> String {
    let mut completed = ev_completed(id);
    completed["response"]["end_turn"] = serde_json::json!(false);
    sse(vec![ev_response_created(id), plan_item(item_id), completed])
}

async fn next_bound(owner: &ToolAttemptCaptureV1) -> Result<Arc<ProviderBoundToolRecordV1>> {
    Ok(timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            if let Some(record) = owner.take_provider_bound() {
                break record;
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 1)).await;
        }
    })
    .await?)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_session_tool_precedes_provider_ack_and_reused_call_ids_do_not_join_attempts()
-> Result<()> {
    let server = start_mock_server().await;
    let mocked = mount_sse_sequence(
        &server,
        vec![
            tool_response("response-tool-0", Some("fc_real_0")),
            sse(vec![
                ev_response_created("response-final-0"),
                ev_assistant_message("msg-0", "done"),
                ev_completed("response-final-0"),
            ]),
            tool_response("response-tool-1", Some("fc_real_1")),
            sse(vec![
                ev_response_created("response-final-1"),
                ev_assistant_message("msg-1", "done"),
                ev_completed("response-final-1"),
            ]),
        ],
    )
    .await;
    let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
    let test = test_codex()
        .with_extensions(extensions_with_policy(Arc::clone(&state)))
        .build_with_auto_env(&server)
        .await?;
    let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let capture = ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
    test.codex.thread_extension_data().insert(visible);
    test.codex.thread_extension_data().insert(capture.clone());
    let mut previous: Option<Arc<ProviderBoundToolRecordV1>> = None;
    for index in 0..2 {
        let input = format!("submitted user turn {index}");
        test.codex
            .start_or_steer_turn(TurnInputRequest::user_input(vec![UserInput::Text {
                text: input.clone(),
                text_elements: Vec::new(),
            }]))
            .await?;
        // PlanUpdate is emitted by the real built-in handler. The provider's
        // own terminal is still gated, not a capture-generated tool marker.
        timeout(
            Duration::from_secs(/*secs*/ 5),
            wait_for_event(&test.codex, |event| {
                matches!(event, EventMsg::PlanUpdate(_))
            }),
        )
        .await?;
        timeout(
            Duration::from_secs(/*secs*/ 5),
            state.wait_for_terminal_count(index * 2 + 1),
        )
        .await?;
        assert_eq!(mocked.requests().len(), index * 2 + 1);
        assert_eq!(capture.pending_count(), Some(1));
        assert!(capture.take_provider_bound().is_none());
        state.terminal_release.add_permits(/*n*/ 2);
        timeout(
            Duration::from_secs(/*secs*/ 5),
            wait_for_event(&test.codex, |event| {
                matches!(event, EventMsg::TurnComplete(_))
            }),
        )
        .await?;
        let record = next_bound(&capture).await?;
        let requests = mocked.requests();
        assert_eq!(requests.len(), (index + 1) * 2);
        let actual = &requests[index * 2];
        let raw = actual.body_bytes();
        let encoded = if actual.header("content-encoding").as_deref() == Some("zstd") {
            zstd::stream::decode_all(raw.as_slice())?
        } else {
            raw
        };
        assert_eq!(
            record.input().encoded_body_sha256(),
            format!("{:x}", Sha256::digest(&encoded))
        );
        assert_eq!(record.input().user_text(), &[input]);
        assert_eq!(
            actual.body_json()["input"][record.input().input_item_index()]["id"],
            record.input().input_request_item_id()
        );
        assert!(actual.body_json().pointer("/text/format").is_none());
        assert_eq!(
            record.input().binding().attempt_id,
            state.bindings.lock().unwrap()[index * 2].attempt_id
        );
        assert_eq!(record.output().item_id(), format!("fc_real_{index}"));
        assert_eq!(record.tool().call_id(), "reused-call");
        assert_eq!(
            record.tool().handler(),
            ToolHandlerObservationV1::Returned {
                success_for_logging: true
            }
        );
        assert_eq!(
            record.tool().arguments(),
            &ToolAttemptTextV1::Text {
                format: "function_arguments",
                text: PLAN_ARGS.into(),
            }
        );
        assert_eq!(
            record.tool().model_input(),
            &ToolAttemptTextV1::Text {
                format: "model_input_text",
                text: "Plan updated".into(),
            }
        );
        assert!(record.provider_terminal().completion_confirmed());
        assert_eq!(record.provider_terminal().end_turn(), Some(false));
        assert_eq!(capture.pending_count(), Some(0));
        assert!(capture.take().is_none());
        if let Some(previous) = previous {
            assert_ne!(
                previous.input().binding().attempt_id,
                record.input().binding().attempt_id
            );
            assert_ne!(previous.tool().attempt_id(), record.tool().attempt_id());
            assert_ne!(previous.relation_sha256(), record.relation_sha256());
        }
        previous = Some(record);
    }
    assert_eq!(state.begin_count.load(Ordering::SeqCst), 4);
    assert_eq!(state.terminal_count.load(Ordering::SeqCst), 4);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_terminal_failure_or_cancel_after_handler_keeps_two_distinct_cuts() -> Result<()> {
    for cancel in [false, true] {
        let server = start_mock_server().await;
        let mocked = mount_sse_once(
            &server,
            tool_response("response-uncertain", Some("fc_executed")),
        )
        .await;
        let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        let test = test_codex()
            .with_extensions(extensions_with_policy(Arc::clone(&state)))
            .build_with_auto_env(&server)
            .await?;
        let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let capture =
            ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
        test.codex.thread_extension_data().insert(visible);
        test.codex.thread_extension_data().insert(capture.clone());
        test.codex
            .start_or_steer_turn(TurnInputRequest::user_input(vec![UserInput::Text {
                text: "run this ordinary plan".into(),
                text_elements: Vec::new(),
            }]))
            .await?;
        timeout(
            Duration::from_secs(/*secs*/ 5),
            wait_for_event(&test.codex, |event| {
                matches!(event, EventMsg::PlanUpdate(_))
            }),
        )
        .await?;
        timeout(
            Duration::from_secs(/*secs*/ 5),
            state.wait_for_terminal_count(/*expected*/ 1),
        )
        .await?;
        assert!(capture.take_provider_bound().is_none());
        if cancel {
            test.codex.submit(Op::Interrupt).await?;
            timeout(
                Duration::from_secs(/*secs*/ 5),
                wait_for_event(&test.codex, |event| {
                    matches!(event, EventMsg::TurnAborted(_))
                }),
            )
            .await?;
            state.terminal_release.add_permits(/*n*/ 1);
        } else {
            state.terminal_release.close();
            timeout(
                Duration::from_secs(/*secs*/ 5),
                wait_for_event(&test.codex, |event| {
                    matches!(event, EventMsg::TurnComplete(_))
                }),
            )
            .await?;
        }
        let record = next_bound(&capture).await?;
        assert_eq!(record.provider_terminal().observed_terminal(), "completed");
        assert_eq!(
            record.provider_terminal().lease_terminal_acknowledged(),
            cancel
        );
        assert_eq!(
            record.provider_terminal().consumer_cancelled_at_cut(),
            cancel
        );
        assert!(!record.provider_terminal().completion_confirmed());
        assert_ne!(
            record.tool().handler(),
            ToolHandlerObservationV1::NotStarted
        );
        // The original Session drains in-flight tools even after a provider
        // error. A built-in handler may therefore have a real converted result;
        // cancellation does not retroactively make that result unobserved.
        if let ToolAttemptTextV1::Text { format, text } = record.tool().model_input() {
            assert_eq!(*format, "model_input_text");
            assert_eq!(text, "Plan updated");
        } else {
            assert!(cancel);
            assert_eq!(record.tool().model_input(), &ToolAttemptTextV1::NotObserved);
        }
        assert_eq!(capture.pending_count(), Some(0));
        assert_eq!(state.begin_count.load(Ordering::SeqCst), 1);
        assert_eq!(
            mocked.requests().len(),
            1,
            "no capture-triggered provider replay"
        );
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_raw_provider_id_keeps_normal_tool_execution_without_a_join() -> Result<()> {
    let server = start_mock_server().await;
    let mocked = mount_sse_sequence(
        &server,
        vec![
            tool_response("response-no-provider-id", /*item_id*/ None),
            sse(vec![
                ev_response_created("response-final"),
                ev_assistant_message("msg-final", "done"),
                ev_completed("response-final"),
            ]),
        ],
    )
    .await;
    let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
    state.terminal_release.add_permits(/*n*/ 2);
    let test = test_codex()
        .with_extensions(extensions_with_policy(Arc::clone(&state)))
        .build_with_auto_env(&server)
        .await?;
    let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let capture = ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
    test.codex.thread_extension_data().insert(visible);
    test.codex.thread_extension_data().insert(capture.clone());
    timeout(
        Duration::from_secs(/*secs*/ 5),
        test.submit_text_turn("ordinary input without a provider item ID"),
    )
    .await??;
    assert_eq!(mocked.requests().len(), 2);
    assert_eq!(state.begin_count.load(Ordering::SeqCst), 2);
    assert!(capture.take_provider_bound().is_none());
    let independent = capture
        .take()
        .expect("original tool path ran after its local ID assignment");
    assert_eq!(
        independent.handler(),
        ToolHandlerObservationV1::Returned {
            success_for_logging: true
        }
    );
    assert_eq!(
        independent.model_input(),
        &ToolAttemptTextV1::Text {
            format: "model_input_text",
            text: "Plan updated".into(),
        }
    );
    assert_eq!(capture.pending_count(), Some(0));
    Ok(())
}
