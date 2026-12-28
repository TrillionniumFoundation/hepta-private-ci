#![cfg(test)]
#![cfg(unix)]
//! Real signed ObjectiveStart -> product writer -> retained original -> native driver.
//! Local independently signed fixtures do not establish live production qualification.
use codex_hepta_agentd::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeLearningCaptureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTerminalLearningV1;
use codex_hepta_learning_ledger::LedgerEvent;
use core_test_support::responses;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_driver_host.rs"]
pub mod host;
#[path = "support/native_capture_observer.rs"]
pub mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
pub mod owners;
#[path = "support/native_capture_durable_response.rs"]
pub mod response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_canonical_objective_reaches_the_same_owner_and_actual_native_consumer()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "canonical-native").await;
    let host = host::DriverHost::start_canonical(&server.uri()).await?;
    let admission = host
        .objective_admission
        .as_ref()
        .ok_or("missing actual ObjectiveStart admission")?;
    assert_eq!(admission.run_id, host.original.decision.episode_id.as_str());
    assert_eq!(
        admission.objective_digest,
        host.original.decision.objective_digest.to_string()
    );
    assert_eq!(admission.disposition, "canonical_ready");
    assert!(!admission.idempotent);
    let before = host.records().await?;
    assert_eq!(
        before.len(),
        1,
        "only canonical product commit creates the Decision"
    );
    let SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(Some(original)) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision {
            episode_id: host.original.decision.episode_id.clone(),
        })
        .await?
    else {
        return Err("same owner lost canonical original".into());
    };
    assert_eq!(*original, host.original);
    assert_eq!(
        host.records().await?,
        before,
        "original lookup never appends"
    );

    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let missing = NativeTerminalLearningV1::from_owner(
        host.handle.clone(),
        host.policy.clone(),
        owners::id("missing.canonical.episode")?,
        observer.clone(),
        Duration::from_secs(/*secs*/ 5),
        &CancellationToken::new(),
    )
    .await;
    assert!(
        missing.is_err(),
        "missing original cannot configure fresh learning"
    );
    assert!(physical.requests().is_empty());
    assert_eq!(observer.calls.load(Ordering::SeqCst), 0);
    assert_eq!(host.records().await?, before);

    let learning = host
        .learning(Arc::clone(&observer), Duration::from_secs(/*secs*/ 5))
        .await?;
    let mut control = DurableInferenceControl::open(
        host.root.path().join("canonical-native.journal"),
        /*capacity*/ 8,
    )?;
    let result = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.capture,
        NativeLearningCaptureV1::Acknowledged(_)
    ));
    let after = host.records().await?;
    assert_eq!(after.len(), 2);
    assert_eq!(after[0], before[0]);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &after[1].event else {
        return Err("actual native consumer did not append its independent Outcome".into());
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(physical.requests().len(), 1);
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        host.identity.spawn_generation,
    )?;
    let run = client
        .run_status(admission.run_id.clone())
        .await?
        .ok_or("canonical run disappeared")?;
    assert_eq!(run.phase, AgentRunPhase::Succeeded);
    host.shutdown().await;
    Ok(())
}
