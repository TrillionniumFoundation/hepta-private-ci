//! Real ordinary-thread HTTP transport tests with authored SSE and policy leases.
//! These exercise physical host plumbing, not a real model, source-use grant, or training.
use super::*;
use codex_core::VisibleProviderCaptureV1;
use codex_core::context::ContextualUserFragment;
use codex_core::context::InternalContextSource;
use codex_core::context::InternalModelContextFragment;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

fn visible_final(id: &str, text: &str) -> serde_json::Value {
    let mut event = ev_assistant_message(id, text);
    event["item"]["phase"] = serde_json::json!("final_answer");
    event
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn ordinary_thread_capture_binds_real_body_and_waits_for_original_terminal() -> Result<()> {
    let server = start_mock_server().await;
    let response_mock = mount_sse_once(
        &server,
        sse(vec![
            ev_response_created("response-visible"),
            visible_final("item-visible", "the ordinary provider answer"),
            ev_completed("response-visible"),
        ]),
    )
    .await;
    let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
    let test = test_codex()
        .with_extensions(extensions_with_policy(Arc::clone(&state)))
        .build_with_auto_env(&server)
        .await?;
    let capture = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    test.codex.thread_extension_data().insert(capture.clone());
    test.codex
        .inject_response_items(vec![ContextualUserFragment::into(
            InternalModelContextFragment::new(
                InternalContextSource::from_static("qualification"),
                "hidden-runtime-sentinel",
            ),
        )])
        .await?;

    let submit = test.submit_text_turn("observe this existing user turn");
    tokio::pin!(submit);
    tokio::select! {
        result = &mut submit => panic!("completed before original terminal ACK: {result:?}"),
        () = state.wait_for_terminal_count(/*expected*/ 1) => {}
    }
    assert_eq!(capture.completed_count(), 0);
    assert_eq!(response_mock.requests().len(), 1);
    state.terminal_release.add_permits(/*n*/ 1);
    timeout(Duration::from_secs(/*secs*/ 5), &mut submit).await??;

    let record = capture.take().expect("original terminal succeeded");
    let actual = response_mock.single_request();
    let raw = actual.body_bytes();
    let encoded = if actual.header("content-encoding").as_deref() == Some("zstd") {
        zstd::stream::decode_all(raw.as_slice())?
    } else {
        raw
    };
    assert_eq!(
        record.encoded_body_sha256(),
        format!("{:x}", Sha256::digest(&encoded))
    );
    assert_eq!(
        record.user_text(),
        &["observe this existing user turn".to_owned()]
    );
    assert!(
        actual
            .message_input_texts("user")
            .iter()
            .any(|text| text.contains("hidden-runtime-sentinel"))
    );
    assert!(!serde_json::to_string(record.as_ref())?.contains("hidden-runtime-sentinel"));
    assert_eq!(
        actual.body_json()["input"][record.input_item_index()]["id"],
        record.input_request_item_id()
    );
    assert_eq!(
        record.final_text(),
        &["the ordinary provider answer".to_owned()]
    );
    assert_eq!(record.final_item_id(), "item-visible");
    assert_eq!(record.response_id(), "response-visible");
    assert_eq!(
        record.binding().attempt_id,
        state.bindings.lock().unwrap()[0].attempt_id
    );
    assert_eq!(
        record.binding().request_binding_id,
        state.bindings.lock().unwrap()[0].request_binding_id
    );
    assert_eq!(state.begin_count.load(Ordering::SeqCst), 1);
    assert_eq!(state.terminal_count.load(Ordering::SeqCst), 1);
    assert_eq!(
        state.attempts.lock().unwrap()[0].transport,
        ModelProviderTransport::Http
    );
    assert!(
        actual.body_json().pointer("/text/format").is_none(),
        "capture must not request structured teacher output"
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn full_capture_keeps_two_ordinary_turns_and_their_provider_attempts() -> Result<()> {
    let server = start_mock_server().await;
    let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
    state.terminal_release.add_permits(/*n*/ 2);
    let test = test_codex()
        .with_extensions(extensions_with_policy(Arc::clone(&state)))
        .build_with_auto_env(&server)
        .await?;
    let capture = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
    test.codex.thread_extension_data().insert(capture.clone());
    for index in 0..2 {
        let response_id = format!("response-{index}");
        let mocked = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created(&response_id),
                visible_final(&format!("item-{index}"), "ordinary answer"),
                ev_completed(&response_id),
            ]),
        )
        .await;
        test.submit_text_turn(&format!("ordinary turn {index}"))
            .await?;
        assert_eq!(mocked.requests().len(), 1);
    }
    assert_eq!(capture.completed_count(), 1);
    assert_eq!(capture.refusal_count(), 1);
    assert_eq!(capture.take().unwrap().response_id(), "response-0");
    assert_eq!(state.begin_count.load(Ordering::SeqCst), 2);
    assert_eq!(state.terminal_count.load(Ordering::SeqCst), 2);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_final_or_failed_terminal_never_becomes_visible_capture() -> Result<()> {
    for fail_terminal in [false, true] {
        let server = start_mock_server().await;
        let item = if fail_terminal {
            visible_final("item", "real final whose policy ACK fails")
        } else {
            ev_assistant_message("item", "phase unknown remains ordinary output")
        };
        let mocked = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("response"),
                item,
                ev_completed("response"),
            ]),
        )
        .await;
        let state = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        if fail_terminal {
            state.terminal_release.close();
        } else {
            state.terminal_release.add_permits(/*n*/ 1);
        }
        let test = test_codex()
            .with_extensions(extensions_with_policy(Arc::clone(&state)))
            .build_with_auto_env(&server)
            .await?;
        let capture = VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap();
        test.codex.thread_extension_data().insert(capture.clone());
        timeout(
            Duration::from_secs(/*secs*/ 5),
            test.submit_text_turn("ordinary user input"),
        )
        .await??;
        assert_eq!(mocked.requests().len(), 1);
        assert_eq!(state.terminal_count.load(Ordering::SeqCst), 1);
        assert_eq!(capture.completed_count(), 0);
    }
    Ok(())
}
