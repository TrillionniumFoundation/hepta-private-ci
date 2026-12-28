//! Actual Reader -> durable Cell -> ordinary Agentd continuation. Sources,
//! admission, clock, issuer and scorer are explicit fixtures. V3 product
//! qualification/default provider deployment are not asserted here.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_context_compiler::*;
use codex_hepta_intelligence::*;
use codex_hepta_intelligence_eval::*;
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_ndu::*;
use codex_hepta_neuron::*;
use codex_hepta_objective::*;
use codex_hepta_prompt_optimizer::*;
use codex_hepta_types::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::sync::Arc;
use std::sync::Mutex;
#[path = "../../hepta-agentd/src/intelligence_authority_test_support.rs"]
mod authority_support;
use authority_support::authority_test_directory;
use authority_support::fixture_runner;
#[path = "../../hepta-agentd/src/intelligence_product_test_fixture.rs"]
mod product_fixture;
use product_fixture::*;
#[path = "../../hepta-agentd/src/intelligence_evaluation_test_fixture.rs"]
mod evaluation_fixture;
#[path = "../../hepta-agentd/src/intelligence_cell_scoring_test_fixture.rs"]
mod support;
use evaluation_fixture::evidence_fixture;
#[path = "../../hepta-agentd/src/intelligence_signed_test_fixture.rs"]
mod signed;
use codex_hepta_infer_worker_host::AgentdSequenceCellStageV1;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantRequestV2;
use std::time::Duration;
use tokio::io::AsyncReadExt;
use tokio::time::timeout;

#[path = "sequence_agentd/issuer.rs"]
mod issuer;
#[path = "sequence_agentd/support.rs"]
mod reader;

fn original_bytes(path: &std::path::Path) -> Vec<Vec<u8>> {
    ["journal", "witness", "control", "metrics", "attempt"]
        .into_iter()
        .map(|name| std::fs::read(path.join(name)).expect("original file"))
        .collect()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_reader_output_is_consumed_and_cold_replay_has_no_second_execution() {
    let directory = authority_test_directory().expect("directory");
    let expiry = wall_clock_ms().expect("clock") + 60_000;
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut previous_context = None;
    let mut previous_policy = None;
    let mut previous_bytes = None;
    let record = live_record(&fixture());
    for attempt in 0..2 {
        let (value, trust) = signed::signed_fixture();
        let original = value.inputs.intuition_request.clone();
        let authority = directory.path().join("authority.json");
        write_authority_file(
            &authority,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = fixture_runner(authority, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("independent evaluator fixture");
        if attempt == 1 {
            std::fs::remove_file(directory.path().join("feature.sock")).expect("old socket");
        }
        let (_, listener) = issuer::endpoint(directory.path())
            .await
            .expect("issuer endpoint");
        let (owners, context) = reader::owners(
            directory.path(),
            &value,
            expiry,
            previous_context.as_ref(),
            Arc::clone(&capture),
        );
        let mut cell = AgentdSequenceCellStageV1::new(owners).expect("owned Reader stage");
        if attempt == 0 {
            let before = original_bytes(directory.path());
            assert!(matches!(
                cell.complete(&neural_input(&value), original.clone()),
                Err(CanonicalPortFailureV1 {
                    class: CanonicalPortFailureClassV1::Rejected,
                    ..
                })
            ));
            assert_eq!(
                original_bytes(directory.path()),
                before,
                "unmanaged call admitted no work"
            );
        }
        let mut cold_listener = Some(listener);
        let server = if attempt == 0 {
            Some(tokio::spawn(issuer::serve_once(
                cold_listener.take().expect("first listener"),
                |request| Ok(serde_json::to_value(issuer::response(request)?)?),
            )))
        } else {
            // Keep the real socket live: silence proves no attempted reacquisition.
            None
        };
        let completed = runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                None,
            )
            .await
            .expect("real Cell consumer");
        assert!(matches!(
            completed.outcome(),
            AgentdIntelligenceProductOutcomeV1::Ready(_)
        ));
        let checkpoint = capture
            .lock()
            .expect("capture")
            .last()
            .expect("actual score")
            .clone();
        assert_eq!(
            checkpoint.activation_q24().expect("activation"),
            &[10_485_760, 0, 0, 0, 0]
        );
        assert_eq!(
            completed.policy().request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        assert_eq!(
            completed
                .policy()
                .request
                .candidates
                .iter()
                .find(|row| row.candidate_id == id("action.read"))
                .expect("actual action")
                .calibrated_confidence
                .raw(),
            10_485_760_u64 << 8
        );
        assert_ne!(completed.policy().request, original);
        let current = (
            completed.policy().request.clone(),
            completed.policy().product.scoring.feature_snapshot_digest,
            checkpoint,
        );
        if let Some(previous) = previous_policy {
            assert_eq!(current, previous);
            assert_eq!(
                original_bytes(directory.path()),
                previous_bytes.expect("first files")
            );
        }
        if let Some(server) = server {
            timeout(Duration::from_secs(5), server)
                .await
                .expect("issuer exchange deadline")
                .expect("issuer task")
                .expect("actual issuer exchange");
        }
        if let Some(listener) = cold_listener {
            assert!(
                timeout(Duration::from_millis(50), listener.accept())
                    .await
                    .is_err()
            );
        }
        assert_eq!(
            reader::metrics(directory.path(), &context).completed_execution_count(),
            1
        );
        previous_context = Some(context);
        previous_policy = Some(current);
        previous_bytes = Some(original_bytes(directory.path()));
    }
    assert_eq!(capture.lock().expect("captures").len(), 2);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn uncertain_original_attempt_remains_pending_on_cold_consumer_retry() {
    let directory = authority_test_directory().expect("directory");
    let expiry = wall_clock_ms().expect("clock") + 60_000;
    let capture = Arc::new(Mutex::new(Vec::new()));
    let value = fixture();
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        fixture_runner(authority, authority_verifier()).expect("runner");
    let record = live_record(&value);
    let (_, listener) = issuer::endpoint(directory.path()).await.expect("endpoint");
    let (owners, context) =
        reader::owners(directory.path(), &value, expiry, None, Arc::clone(&capture));
    let cell = AgentdSequenceCellStageV1::new(owners).expect("stage");
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.expect("original issuer contact");
        let length = stream.read_u32().await.expect("length") as usize;
        assert!((1..=16384).contains(&length));
        let mut bytes = vec![0; length];
        stream.read_exact(&mut bytes).await.expect("request");
        let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes).expect("request");
        request.validate().expect("real request");
        // Deliberate lost issuer outcome, before any numerical execution.
    });
    assert!(
        runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                None
            )
            .await
            .is_err()
    );
    timeout(Duration::from_secs(5), server)
        .await
        .expect("original issuer contact deadline")
        .expect("server");
    assert_eq!(
        reader::metrics(directory.path(), &context).completed_execution_count(),
        0
    );
    let before = original_bytes(directory.path());
    assert_eq!(before[4].len(), 40, "original sticky attempt fence");
    std::fs::remove_file(directory.path().join("feature.sock")).expect("old socket");
    let (_, listener) = issuer::endpoint(directory.path())
        .await
        .expect("live cold endpoint");
    let value = fixture();
    let (owners, _) = reader::owners(
        directory.path(),
        &value,
        expiry,
        Some(&context),
        Arc::clone(&capture),
    );
    let cell = AgentdSequenceCellStageV1::new(owners).expect("same owners reopened");
    assert!(
        runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                None
            )
            .await
            .is_err()
    );
    assert!(
        timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(directory.path()), before);
    assert!(
        capture.lock().expect("capture").is_empty(),
        "unknown result never scored"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn substituted_source_context_or_definition_is_rejected_before_owner_execution() {
    let capture = Arc::new(Mutex::new(Vec::new()));
    for mutation in 0..3 {
        let directory = authority_test_directory().expect("directory");
        let value = fixture();
        let (_, listener) = issuer::endpoint(directory.path()).await.expect("endpoint");
        let (mut owners, _) = reader::owners(
            directory.path(),
            &value,
            wall_clock_ms().expect("clock") + 60_000,
            None,
            Arc::clone(&capture),
        );
        let before = original_bytes(directory.path());
        match mutation {
            0 => owners.context.scope_digest = digest("substituted context"),
            1 => owners.step.observation[0] ^= 1,
            _ => owners.definition.runtime.weights_digest = digest("substituted definition"),
        }
        assert!(AgentdSequenceCellStageV1::new(owners).is_err());
        assert!(
            timeout(Duration::from_millis(10), listener.accept())
                .await
                .is_err()
        );
        assert_eq!(original_bytes(directory.path()), before);
    }
    assert!(capture.lock().expect("capture").is_empty());
}

fn wall_clock_ms() -> Result<u64, std::time::SystemTimeError> {
    Ok(std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_millis() as u64)
}
fn live_record(value: &Fixture) -> RunStartRecordV1 {
    run_record(value, "agent.product")
}
fn neural_input(value: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: value.request.snapshot.objective_digest(),
        candidate_set_digest: build_legal_candidates(value.request.legal_candidates.clone())
            .expect("legal")
            .candidate_set_digest,
        predecessor_digest: value.inputs.neural_tick.ndu_digest,
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::NeuralSignalCollected,
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn public_prepare_rejects_mismatched_record_scope_profile_and_expiry_without_dispatch() {
    for mutation in 0..6 {
        let value = fixture();
        let mut record = live_record(&value);
        let directory = authority_test_directory().expect("directory");
        let path = directory.path().join("authority.json");
        write_authority_file(
            &path,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner =
            fixture_runner(path, authority_verifier()).expect("runner");
        let (_, listener) = issuer::endpoint(directory.path()).await.expect("endpoint");
        let (owners, _) = reader::owners(
            directory.path(),
            &value,
            wall_clock_ms().expect("clock") + 60_000,
            None,
            Arc::new(Mutex::new(Vec::new())),
        );
        let cell = AgentdSequenceCellStageV1::new(owners).expect("stage");
        let mut scope = cell.scope().clone();
        let before = original_bytes(directory.path());
        match mutation {
            0 => record.snapshot.run_id = id("other.run"),
            1 => record.snapshot.objective_digest = digest("other objective"),
            2 => record.authentication.scope_digest = digest("other agent"),
            3 => record.admission.profile_digest = digest("other principal profile"),
            4 => scope.principal_digest = digest("other principal"),
            _ => record.authentication.expires_at_ms = 1,
        }
        assert!(
            runner
                .prepare_cell_for_run_start(
                    &record,
                    value.request,
                    value.inputs,
                    scope,
                    Box::new(cell),
                    None
                )
                .await
                .is_err()
        );
        assert!(
            timeout(Duration::from_millis(10), listener.accept())
                .await
                .is_err()
        );
        assert_eq!(original_bytes(directory.path()), before);
    }
}
