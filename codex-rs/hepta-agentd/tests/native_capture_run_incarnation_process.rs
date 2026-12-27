#![cfg(unix)]
//! The actual run owner must retain both canonical snapshot content and its
//! process-local incarnation. Equal run IDs/revisions cannot bridge release.

use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::UnixNativeObserverConfigV1;
use codex_hepta_infer_worker_host::native_app_server::UnixNativeTerminalObserverV1;
use core_test_support::responses;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "support/native_capture_process_host.rs"]
mod host;
#[path = "support/native_capture_driver_host.rs"]
mod legacy;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/native_capture_durable_response.rs"]
mod response;

async fn attach(
    client: &AgentdClient,
    snapshot: AgentRunSnapshot,
    binding: &NativeIntelligenceRunBinding,
) -> TestResult<AgentRunReceipt> {
    let admitted = client.run_start(snapshot.clone()).await?;
    assert_eq!(admitted.revision, 1);
    Ok(client
        .run_attach_context(
            admitted.revision,
            AgentContextAttachment {
                run_id: snapshot.run_id,
                request_digest: snapshot.request_digest,
                objective_digest: snapshot.objective_digest,
                body_digest: snapshot.body_digest,
                artifact_set_digest: snapshot.artifact_set_digest,
                authority_epoch: snapshot.authority_epoch,
                generation: snapshot.generation,
                fence_digest: snapshot.fence_digest,
                deadline_ms: snapshot.deadline_ms,
                context_digest: binding.context_digest.clone(),
                compilation_receipt_digest: binding.envelope_digest.clone(),
            },
        )
        .await?)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_preflight_rejects_a_witnessed_decision_for_a_different_live_snapshot()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::ProcessHost::start(&server.uri()).await?;
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        1,
    )?;
    let (binding, mut snapshot) = host.admit_with_snapshot(1).await?;
    let cancelled = client
        .run_cancel(
            binding.run_id.clone(),
            binding.expected_revision,
            "qualification replaces the snapshot before dispatch".into(),
        )
        .await?;
    client
        .run_release_closed(binding.run_id.clone(), cancelled.receipt.revision)
        .await?;
    snapshot.artifact_set_digest =
        owners::digest("different-actual-canonical-snapshot").to_string();
    let recreated = attach(&client, snapshot, &binding).await?;
    assert_eq!(recreated.revision, binding.expected_revision);
    let independent =
        observer::Observer::new(Arc::clone(&host.signing), std::task::Poll::Ready(()));
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("wrong-snapshot-observer"),
        independent,
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let capture = host.capture_config(1, &endpoint, host.originals[1].clone(), &host.policy)?;
    let provider = response::mount_response(&server, "wrong-snapshot-never-dispatched").await;
    let result = host.worker(1, &binding, Some(&capture)).await?;
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("preflight run binding"));
    assert_eq!(provider.requests().len(), 0);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    endpoint.stop().await?;
    assert_eq!(
        host.stop_and_records().await?.len(),
        7,
        "no new learning row"
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_repeated_preflight_refuses_an_identical_recreated_run_without_replacing_its_slot()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::ProcessHost::start(&server.uri()).await?;
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        1,
    )?;
    let capture_client = NativeCaptureProcessClientV1::new(
        native_capture_socket_path_v1(&host.identity.control_socket),
        host.descriptor_digest,
        Duration::from_secs(5),
    )?;
    let (binding, snapshot) = host.admit_with_snapshot(1).await?;
    let original = client
        .run_status(binding.run_id.clone())
        .await?
        .ok_or("original live run")?;
    let independent =
        observer::Observer::new(Arc::clone(&host.signing), std::task::Poll::Ready(()));
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("repeat-preflight-observer"),
        independent,
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let observer = UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
        socket: endpoint.socket.clone(),
        uid: std::fs::metadata(&endpoint.socket)?.uid(),
        principal_id: host.signing.principals[1].principal_id.clone(),
        timeout: Duration::from_secs(5),
    })?;
    let request = NativeCapturePreflightV1 {
        agent_id: host.identity.agent_id.clone(),
        spawn_generation: 1,
        operation_id: owners::id(&host.request_id(1))?,
        run_id: owners::id(&binding.run_id)?,
        handoff_revision: binding.expected_revision,
        context_digest: binding.context_digest.parse()?,
        envelope_digest: binding.envelope_digest.parse()?,
        native_payload_digest: owners::digest("repeat-preflight-unexecuted-intent"),
        model: "mock-model".into(),
        policy_id: host.policy.as_str().to_owned(),
        decision: NativeCaptureDecisionWireV1 {
            original: host.originals[1].clone(),
        },
        observer_principal: observer.principal_id().clone(),
        observer_endpoint_digest: observer.endpoint_digest(),
        deadline_ms: owners::now_ms()? + 20_000,
    };
    let first = capture_client.preflight(request.clone()).await?;
    assert_eq!(
        capture_client.preflight(request.clone()).await?,
        first,
        "an exact retry on the retained run instance remains idempotent"
    );
    let cancelled = client
        .run_cancel(
            binding.run_id.clone(),
            binding.expected_revision,
            "qualification recreates the identical preflight snapshot".into(),
        )
        .await?;
    client
        .run_release_closed(binding.run_id.clone(), cancelled.receipt.revision)
        .await?;
    assert_eq!(
        attach(&client, snapshot, &binding).await?,
        original,
        "the exported snapshot, revision and handoff are identical"
    );
    // Reuse the exact original request, including its deadline. Ordinary Worker
    // restarts make a new request; the public client exercises IPC retry here.
    for _ in 0..2 {
        let error = match capture_client.preflight(request.clone()).await {
            Err(error) => error,
            Ok(_) => return Err("old preflight rebound to a recreated run".into()),
        };
        assert!(
            error
                .to_string()
                .contains("capture original preflight changed"),
            "{error}"
        );
    }
    let capture = host.capture_config(1, &endpoint, host.originals[1].clone(), &host.policy)?;
    let provider = response::mount_response(&server, "repeat-preflight-never-dispatched").await;
    let result = host.worker(1, &binding, Some(&capture)).await?;
    assert!(!result.status.success());
    assert!(
        String::from_utf8_lossy(&result.stderr)
            .contains("terminal runtime queue is full; request was not admitted"),
        "a new request cannot replace the retained original operation: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    assert_eq!(provider.requests().len(), 0);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    endpoint.stop().await?;
    assert_eq!(
        host.stop_and_records().await?.len(),
        7,
        "no new learning row"
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_prepared_capture_cannot_cross_release_and_identical_run_recreation()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::ProcessHost::start(&server.uri()).await?;
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        1,
    )?;
    let (binding, snapshot) = host.admit_with_snapshot(1).await?;
    let repeated_start = client.run_start(snapshot.clone()).await?;
    assert!(
        repeated_start.idempotent,
        "existing idempotent start retains the original incarnation"
    );
    let independent =
        observer::Observer::new(Arc::clone(&host.signing), std::task::Poll::Ready(()));
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("incarnation-observer"),
        independent,
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let capture = host.capture_config(1, &endpoint, host.originals[1].clone(), &host.policy)?;
    let provider = response::mount_response(&server, "original-incarnation-provider").await;
    let replace = async {
        // A complete original Prepared/signature already exists. Change only
        // the actual owner instance, not any wire-level identity or revision.
        tokio::time::timeout(Duration::from_secs(10), endpoint.saved.notified()).await?;
        let original = client
            .run_status(binding.run_id.clone())
            .await?
            .ok_or("terminal run")?;
        assert_eq!(original.phase, AgentRunPhase::Succeeded);
        client
            .run_release_closed(binding.run_id.clone(), original.revision)
            .await?;
        let attached = attach(&client, snapshot.clone(), &binding).await?;
        let dispatched = client
            .run_mark_dispatched(binding.run_id.clone(), attached.revision)
            .await?;
        let recreated = client
            .run_observe_terminal(
                binding.run_id.clone(),
                dispatched.revision,
                AgentRunPhase::Succeeded,
                /*terminal_observed*/ true,
            )
            .await?;
        assert_eq!(
            recreated, original,
            "all exported run facts are exactly identical, including deadline"
        );
        endpoint.release.notify_one();
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    };
    let (result, replaced) = tokio::join!(host.worker(1, &binding, Some(&capture)), replace);
    replaced?;
    let result = result?;
    assert!(
        result.status.success(),
        "physical completion is retained: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    let value: serde_json::Value = serde_json::from_slice(&result.stdout)?;
    assert_eq!(value["output"]["terminal_observed"], true);
    assert_eq!(value["capture"]["state"], "signed_intent_stored");
    assert!(
        value["capture"]["reason"]
            .as_str()
            .ok_or("capture reason")?
            .contains("snapshot/incarnation")
    );
    assert_eq!(provider.requests().len(), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    endpoint.stop().await?;
    let reopened = host.worker(1, &binding, Some(&capture)).await?;
    assert!(reopened.status.success());
    let value: serde_json::Value = serde_json::from_slice(&reopened.stdout)?;
    assert_eq!(value["capture"]["state"], "no_receipt_observed");
    assert_eq!(
        provider.requests().len(),
        1,
        "history absence never redispatches the provider"
    );
    assert_eq!(
        host.stop_and_records().await?.len(),
        7,
        "the stale Prepared appends no Outcome"
    );
    Ok(())
}
