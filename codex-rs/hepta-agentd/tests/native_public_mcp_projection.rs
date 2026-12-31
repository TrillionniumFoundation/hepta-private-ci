#![cfg(unix)]
//! Real model-proposed MCP calls -> original manager/transport -> same Native
//! event stream -> actual Memory/Replay. No synthetic event enters this path.
//! The model SSE, nonsecret addition server, initial keys and owner are fixtures.
use std::sync::Arc;
use std::sync::atomic::Ordering;

use app_test_support::create_mock_responses_server_sequence;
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
async fn actual_native_mcp_public_projection_replays_exact_observations_and_refuses_cancelled_use() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let first = responses::sse(vec![
        responses::ev_response_created("mcp-visible-first"),
        call("mcp-slow", 1, 2),
        call("mcp-fast", 3, 4),
        call("mcp-failed", -1, 2),
        responses::ev_completed("mcp-visible-first"),
    ]);
    let final_message = responses::sse(vec![
        responses::ev_response_created("mcp-visible-final"),
        responses::ev_message_item_added("mcp-visible-message", ""),
        responses::ev_output_text_delta("Visible MCP calls completed."),
        responses::ev_assistant_message("mcp-visible-message", "Visible MCP calls completed."),
        responses::ev_completed("mcp-visible-final"),
    ]);
    let cancel_call = responses::sse(vec![
        responses::ev_response_created("mcp-visible-cancel"),
        call("mcp-cancel", 99, 1),
        responses::ev_completed("mcp-visible-cancel"),
    ]);
    let model = create_mock_responses_server_sequence(vec![first, final_message, cancel_call]).await;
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
        &root.join("mcp-projection-effect"), host.identity.agent_id.to_string(), 2,
    ).await?;
    host.driver = host.driver.with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
    let mut control = DurableInferenceControl::open(root.join("mcp-projection.journal"), 8)?;
    let prompt = "Call the configured addition tool using the three fixture inputs.".to_owned();
    let output = host.driver.run(&mut control, admission("native-mcp.complete"), prompt.clone(),
        None, &CancellationToken::new()).await?;
    assert!(output.succeeded(), "{output:?}");
    let observed = capture.get("native-mcp.complete")?.ok_or("real MCP turn was not captured")?;
    assert_eq!(serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?, output);
    assert_eq!(control.native_record("native-mcp.complete").ok_or("actual native record")?
        .observation.as_ref(), Some(&output));
    assert!(service.initialized.load(Ordering::SeqCst) > 0);
    assert!(service.listed.load(Ordering::SeqCst) > 0);
    let physical = service.calls();
    assert_eq!(physical.len(), 3);
    let projection = observed.mcp_projection().ok_or("explicit projection missing")?;
    assert_eq!((projection.call_count(), projection.failed_call_count()), (3, 1));
    assert_eq!(projection.event_count(), 6);
    let document: Value = serde_json::from_slice(projection.payload())?;
    let events = document["events"].as_array().ok_or("projection event array")?;
    let mut started = std::collections::BTreeSet::new();
    let mut completed = Vec::new();
    for (ordinal, event) in events.iter().enumerate() {
        assert_eq!(event["ordinal"], ordinal);
        let notification = &event["notification"];
        assert_eq!(notification["threadId"], output.thread_id);
        assert_eq!(notification["turnId"], output.turn_id);
        let item = &notification["item"];
        let id = item["id"].as_str().ok_or("actual public item id")?;
        let call = physical.iter().find(|call| call.call_id == id).ok_or("public item has no physical MCP call")?;
        assert_eq!(item["server"], "native_projection");
        assert_eq!(item["tool"], "visible_add");
        assert_eq!(item["arguments"], call.arguments);
        match notification["method"].as_str() {
            Some("item/started") => {
                assert!(started.insert(id.to_owned()));
                assert_eq!(item["status"], "inProgress");
            }
            Some("item/completed") => {
                assert!(started.contains(id));
                completed.push(id.to_owned());
                let sum = call.arguments["left"].as_i64().ok_or("left")?
                    + call.arguments["right"].as_i64().ok_or("right")?;
                assert_eq!(item["result"]["structuredContent"], json!({"sum":sum}));
                assert_eq!(item["result"]["content"], json!([{"type":"text","text":format!("sum = {sum}")}]));
                assert_eq!(item["status"], if id == "mcp-failed" { "failed" } else { "completed" });
                assert!(item["result"].get("_meta").is_none());
            }
            _ => return Err("unexpected public projection method".into()),
        }
    }
    let fast = completed.iter().position(|id| id == "mcp-fast").ok_or("fast completed")?;
    let slow = completed.iter().position(|id| id == "mcp-slow").ok_or("slow completed")?;
    assert!(fast < slow, "the controlled real read-only calls must overlap");
    assert!(!std::str::from_utf8(projection.payload())?.contains("not-part-of-public-projection"));
    assert_eq!(projection.authority(), codex_hepta_types::AuthorityPosture::DENY_ALL);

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
    assert_eq!(replayed, output);
    assert!(capture.get("native-mcp.complete")?.is_none());
    assert_eq!(service.calls(), physical);
    assert_eq!(model.received_requests().await.unwrap_or_default().len(), before_model);

    // Cancel only after the real MCP HTTP server has received the fourth call.
    // The external read-only operation may already have happened; cancellation
    // does not fabricate a completed capture or imply rollback of tool work.
    let cancellation = CancellationToken::new();
    let run = host.driver.run(&mut control, admission("native-mcp.cancelled"),
        "Start the controlled slow addition call.".into(), None, &cancellation);
    let cancel_after_transport = async {
        service.wait_for_calls(4).await?;
        cancellation.cancel();
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    };
    let (cancelled, cancellation_observed) = tokio::join!(run, cancel_after_transport);
    cancellation_observed?;
    let cancelled = cancelled?;
    assert!(!cancelled.succeeded());
    assert_eq!(cancelled.boundary_status, NativeBoundaryStatus::Cancelled);
    assert!(capture.get("native-mcp.cancelled")?.is_none());
    assert_eq!(service.calls().len(), 4);
    assert_eq!(capture.capacity_refusals()?, 0);
    assert_eq!(capture.mcp_projection_refusals()?, 0);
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
