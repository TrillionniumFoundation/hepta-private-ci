#![cfg(unix)]
//! Real driver/durable-control capture plus real Memory and independent Replay.
//! The response provider and signing keys are local qualification fixtures.
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use core_test_support::responses;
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
#[path = "support/native_turn_replay_support.rs"]
mod replay_support;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_capture_replay_preserves_source_and_permission_boundaries() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::DriverHost::start(&server.uri()).await?;
    let root = host.root.path().canonicalize()?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        host.identity.agent_id.clone(),
        host.identity.spawn_generation,
        "mock-model".into(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 3,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    // Reuse the existing real Unix FinalUse fixture with exactly three claims.
    // No production authority, default capture or daemon readiness is replaced.
    let (authorizer, issuer) = effect::start(
        &root.join("replay-effect"),
        host.identity.agent_id.to_string(),
        3,
    ).await?;
    host.driver = host.driver
        .with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
    let mut control = DurableInferenceControl::open(host.root.path().join("replay.journal"), 8)?;
    let store = CognitiveStore::open(&host.identity.layout).await?;
    let other_id = AgentId::parse("00000000-0000-4000-8000-000000000031")?;
    let consumer = FederationConsumerAccess::new(
        other_id.clone(), workspace_binding_digest(&root.join("source-workspace")),
    );
    let other_layout = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet"))?
        .layout().agent(&other_id);
    let other_store = CognitiveStore::open(&other_layout).await?;

    let observed = capture_run(
        &host, &mut control, &capture, &server,
        "native-replay.read", "actual captured fixture output",
    ).await?;
    replay_support::check_permissions(&observed, &store, &consumer, &other_store).await?;

    // A durably settled journal replay returns its existing result but cannot
    // recreate the process-local observation that the explicit owner removed.
    let taken = capture.take("native-replay.read")?.ok_or("missing captured turn")?;
    document_support::assert_same(&taken, &observed);
    let before_replay = server.received_requests().await.unwrap_or_default().len();
    let replayed = host.driver.run(
        &mut control, admission("native-replay.read"), prompt(), None,
        &CancellationToken::new(),
    ).await?;
    assert!(replayed.succeeded());
    assert!(capture.get("native-replay.read")?.is_none());
    assert_eq!(server.received_requests().await.unwrap_or_default().len(), before_replay);

    let partial = capture_run(
        &host, &mut control, &capture, &server,
        "native-replay.partial", "actual partial-write fixture output",
    ).await?;
    replay_support::check_partial_write(&partial, &store).await?;

    let large = capture_run(
        &host, &mut control, &capture, &server, "native-replay.large", &"x".repeat(20_000),
    ).await?;
    let before_bound = replay_support::counts(&store).await?;
    let owner = CognitiveAccess::agent_private(large.owner().clone());
    let failed = large.save_for_replay(&store, &owner, replay_support::seconds()?).await;
    assert!(matches!(failed, Err(NativeTurnReplayErrorV1::MemoryBound)));
    assert_eq!(replay_support::counts(&store).await?, before_bound);
    document_support::assert_same(
        &large, &capture.get("native-replay.large")?.ok_or("large capture lost")?,
    );
    assert_eq!(capture.capacity_refusals()?, 0);
    assert_eq!(
        server.received_requests().await.unwrap_or_default().iter()
            .filter(|request| request.url.path().ends_with("/responses")).count(),
        3,
    );
    let before_unavailable = replay_support::counts(&store).await?;
    store.clone().close().await;
    let unavailable = partial.save_for_replay(
        &store, &owner, replay_support::seconds()?,
    ).await.unwrap_err();
    assert!(matches!(
        &unavailable, NativeTurnReplayErrorV1::Store(CognitiveStoreError::Unavailable(_)),
    ));
    assert_eq!(unavailable.acknowledged_source(), None);
    assert_eq!(replay_support::counts(&store).await?, before_unavailable);
    store.close().await;
    other_store.close().await;
    host.shutdown().await;
    issuer.abort();
    let _ = issuer.await;
    Ok(())
}

fn admission(request_id: &str) -> NativeAdmission {
    NativeAdmission { request_id: request_id.into(), maximum_in_flight: 1 }
}

fn prompt() -> String {
    "Return the qualification response.".into()
}

async fn capture_run(
    host: &host::DriverHost,
    control: &mut DurableInferenceControl,
    capture: &NativeTurnObservationOwnerV1,
    server: &wiremock::MockServer,
    request_id: &str,
    output: &str,
) -> TestResult<NativeObservedTurnV1> {
    let response = responses::mount_sse_once(server, responses::sse(vec![
        responses::ev_response_created(request_id),
        responses::ev_message_item_added(request_id, ""),
        responses::ev_output_text_delta(output),
        responses::ev_assistant_message(request_id, output),
        responses::ev_completed(request_id),
    ])).await;
    let result = host.driver.run(
        control, admission(request_id), prompt(), None, &CancellationToken::new(),
    ).await?;
    assert!(result.succeeded(), "{result:?}");
    assert!(result.output.contains(output));
    assert_eq!(response.requests().len(), 1);
    let captured = capture.get(request_id)?.ok_or("live driver did not publish observation")?;
    let decoded: NativeRunOutput = serde_json::from_slice(captured.output_payload())?;
    assert_eq!(decoded, result);
    assert_eq!(
        control.native_record(request_id).ok_or("missing durable native record")?
            .observation.as_ref(),
        Some(&result),
    );
    Ok(captured)
}
