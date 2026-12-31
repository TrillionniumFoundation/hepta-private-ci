#![cfg(unix)]
//! The original model-only Native client rejects model-proposed MCP effects.
//! Actual empty public projections still cross the original Memory/Replay owners.
//! Ordinary external MCP execution is covered separately by external_mcp_cell.
//! Teacher SSE, configured nonsecret server and authority keys are test fixtures.
use std::sync::Arc;
use std::time::Duration;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use core_test_support::responses;
use serde_json::{Value, json};
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/native_turn_replay_document_support.rs"]
mod document_support;
#[allow(dead_code)]
#[path = "support/native_turn_replay_support.rs"]
mod replay_support;
#[path = "support/native_public_mcp_fixture.rs"]
mod mcp_support;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_model_only_native_capture_replays_empty_mcp_and_refuses_cancelled_use() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let first = responses::sse(vec![
        responses::ev_response_created("mcp-visible-first"),
        call("mcp-slow", /*left*/ 1, /*right*/ 2),
        call("mcp-fast", /*left*/ 3, /*right*/ 4),
        call("mcp-failed", /*left*/ -1, /*right*/ 2),
        responses::ev_completed("mcp-visible-first"),
    ]);
    let final_message = responses::sse(vec![
        responses::ev_response_created("mcp-visible-final"),
        responses::ev_message_item_added("mcp-visible-message", ""),
        responses::ev_output_text_delta("Visible MCP calls completed."),
        responses::ev_assistant_message("mcp-visible-message", "Visible MCP calls completed."),
        responses::ev_completed("mcp-visible-final"),
    ]);
    let model = responses::start_mock_server().await;
    let response = responses::mount_sse_sequence(&model, vec![first, final_message]).await;
    let (mcp, service) = mcp_support::McpFixture::start().await;
    let mut host = host::DriverHost::start_with_mcp_fixture(&model.uri(), &mcp.uri()).await?;
    let root = host.root.path().canonicalize()?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        host.identity.agent_id.clone(), host.identity.spawn_generation, "mock-model".into(),
        NativeTurnCaptureCapacityV1 { maximum_records: 4, maximum_payload_bytes: 1024 * 1024 },
    )?.with_public_mcp_projection(NativeMcpProjectionCapacityV1 {
        maximum_events: 32, maximum_calls: 8, maximum_payload_bytes: 16 * 1024,
    })?);
    let (authorizer, issuer) = effect::start(
        &root.join("mcp-projection-effect"), host.identity.agent_id.to_string(), /*expected_claims*/ 2,
    ).await?;
    host.driver = host.driver.with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
    let mut control = DurableInferenceControl::open(root.join("mcp-projection.journal"), /*capacity*/ 8)?;
    let prompt = "Call the configured addition tool using the three fixture inputs.".to_owned();
    let output = host.driver.run(&mut control, admission("native-mcp.complete"), prompt.clone(),
        None, &CancellationToken::new()).await?;
    assert!(output.succeeded(), "{output:?}");
    let observed = capture.get("native-mcp.complete")?.ok_or("real MCP turn was not captured")?;
    std::assert_eq!(serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?, output);
    std::assert_eq!(control.native_record("native-mcp.complete").ok_or("actual native record")?
        .observation.as_ref(), Some(&output));
    let requests = response.requests();
    std::assert_eq!(requests.len(), 2);
    for request in &requests {
        std::assert_eq!(request.body_json()["tools"], json!([]));
    }
    for call_id in ["mcp-slow", "mcp-fast", "mcp-failed"] {
        let (text, success) = requests.last().ok_or("missing actual model follow-up")?
            .function_call_output_content_and_success(call_id)
            .ok_or("missing actual unsupported tool output")?;
        std::assert_eq!(text.as_deref(),
            Some("unsupported call: mcp__native_projectionvisible_add"));
        std::assert_ne!(success, Some(true));
    }
    let physical = service.calls();
    std::assert_eq!(physical.len(), 0);
    let projection = observed.mcp_projection().ok_or("explicit projection missing")?;
    std::assert_eq!((projection.call_count(), projection.failed_call_count(),
        projection.event_count()), (0, 0, 0));
    let document: Value = serde_json::from_slice(projection.payload())?;
    std::assert_eq!(document["events"], json!([]));
    std::assert_eq!(projection.authority(), codex_hepta_types::AuthorityPosture::DENY_ALL);

    let store = CognitiveStore::open(&host.identity.layout).await?;
    let consumer_id = AgentId::parse("00000000-0000-4000-8000-000000000031")?;
    let consumer = FederationConsumerAccess::new(consumer_id.clone(),
        workspace_binding_digest(&root.join("source-workspace")));
    let other_layout = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet"))?
        .layout().agent(&consumer_id);
    let other_store = CognitiveStore::open(&other_layout).await?;
    // Same real Source/Memory/revision/purpose/current clock/revocation gates,
    // including caller-authored equal-content copies and wrong owner rejection.
    replay_support::check_permissions(&observed, &store, &consumer, &other_store).await?;

    let taken = capture.take("native-mcp.complete")?.ok_or("actual capture")?;
    document_support::assert_same(&taken, &observed);
    let before_model = model.received_requests().await.unwrap_or_default().len();
    let replayed = host.driver.run(&mut control, admission("native-mcp.complete"), prompt,
        None, &CancellationToken::new()).await?;
    std::assert_eq!(replayed, output);
    assert!(capture.get("native-mcp.complete")?.is_none());
    std::assert_eq!(service.calls(), physical);
    std::assert_eq!(model.received_requests().await.unwrap_or_default().len(), before_model);

    // A configured MCP service is not a Native effect authorization. Hold the
    // model response open; proof of send comes only from its actual HTTP log,
    // never elapsed time or an imagined fourth MCP invocation.
    let cancel_response = responses::mount_response_once(&model,
        responses::sse_response(responses::sse_completed("native-model-cancel"))
            .set_delay(Duration::from_secs(/*secs*/ 30))).await;
    let cancellation = CancellationToken::new();
    let run = host.driver.run(&mut control, admission("native-mcp.cancelled"),
        "Start the controlled model request.".into(), None, &cancellation);
    let cancel_after_model_http = async {
        let received = tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
            while cancel_response.requests().is_empty() {
                tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
            }
        }).await;
        // Also cancel on barrier failure so a failed assertion cannot silently
        // leave the original model turn running until its independent deadline.
        cancellation.cancel();
        received.map_err(|_| "actual model HTTP request did not reach the barrier")?;
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    };
    let (cancelled, cancellation_observed) = tokio::join!(run, cancel_after_model_http);
    cancellation_observed?;
    let cancelled = cancelled?;
    assert!(!cancelled.succeeded());
    std::assert_eq!(cancelled.boundary_status, NativeBoundaryStatus::Cancelled);
    assert!(capture.get("native-mcp.cancelled")?.is_none());
    std::assert_eq!(cancel_response.requests().len(), 1);
    std::assert_eq!(cancel_response.single_request().body_json()["tools"], json!([]));
    std::assert_eq!(service.calls().len(), 0);
    std::assert_eq!(capture.capacity_refusals()?, 0);
    std::assert_eq!(capture.mcp_projection_refusals()?, 0);
    store.close().await;
    other_store.close().await;
    host.shutdown().await;
    issuer.abort();
    let _ = issuer.await;
    Ok(())
}

fn admission(id: &str) -> NativeAdmission {
    NativeAdmission { request_id: id.into(), maximum_in_flight: 1 }
}
fn call(id: &str, left: i64, right: i64) -> Value {
    responses::ev_function_call_with_namespace(id, "mcp__native_projection", "visible_add",
        &json!({"left":left,"right":right}).to_string())
}
