//! Authored controller cuts and actual ToolCallRuntime/hook execution. The
//! separate HTTP suite exercises real mapper/Session/policy-lease plumbing.
//! These fixtures do not sign source-use grants or invoke a real model.
use super::*;
use crate::VisibleProviderCaptureV1;
use crate::client_common::ProviderEventEnvelope;
use crate::client_common::ResponseStream;
use crate::tool_attempt_capture::ProviderToolController;
use crate::visible_provider_capture::PendingVisibleAttempt;
use crate::visible_provider_capture::VisibleBodyObserver;
use codex_api::EncodedRequestBodyObserver;
use codex_api::ResponseEvent;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use codex_protocol::models::ResponseItem;
use futures::StreamExt;
use pretty_assertions::assert_eq;

async fn observed_input(
    visible: &VisibleProviderCaptureV1,
    runtime: &ToolCallRuntime,
    attempt: &str,
) -> Arc<PendingVisibleAttempt> {
    let session = ExtensionData::new("session-fixture");
    let thread_id = runtime.session.thread_id.to_string();
    let turn_id = &runtime.step_context.turn.sub_id;
    let turn = ExtensionData::new(turn_id.clone());
    let digest =
        crate::model_provider_policy::bytes_sha256(b"authored controller fixture").unwrap();
    let submitted: ResponseItem = serde_json::from_value(serde_json::json!({
        "type":"message", "id":"msg_submitted", "role":"user",
        "content":[{"type":"input_text","text":"submitted input, not hidden context"}]
    }))
    .unwrap();
    visible.record_submitted_input(&thread_id, turn_id, &submitted);
    let request = [submitted];
    let pending = visible
        .admit(
            ModelProviderInvocationInput {
                schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
                session_store: &session,
                thread_store: &runtime.session.services.thread_extension_data,
                turn_store: &turn,
                attempt_id: attempt,
                request_binding_id: "authored-request",
                thread_id: &thread_id,
                turn_id,
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "fixture",
                provider_config_sha256: &digest,
                model: "fixture",
                transport: ModelProviderTransport::Http,
                endpoint_sha256: &digest,
                logical_request_sha256: &digest,
                wire_semantic_sha256: &digest,
                ephemeral_input_sha256: None,
                ephemeral_input_witness_sha256: None,
                previous_response_id_sha256: None,
                generate: true,
            },
            &request,
        )
        .unwrap();
    VisibleBodyObserver {
        previous: None,
        capture: Arc::clone(&pending),
    }
    .observe_encoded_body(&serde_json::to_vec(&serde_json::json!({"input":request})).unwrap())
    .await
    .unwrap();
    pending
}

fn raw_tool(id: &str, call_id: &str, arguments: &str) -> ResponseItem {
    serde_json::from_value(serde_json::json!({
        "type":"function_call", "id":id, "call_id":call_id,
        "name":"capture_fixture", "arguments":arguments
    }))
    .unwrap()
}

fn author_completed_cut(controller: &mut ProviderToolController) {
    assert!(
        controller
            .observe_event(&ResponseEvent::Completed {
                response_id: "authored-response".into(),
                token_usage: None,
                end_turn: Some(false),
            })
            .is_none()
    );
    controller.lease_acknowledged(/*acknowledged*/ true);
    controller.observer_succeeded();
    controller.seal();
}

#[tokio::test]
async fn actual_hooked_tool_waits_for_independent_provider_cut() -> anyhow::Result<()> {
    for block in [false, true] {
        let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let capture =
            ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
        let (runtime, calls, _) = runtime_with_options(
            Some(&capture),
            /*policy*/ None,
            &[codex_tools::ToolName::plain("capture_fixture")],
            Some(block),
        )
        .await;
        let pending = observed_input(&visible, &runtime, "physical-fixture-a").await;
        let mut controller = ProviderToolController::new(
            Arc::new(capture.clone()),
            pending,
            CancellationToken::new(),
        )
        .unwrap();
        let original = r#"{"message":"original"}"#;
        let item = raw_tool("fc_original", "same-call", original);
        let ticket = controller
            .observe_event(&ResponseEvent::OutputItemDone(item.clone()))
            .unwrap();
        let actual_call = ToolRouter::build_tool_call(item)?.unwrap();
        let response = runtime
            .handle_tool_call_with_provider_origin(
                actual_call,
                CancellationToken::new(),
                Some(ticket),
            )
            .await?;
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(capture.pending_count(), Some(1));
        assert!(capture.take_provider_bound().is_none());
        assert!(
            capture.take().is_none(),
            "old Tool V2 queue is not silently upgraded"
        );
        author_completed_cut(&mut controller);
        let record = capture.take_provider_bound().unwrap();
        assert!(record.provider_terminal().completion_confirmed());
        assert_eq!(record.input().binding().attempt_id, "physical-fixture-a");
        assert_eq!(record.output().item_id(), "fc_original");
        assert_eq!(
            record.tool().arguments(),
            &ToolAttemptTextV1::Text {
                format: "function_arguments",
                text: original.into(),
            }
        );
        let ToolAttemptTextV1::Text {
            text: effective, ..
        } = record.tool().effective_arguments()
        else {
            panic!("real PreToolUse rewrite");
        };
        assert_eq!(
            serde_json::from_str::<serde_json::Value>(effective)?,
            serde_json::json!({"message":"rewritten"})
        );
        assert!(response_text(&response).contains("post-hook-visible"));
        if block {
            assert_eq!(record.tool().model_input(), &ToolAttemptTextV1::NotObserved);
        } else {
            assert_eq!(
                record.tool().model_input(),
                &ToolAttemptTextV1::Text {
                    format: "model_input_text",
                    text: "post-hook-visible".into(),
                }
            );
        }
        assert_eq!(capture.pending_count(), Some(0));
    }
    Ok(())
}

#[tokio::test]
async fn late_delta_or_duplicate_invalidates_all_unsealed_relations() -> anyhow::Result<()> {
    for variant in ["duplicate", "delta", "missing-prior-id"] {
        let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let capture =
            ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 2, &visible).unwrap();
        let (runtime, calls, _) = runtime(Some(&capture)).await;
        let pending = observed_input(&visible, &runtime, "one-actual-attempt-fixture").await;
        let mut controller = ProviderToolController::new(
            Arc::new(capture.clone()),
            pending,
            CancellationToken::new(),
        )
        .unwrap();
        for index in 0..2 {
            let item = raw_tool(&format!("fc_{index}"), &format!("call-{index}"), "ordinary");
            let ticket = controller
                .observe_event(&ResponseEvent::OutputItemDone(item.clone()))
                .unwrap();
            runtime
                .clone()
                .handle_tool_call_with_provider_origin(
                    ToolRouter::build_tool_call(item)?.unwrap(),
                    CancellationToken::new(),
                    Some(ticket),
                )
                .await?;
        }
        let late = if variant == "duplicate" {
            ResponseEvent::OutputItemDone(raw_tool("fc_0", "call-0", "changed after completion"))
        } else if variant == "delta" {
            ResponseEvent::ToolCallInputDelta {
                item_id: "fc_0".into(),
                call_id: Some("call-0".into()),
                delta: "changed".into(),
            }
        } else {
            let mut missing = raw_tool("fc_missing", "unbound-call", "ordinary");
            missing.set_id(/*id*/ None);
            assert!(
                controller
                    .observe_event(&ResponseEvent::OutputItemDone(missing))
                    .is_none()
            );
            ResponseEvent::OutputItemDone(raw_tool("fc_later", "unbound-call", "ordinary"))
        };
        assert!(controller.observe_event(&late).is_none());
        assert!(capture.take_provider_bound().is_none());
        author_completed_cut(&mut controller);
        for _ in 0..2 {
            let record = capture.take_provider_bound().unwrap();
            assert!(!record.provider_terminal().completion_confirmed());
            assert!(
                !record
                    .provider_terminal()
                    .no_related_late_or_duplicate_observed()
            );
            assert_eq!(
                record.tool().handler(),
                ToolHandlerObservationV1::Returned {
                    success_for_logging: false
                }
            );
        }
        assert_eq!(calls.load(Ordering::SeqCst), 2);
        assert_eq!(capture.pending_count(), Some(0));
    }
    Ok(())
}

#[tokio::test]
async fn public_stream_drop_and_old_controller_cannot_release_a_new_ticket() -> anyhow::Result<()> {
    let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let capture = ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
    let (runtime, _, _) = runtime(Some(&capture)).await;
    let pending = observed_input(&visible, &runtime, "queued-attempt").await;
    let mut old = ProviderToolController::new(
        Arc::new(capture.clone()),
        Arc::clone(&pending),
        CancellationToken::new(),
    )
    .unwrap();
    let item = raw_tool("fc_old", "old", "ordinary");
    let ticket = old
        .observe_event(&ResponseEvent::OutputItemDone(item.clone()))
        .unwrap();
    assert_eq!(capture.pending_count(), Some(1));
    assert!(
        old.observe_event(&ResponseEvent::OutputItemDone(raw_tool(
            "fc_full", "full", "ordinary"
        )))
        .is_none()
    );
    let (tx_event, rx_event) = tokio::sync::mpsc::channel(/*buffer*/ 1);
    tx_event
        .send(ProviderEventEnvelope {
            event: Ok(ResponseEvent::OutputItemDone(item)),
            tool_origin: Some(ticket),
        })
        .await?;
    let mut public = ResponseStream {
        rx_event,
        consumer_dropped: CancellationToken::new(),
    };
    assert!(matches!(
        public.next().await,
        Some(Ok(ResponseEvent::OutputItemDone(_)))
    ));
    assert_eq!(capture.pending_count(), Some(0));
    assert!(capture.take_provider_bound().is_none());

    let mut next =
        ProviderToolController::new(Arc::new(capture.clone()), pending, CancellationToken::new())
            .unwrap();
    let queued = next
        .observe_event(&ResponseEvent::OutputItemDone(raw_tool(
            "fc_next", "next", "ordinary",
        )))
        .unwrap();
    old.seal();
    drop(old);
    assert_eq!(
        capture.pending_count(),
        Some(1),
        "old empty registration cannot free the next slot"
    );
    drop(queued);
    assert_eq!(capture.pending_count(), Some(0));
    capture.stop().unwrap();
    capture.restart().unwrap();
    assert!(
        next.observe_event(&ResponseEvent::OutputItemDone(raw_tool(
            "fc_stale", "stale", "ordinary"
        )))
        .is_none()
    );
    assert_eq!(
        capture.pending_count(),
        Some(0),
        "old mapper cannot join the restarted generation"
    );
    Ok(())
}

#[tokio::test]
async fn wrong_source_or_routed_payload_drops_relation_but_preserves_actual_dispatch()
-> anyhow::Result<()> {
    let expected_source = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let other_source = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    let capture =
        ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &expected_source).unwrap();
    let (runtime, calls, _) = runtime(Some(&capture)).await;
    let wrong = observed_input(&other_source, &runtime, "wrong-owner").await;
    let mut controller =
        ProviderToolController::new(Arc::new(capture.clone()), wrong, CancellationToken::new())
            .unwrap();
    assert!(
        controller
            .observe_event(&ResponseEvent::OutputItemDone(raw_tool(
                "fc_wrong", "call", "original"
            )))
            .is_none()
    );
    assert_eq!(capture.pending_count(), Some(0));
    let pending = observed_input(&expected_source, &runtime, "correct-owner").await;
    let mut controller =
        ProviderToolController::new(Arc::new(capture.clone()), pending, CancellationToken::new())
            .unwrap();
    let ticket = controller
        .observe_event(&ResponseEvent::OutputItemDone(raw_tool(
            "fc_item",
            "same-call",
            "original",
        )))
        .unwrap();
    let response = runtime
        .clone()
        .handle_tool_call_with_provider_origin(
            call("different actual input"),
            CancellationToken::new(),
            Some(ticket),
        )
        .await?;
    assert_eq!(response_text(&response), "different actual input");
    author_completed_cut(&mut controller);
    assert!(capture.take_provider_bound().is_none());
    assert!(
        capture.take().is_some(),
        "actual independent Tool V2 observation is retained"
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(capture.pending_count(), Some(0));
    drop(controller);
    let pending = observed_input(&expected_source, &runtime, "namespace-owner").await;
    let mut controller =
        ProviderToolController::new(Arc::new(capture.clone()), pending, CancellationToken::new())
            .unwrap();
    let ticket = controller
        .observe_event(&ResponseEvent::OutputItemDone(raw_tool(
            "fc_namespace",
            "same-call",
            "original",
        )))
        .unwrap();
    let mut other_namespace = call("original");
    other_namespace.tool_name = codex_tools::ToolName::namespaced("foreign", "capture_fixture");
    let _actual_refusal = runtime
        .handle_tool_call_with_provider_origin(
            other_namespace,
            CancellationToken::new(),
            Some(ticket),
        )
        .await?;
    author_completed_cut(&mut controller);
    assert!(capture.take_provider_bound().is_none());
    let independent = capture
        .take()
        .expect("actual registry refusal still observed independently");
    assert_eq!(
        independent.tool_name(),
        &codex_tools::ToolName::namespaced("foreign", "capture_fixture")
    );
    assert_eq!(independent.handler(), ToolHandlerObservationV1::NotStarted);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(capture.pending_count(), Some(0));
    Ok(())
}

#[tokio::test]
async fn provider_first_then_cancelled_handler_preserves_distinct_stop_ownership()
-> anyhow::Result<()> {
    for stop_tool in [false, true] {
        let visible = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        let capture =
            ToolAttemptCaptureV1::new_with_provider_source(/*capacity*/ 1, &visible).unwrap();
        let (runtime, calls, started) = runtime(Some(&capture)).await;
        let pending = observed_input(&visible, &runtime, "cancelled-tool-attempt").await;
        let mut controller = ProviderToolController::new(
            Arc::new(capture.clone()),
            pending,
            CancellationToken::new(),
        )
        .unwrap();
        // Route the same provider item so dispatch has the normalized namespace
        // required by the captured origin.
        let item = raw_tool("fc_cancel", "same-call", "cancel");
        let ticket = controller
            .observe_event(&ResponseEvent::OutputItemDone(item.clone()))
            .unwrap();
        let actual_call = ToolRouter::build_tool_call(item)?.unwrap();
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(runtime.handle_tool_call_with_provider_origin(
            actual_call,
            cancellation.clone(),
            Some(ticket),
        ));
        tokio::time::timeout(Duration::from_secs(/*secs*/ 1), started.notified()).await?;
        if stop_tool {
            capture.stop().unwrap();
            assert!(capture.restart().is_err());
        } else {
            visible.stop().unwrap();
        }
        author_completed_cut(&mut controller);
        assert_eq!(capture.pending_count(), Some(1));
        assert!(capture.take_provider_bound().is_none());
        cancellation.cancel();
        let _actual = tokio::time::timeout(Duration::from_secs(/*secs*/ 1), task).await??;
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(capture.pending_count(), Some(0));
        if stop_tool {
            assert!(capture.take_provider_bound().is_none());
            capture.restart().unwrap();
        } else {
            let record = capture.take_provider_bound().unwrap();
            assert!(record.provider_terminal().completion_confirmed());
            assert!(record.tool().cancellation_observed());
            assert_eq!(
                record.tool().handler(),
                ToolHandlerObservationV1::ReturnedError
            );
            assert_eq!(record.tool().model_input(), &ToolAttemptTextV1::NotObserved);
        }
    }
    Ok(())
}
