#![cfg(unix)]
//! Real Native/Replay/current-artifact/Cell-owner integration. The response
//! provider, initial weights, byte-mean backend and keys are explicit fixtures;
//! this is interface qualification, never model quality or ordinary deployment.
use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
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
#[allow(dead_code)]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[allow(dead_code)]
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[allow(dead_code)]
#[path = "support/native_cell_artifact_fixture.rs"]
mod artifact_support;
#[path = "support/native_cell_owner_fixture.rs"]
mod state_support;
#[path = "support/native_cell_observation_checks.rs"]
mod checks;
#[path = "support/native_cell_source_window.rs"]
mod window_support;

use artifact_support::{NativeCellArtifacts, seconds};
use checks::{EncoderLog, RecordingByteMean};
use state_support::{NativeCellState, PARAMETER_SCOPE};

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_replay_reaches_current_head_and_writable_cell_update_owner() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture(ObjectiveGate::Strict)).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_native_replay_dual_objective_reaches_same_current_and_writable_owners() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture(ObjectiveGate::Dual)).await
}

#[derive(Clone, Copy)]
enum ObjectiveGate { Strict, Dual }

async fn run_fixture(mode: ObjectiveGate) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut driver_host = host::DriverHost::start(&server.uri()).await?;
    let root = driver_host.root.path().canonicalize()?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        driver_host.identity.agent_id.clone(), driver_host.identity.spawn_generation, "mock-model".into(),
        NativeTurnCaptureCapacityV1 { maximum_records: 2, maximum_payload_bytes: 1024 * 1024 },
    )?);
    let (authorizer, issuer) = effect::start(&root.join("cell-effect"),
        driver_host.identity.agent_id.to_string(), 2).await?;
    driver_host.driver = driver_host.driver.with_turn_start_authorizer(Arc::new(authorizer))
        .with_observation_owner(Arc::clone(&capture))?;
    let mut control = DurableInferenceControl::open(root.join("cell-native.journal"), 8)?;
    let store = CognitiveStore::open(&driver_host.identity.layout).await?;
    let source_owner = CognitiveAccess::agent_private(driver_host.identity.agent_id.clone());
    let consumer = FederationConsumerAccess::new(
        AgentId::parse("00000000-0000-4000-8000-000000000031")?,
        workspace_binding_digest(&root.join("source-workspace")),
    );
    let captured = capture_run(&driver_host, &mut control, &capture, &server,
        "native-cell.actual", "Return left.").await?;
    let saved = captured.save_for_replay(&store, &source_owner, seconds()?).await?;
    let (replay, granted) = checks::grant(&saved, &store, &consumer, PARAMETER_SCOPE,
        seconds()? + 3600).await?;
    let mut artifacts = NativeCellArtifacts::new()?;
    let mut state = NativeCellState::new(&artifacts, &consumer)?;
    let original_registry_len = artifacts.artifacts.registry().records().len();
    let original_state = state.owner.snapshot(&state.scope)?;
    let mut update_host = match mode {
        ObjectiveGate::Strict => artifacts.strict_host(state.config(&consumer))?,
        ObjectiveGate::Dual => artifacts.dual_host(state.config(&consumer))?,
    };
    let contract = update_host.current_contract()?;
    let cell = state.scope.cell_id.clone();

    checks::pre_encoder_rejections(&root, &replay, &store, &control, &consumer, &contract, &cell).await?;
    checks::post_encoder_failures(&replay, &store, &control, &consumer, &contract, &cell).await?;
    let profile = checks::profile(&consumer, PARAMETER_SCOPE)?;
    let log = EncoderLog::default();
    let mut encoder = SharedEncoderOwnerV1::new(contract.encoder_digest, contract.generation,
        RecordingByteMean { log: log.clone(), reject: false })?;
    let observed = replay.observe_cell_head(&store, &control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await?;
    let actual_input: Vec<i64> = captured.request_payload().iter().map(|byte| i64::from(*byte) << 16).collect();
    {
        let requests = log.requests.lock().map_err(|_| "encoder test log poisoned")?;
        std::assert_eq!(requests.len(), 1);
        std::assert_eq!(requests[0].request_id.as_str(), "native-cell.actual");
        std::assert_eq!(requests[0].input_features_q24, actual_input);
        std::assert_eq!(requests[0].input_digest, canonical_shared_encoder_input_digest_v1(&actual_input));
        std::assert_eq!(observed.features().input_digest(), requests[0].input_digest);
        std::assert_eq!(observed.features().generation(), contract.generation);
    }
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);
    std::assert_eq!(observed.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(observed.source_bytes(), saved.memory().content.len() as u64);
    std::assert_eq!(observed.trajectories().provenance()[0].action_id, cell_support::id("left"));
    let request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
    let proposal = observed.propose(&store, &mut update_host, &state.definition, &state.owner, &request).await?;
    let prepared = proposal.prepared().ok_or("real update did not retain a candidate")?;
    std::assert_eq!(prepared.request(), &request);
    std::assert_eq!(prepared.candidate().head().generation(), request.candidate_generation);
    std::assert_eq!(proposal.update_cost().ok_or("missing solver cost")?.solver_invocations, 1);
    std::assert_eq!(proposal.update_cost().ok_or("missing solver cost")?.objective_checks, 1);
    let strict_change = prepared.q24_objective_change().ok_or("strict host omitted objective check")?;
    assert!(strict_change.is_strict_decrease());
    std::assert_eq!(strict_change.statistics_digest(), observed.trajectories().statistics().digest()?);
    std::assert_eq!(strict_change.source_head_digest(), prepared.candidate().declaration().source_head_digest);
    std::assert_eq!(strict_change.candidate_head_digest(), prepared.candidate().head().head_digest());
    std::assert_eq!(strict_change.authority(), AuthorityPosture::DENY_ALL);
    let cost = proposal.update_cost().ok_or("missing objective work")?;
    match mode {
        ObjectiveGate::Strict => assert!(cost.runtime_objective.is_none()),
        ObjectiveGate::Dual => {
            let runtime = cost.runtime_objective.as_ref().ok_or("dual check missing")?;
            std::assert_eq!((runtime.checks(), runtime.rows_started(), runtime.rows_completed(), runtime.head_evaluations()), (1, 1, 1, 2));
            let change = runtime.result().as_ref().map_err(Clone::clone)?;
            assert!(change.is_strict_decrease());
            assert!(change.candidate_data_loss_q48() < change.source_data_loss_q48());
            std::assert_eq!(change.dataset_digest(), observed.trajectories().digest());
            std::assert_eq!(change.source_head_digest(), strict_change.source_head_digest());
            std::assert_eq!(change.candidate_head_digest(), prepared.candidate().head().head_digest());
            std::assert_eq!(runtime.retained_rows_bytes(), observed.trajectories().retained_rows_bytes());
            assert!(cost.elapsed_micros >= runtime.elapsed_micros());
            std::assert_eq!(prepared.runtime_objective_change(), Some(change));
        }
    }
    std::assert_eq!(proposal.publication_source().dataset_digest, observed.trajectories().digest());
    std::assert_eq!(proposal.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(state.owner.snapshot(&state.scope)?, original_state);

    // Same exact candidate can be read again, but all real owner checks still run.
    let retry = observed.propose(&store, &mut update_host, &state.definition, &state.owner, &request).await?;
    std::assert_eq!(retry.prepared(), proposal.prepared());
    std::assert_eq!(retry.update_cost().ok_or("missing retry cost")?.solver_invocations, 0);
    std::assert_eq!(retry.update_cost().ok_or("missing retry cost")?.objective_checks, 0);
    std::assert_eq!(retry.prepared().and_then(PreparedCellHeadUpdateV1::q24_objective_change), Some(strict_change));
    assert!(retry.update_cost().ok_or("missing retry cost")?.replayed_receipt);
    if let ObjectiveGate::Dual = mode {
        let reused = retry.update_cost().and_then(|cost| cost.runtime_objective.as_ref()).ok_or("dual replay missing")?;
        std::assert_eq!((reused.checks(), reused.rows_started(), reused.rows_completed(), reused.head_evaluations(), reused.elapsed_micros()), (0, 0, 0, 0, 0));
        std::assert_eq!(reused.result(), cost.runtime_objective.as_ref().ok_or("original dual check")?.result());
    }
    let mut altered = request.clone();
    altered.dataset_bytes += 1;
    assert!(observed.propose(&store, &mut update_host, &state.definition, &state.owner, &altered).await.is_err());
    let mut changed_same_id = request.clone();
    changed_same_id.budget.maximum_elapsed_micros += 1;
    assert!(observed.propose(&store, &mut update_host, &state.definition, &state.owner, &changed_same_id).await.is_err());
    // Real frontier changes cannot be bypassed by a retained candidate receipt.
    state.owner.reset_at_frontier(&state.scope, cell_support::digest("fixture:changed-frontier"), 2)?;
    let stale = match observed.propose(&store, &mut update_host, &state.definition, &state.owner, &request).await {
        Err(error) => error,
        Ok(_) => return Err("retained candidate bypassed actual Cell owner frontier".into()),
    };
    std::assert_eq!(stale.update_cost().ok_or("missing rejected-replay cost")?.solver_invocations, 0);
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);

    // The complete original request bound is real; no hidden slicing makes it fit.
    let large = capture_run(&driver_host, &mut control, &capture, &server,
        "native-cell.large", &"x".repeat(5000)).await?;
    assert!(large.request_payload().len() > 4096);
    let large_saved = large.save_for_replay(&store, &source_owner, seconds()?).await?;
    let (large_replay, _) = checks::grant(&large_saved, &store, &consumer, PARAMETER_SCOPE,
        seconds()? + 3600).await?;
    assert!(large_replay.observe_cell_head(&store, &control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await.is_err());
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);

    let expiry_scope = "native-cell.expiry.fixture";
    let expiry = seconds()? + 1;
    let (expiring, _) = checks::grant(&saved, &store, &consumer, expiry_scope, expiry).await?;
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while seconds()? < expiry { tokio::time::sleep(std::time::Duration::from_millis(10)).await; }
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    }).await??;
    assert!(expiring.observe_cell_head(&store, &control, &checks::profile(&consumer, expiry_scope)?,
        &mut encoder, NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await.is_err());
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);

    store.revoke_shared_experience(&source_owner, &granted).await?;
    assert!(proposal.revalidate_source(&store).await.is_err());
    assert!(observed.revalidate_source(&store).await.is_err());
    assert!(observed.propose(&store, &mut update_host, &state.definition, &state.owner, &request).await.is_err());
    assert!(replay.observe_cell_head(&store, &control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await.is_err());
    std::assert_eq!(log.calls.load(Ordering::SeqCst), 1);
    drop(update_host);
    window_support::expiry_after_snapshot(&saved, &store, &consumer, &control, &mut artifacts, &mut state).await?;
    std::assert_eq!(artifacts.artifacts.registry().records().len(), original_registry_len);
    std::assert_eq!(server.received_requests().await.unwrap_or_default().iter()
        .filter(|request| request.url.path().ends_with("/responses")).count(), 2);
    store.close().await;
    driver_host.shutdown().await;
    issuer.abort();
    let _ = issuer.await;
    Ok(())
}

async fn capture_run(
    host: &host::DriverHost,
    control: &mut DurableInferenceControl,
    capture: &NativeTurnObservationOwnerV1,
    server: &wiremock::MockServer,
    request_id: &str,
    prompt: &str,
) -> TestResult<NativeObservedTurnV1> {
    let response = responses::mount_sse_once(server, responses::sse(vec![
        responses::ev_response_created(request_id), responses::ev_message_item_added(request_id, ""),
        responses::ev_output_text_delta("left"), responses::ev_assistant_message(request_id, "left"),
        responses::ev_completed(request_id),
    ])).await;
    let output = host.driver.run(control,
        NativeAdmission { request_id: request_id.into(), maximum_in_flight: 1 },
        prompt.into(), None, &CancellationToken::new()).await?;
    assert!(output.succeeded(), "{output:?}");
    std::assert_eq!(output.output, "left");
    std::assert_eq!(response.requests().len(), 1);
    let captured = capture.get(request_id)?.ok_or("missing actual live observation")?;
    std::assert_eq!(serde_json::from_slice::<NativeRunOutput>(captured.output_payload())?, output);
    std::assert_eq!(control.native_record(request_id).ok_or("actual settled record")?.observation.as_ref(), Some(&output));
    Ok(captured)
}
