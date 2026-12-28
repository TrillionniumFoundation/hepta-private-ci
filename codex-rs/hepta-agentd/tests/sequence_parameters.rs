//! Actual CAS owner bytes -> numerical Reader -> committed Cell -> Agentd.
//! Signing authority, admitted source and scorer are explicit fixtures. This
//! does not qualify upstream encoder/adapter execution, V3 or default deployment.
#![cfg(test)]
#![cfg(target_os = "linux")]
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
use std::time::Duration;
use tokio::io::AsyncReadExt;
use tokio::time::timeout;

#[path = "../src/intelligence_authority_test_support.rs"]
mod authority_support;
use authority_support::authority_test_directory;
use authority_support::fixture_runner;

#[path = "../src/intelligence_product_test_fixture.rs"]
mod product_fixture;
use product_fixture::*;
#[path = "../src/intelligence_evaluation_test_fixture.rs"]
mod evaluation_fixture;
use evaluation_fixture::evidence_fixture;
#[path = "sequence_parameters/artifacts.rs"]
mod artifacts;
#[allow(dead_code)]
#[path = "../../hepta-infer-worker-host/tests/sequence_agentd/issuer.rs"]
mod issuer;
#[path = "sequence_parameters/material.rs"]
mod material;
#[allow(dead_code)]
#[path = "../../hepta-infer-worker-host/tests/sequence_agentd/support.rs"]
mod reader;
#[path = "../src/intelligence_signed_test_fixture.rs"]
mod signed;
#[path = "../src/intelligence_cell_scoring_test_fixture.rs"]
mod support;

// Same binding-consistent fixture boundary as the original Sequence/Agentd
// integration. These helpers do not authenticate a production RunStart.
fn wall_clock_ms() -> Result<u64, std::time::SystemTimeError> {
    Ok(std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_millis() as u64)
}
fn live_record(value: &Fixture) -> anyhow::Result<RunStartRecordV1> {
    let mut record = run_record(value, "agent.product");
    let admitted = admit_and_compile_objective_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
    )
    .map_err(|error| anyhow::anyhow!("original fixture objective admission: {error:?}"))?;
    let compiled = admitted
        .compile_result
        .map_err(|error| anyhow::anyhow!("original fixture objective compilation: {error:?}"))?;
    let protocol = encode_authenticated_objective_function_v1(
        &compiled,
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
        &admitted.receipt,
    )?;
    let semantic_bytes = canonical_native_objective_semantic_bytes_v1(&compiled.objective);
    anyhow::ensure!(
        protocol.native_semantic_digest() == record.snapshot.objective_digest
            && Digest32::of_bytes(&semantic_bytes) == record.snapshot.objective_digest,
        "canonical objective must retain the original Sequence fixture identity"
    );
    record.objective_semantic_bytes = semantic_bytes;
    record.objective_function_v1_digest = protocol.protocol_digest();
    record.objective_function_v1_bytes = protocol.canonical_bytes().to_vec();
    Ok(record)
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

fn original_bytes(path: &std::path::Path) -> Vec<Vec<u8>> {
    ["journal", "witness", "control", "metrics", "attempt"]
        .into_iter()
        .map(|name| std::fs::read(path.join(name)).expect("original owner file"))
        .collect()
}

fn runner(
    path: &std::path::Path,
    value: &Fixture,
    trust: ActivatedLearningTrustV1,
) -> AgentdIntelligenceProductRunnerV1 {
    let authority = path.join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    fixture_runner(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("independent evaluator fixture")
}

// These two candidate-specific materials are fixed before Reader dispatch.
// Online use only binds an already qualified fixture to the actual selection;
// it does not relabel a bundle, re-run qualification, or grant product authority.
struct SelectedFixtureEvaluator {
    qualified: [AgentdSignedEvaluationV1; 2],
    observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
}

impl AgentdSelectedEvaluationPortV1 for SelectedFixtureEvaluator {
    fn material_for_use(
        &mut self,
        binding: &AgentdEvaluationBindingV1,
        remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        assert!((1..=10_000_000).contains(&remaining_micros));
        self.observed
            .lock()
            .expect("observed use")
            .push(binding.clone());
        let mut material = self
            .qualified
            .iter()
            .find(|material| material.bundle.candidate_id == binding.selected_candidate_id)
            .expect("one of the two independently prequalified fixture candidates")
            .clone();
        let payload = intelligence_evaluation_binding_payload_v1(binding, &material.evidence)
            .expect("actual selected use binding");
        material.use_attestation.payload_digest = Digest32::of_bytes(&payload);
        material.use_attestation.signature = SigningKey::from_bytes(&[47; 32])
            .sign(&material.use_attestation.signing_bytes())
            .to_bytes();
        Ok(material)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_published_head_numbers_change_committed_features_and_agentd_consumption()
-> anyhow::Result<()> {
    let mut consumed = Vec::new();
    for (weight, expected, expected_candidate) in [
        (Q24, 10_485_760_i64, "action.read"),
        (Q24 / 2, 7_340_032_i64, "abstain"),
    ] {
        let directory = authority_test_directory().expect("Cell files");
        let expiry = wall_clock_ms().expect("source clock") + 60_000;
        let (value, trust) = signed::signed_fixture();
        let context_receipt =
            compile(value.inputs.context_request.clone()).expect("expected context");
        let legal = build_legal_candidates(value.request.legal_candidates.clone())
            .expect("expected legal set");
        let expected_binding = AgentdEvaluationBindingV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            snapshot_digest: value.request.snapshot.digest(),
            context_receipt_digest: context_receipt.context_digest,
            candidate_set_digest: legal.candidate_set_digest,
            selected_candidate_id: id(expected_candidate),
        };
        let AgentdSignedEvaluationInputV2::Action(read) = value
            .inputs
            .signed_evaluation
            .as_ref()
            .expect("original read material")
        else {
            panic!("fixture retains signed action evaluation");
        };
        let read = (**read).clone();
        assert_eq!(read.bundle.candidate_id, id("action.read"));
        let mut abstain_binding = expected_binding.clone();
        abstain_binding.selected_candidate_id = id("abstain");
        // Recover the original explicit fixture clock (principal uses now - 100),
        // preserving its trust domain and deadline; no clock is advanced here.
        let qualification_clock = read
            .bundle
            .evaluator
            .authenticated_at
            .checked_add(/*rhs*/ 100)
            .expect("original fixture qualification clock");
        let (paired_trust, abstain) = evidence_fixture(&abstain_binding, qualification_clock);
        assert_eq!(
            paired_trust.verifier().trust_digest(),
            trust.verifier().trust_digest()
        );
        let observed = Arc::new(Mutex::new(Vec::new()));
        let evaluator = Box::new(SelectedFixtureEvaluator {
            qualified: [read, abstain],
            observed: Arc::clone(&observed),
        });
        let record = live_record(&value)?;
        let case = material::Case::new(&value, expiry, weight)?;
        let prepared = case.prepared()?;
        let capture = Arc::new(Mutex::new(Vec::new()));
        let (_, listener) = issuer::endpoint(directory.path())
            .await
            .expect("real Unix issuer transport");
        let (owners, context) = case.ordinary(
            directory.path(),
            &value,
            expiry,
            /*previous*/ None,
            Arc::clone(&capture),
        )?;
        let cell = material::stage(prepared, owners);
        let server = tokio::spawn(issuer::serve_once(listener, |request| {
            Ok(serde_json::to_value(issuer::response(request)?)?)
        }));
        let result = runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                Some(evaluator),
            )
            .await;
        // Inspect actual committed output before an evaluation error can hide it.
        let checkpoints = capture.lock().expect("capture").clone();
        assert_eq!(
            checkpoints.len(),
            1,
            "weight {weight}; error {:?}",
            result.as_ref().err()
        );
        let checkpoint = &checkpoints[0];
        assert_eq!(
            checkpoint.activation_q24().expect("activation"),
            &[expected, 0, 0, 0, 0],
            "weight {weight}"
        );
        assert_eq!(
            observed.lock().expect("observed use").as_slice(),
            &[expected_binding]
        );
        timeout(Duration::from_secs(/*secs*/ 5), server)
            .await
            .expect("issuer deadline")
            .expect("task")
            .expect("exchange");
        assert_eq!(
            reader::metrics(directory.path(), &context).completed_execution_count(),
            1
        );
        let completed = result.expect("ordinary Agentd consumed actual parameter-backed Cell");
        assert_eq!(
            completed.policy().request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        let confidence = completed
            .policy()
            .request
            .candidates
            .iter()
            .find(|r| r.candidate_id == id("action.read"))
            .expect("actual action")
            .calibrated_confidence
            .raw();
        assert_eq!(confidence, (expected as u64) << 8);
        let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome() else {
            panic!("expected a prepared result for the actually selected fixture candidate");
        };
        // The literal candidate "abstain" is selected normally. It is not
        // rewritten to "action.read" or confused with the Abstained disposition.
        assert_eq!(
            prepared.envelope.decision.decision,
            AdvisoryDecisionV1::Selected {
                candidate_id: id(expected_candidate),
                propensity: ProbabilityQ32::ONE,
            }
        );
        consumed.push(confidence);
    }
    assert_eq!(consumed, vec![10_485_760_u64 << 8, 7_340_032_u64 << 8]);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn changed_current_before_ready_dispatch_keeps_original_attempt_and_cell_files()
-> anyhow::Result<()> {
    let directory = authority_test_directory().expect("Cell files");
    let expiry = wall_clock_ms().expect("source clock") + 60_000;
    let (value, trust) = signed::signed_fixture();
    let record = live_record(&value)?;
    let case = material::Case::new(&value, expiry, Q24)?;
    let prepared = case.prepared()?;
    let capture = Arc::new(Mutex::new(Vec::new()));
    let (_, listener) = issuer::endpoint(directory.path())
        .await
        .expect("listening real transport");
    let (owners, context) = case.ordinary(
        directory.path(),
        &value,
        expiry,
        /*previous*/ None,
        Arc::clone(&capture),
    )?;
    let cell = material::stage(prepared, owners);
    let before = original_bytes(directory.path());
    case.published.advance_current()?;
    assert!(
        runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                /*selected_evaluation*/ None,
            )
            .await
            .is_err()
    );
    assert_eq!(
        original_bytes(directory.path()),
        before,
        "no admission, attempt consumption or journal write"
    );
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(
        reader::metrics(directory.path(), &context).completed_execution_count(),
        0
    );
    assert!(
        timeout(Duration::from_millis(/*millis*/ 50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn changed_current_after_dispatch_preserves_ack_and_cold_replay_without_scoring()
-> anyhow::Result<()> {
    let directory = authority_test_directory().expect("Cell files");
    let expiry = wall_clock_ms().expect("original source clock") + 60_000;
    let (value, trust) = signed::signed_fixture();
    let record = live_record(&value)?;
    let case = material::Case::new(&value, expiry, Q24)?;
    let first = case.prepared()?;
    let second = case.prepared()?; // Same original accepted frontier, retained before any change.
    let capture = Arc::new(Mutex::new(Vec::new()));
    let (_, listener) = issuer::endpoint(directory.path()).await.expect("issuer");
    let (owners, context) = case.ordinary(
        directory.path(),
        &value,
        expiry,
        /*previous*/ None,
        Arc::clone(&capture),
    )?;
    let cell = material::stage(first, owners);
    let artifact_owner = Arc::clone(&case.published.artifacts);
    let server = tokio::spawn(issuer::serve_once(listener, move |request| {
        artifacts::advance_owner_current(&artifact_owner)?;
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    assert!(
        runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                /*selected_evaluation*/ None,
            )
            .await
            .is_err()
    );
    timeout(Duration::from_secs(/*secs*/ 5), server)
        .await
        .expect("issuer deadline")
        .expect("task")
        .expect("exchange");
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(
        reader::metrics(directory.path(), &context).completed_execution_count(),
        1
    );
    let before = original_bytes(directory.path());
    let (value, trust) = signed::signed_fixture();
    std::fs::remove_file(directory.path().join("feature.sock")).expect("old socket");
    let (_, listener) = issuer::endpoint(directory.path())
        .await
        .expect("cold listener");
    let (owners, _) = case.ordinary(
        directory.path(),
        &value,
        expiry,
        Some(&context),
        Arc::clone(&capture),
    )?;
    assert!(
        owners
            .run
            .snapshot(&case.scope)
            .expect("real current state")
            .checkpoint
            .is_some(),
        "actual commit remains durable"
    );
    let cell = material::stage(second, owners);
    assert!(
        runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                /*selected_evaluation*/ None,
            )
            .await
            .is_err()
    );
    assert_eq!(original_bytes(directory.path()), before);
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(
        reader::metrics(directory.path(), &context).completed_execution_count(),
        1
    );
    assert!(
        timeout(Duration::from_millis(/*millis*/ 50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn pending_original_attempt_survives_current_change_without_reacquisition()
-> anyhow::Result<()> {
    let directory = authority_test_directory().expect("Cell files");
    let expiry = wall_clock_ms().expect("original source clock") + 60_000;
    let (value, trust) = signed::signed_fixture();
    let record = live_record(&value)?;
    let case = material::Case::new(&value, expiry, Q24)?;
    let first = case.prepared()?;
    let second = case.prepared()?;
    let capture = Arc::new(Mutex::new(Vec::new()));
    let (_, listener) = issuer::endpoint(directory.path()).await.expect("issuer");
    let (owners, context) = case.ordinary(
        directory.path(),
        &value,
        expiry,
        /*previous*/ None,
        Arc::clone(&capture),
    )?;
    let cell = material::stage(first, owners);
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.expect("original issuer contact");
        let length = stream.read_u32().await.expect("length") as usize;
        assert!((1..=16_384).contains(&length));
        let mut bytes = vec![0; length];
        stream.read_exact(&mut bytes).await.expect("actual request");
        let request: codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantRequestV2 =
            serde_json::from_slice(&bytes).expect("request");
        request.validate().expect("original admitted proposal");
        // Deliberately lose the issuer outcome, before numerical execution.
    });
    assert!(
        runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                /*selected_evaluation*/ None,
            )
            .await
            .is_err()
    );
    timeout(Duration::from_secs(/*secs*/ 5), server)
        .await
        .expect("issuer deadline")
        .expect("task");
    let before = original_bytes(directory.path());
    assert_eq!(before[4].len(), 40, "original sticky attempt fence");
    case.published.advance_current()?;
    let (value, trust) = signed::signed_fixture();
    std::fs::remove_file(directory.path().join("feature.sock")).expect("old socket");
    let (_, listener) = issuer::endpoint(directory.path())
        .await
        .expect("cold listener");
    let (owners, _) = case.ordinary(
        directory.path(),
        &value,
        expiry,
        Some(&context),
        Arc::clone(&capture),
    )?;
    let cell = material::stage(second, owners);
    assert!(
        runner(directory.path(), &value, trust)
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                /*selected_evaluation*/ None,
            )
            .await
            .is_err()
    );
    assert_eq!(original_bytes(directory.path()), before);
    assert_eq!(
        reader::metrics(directory.path(), &context).completed_execution_count(),
        0
    );
    assert!(capture.lock().expect("capture").is_empty());
    assert!(
        timeout(Duration::from_millis(/*millis*/ 50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[test]
fn owner_identity_composition_actual_weights_and_busy_refresh_are_checked() -> anyhow::Result<()> {
    let (value, _) = signed::signed_fixture();
    let case = material::Case::new(&value, wall_clock_ms().expect("clock") + 60_000, Q24)?;
    let mut wrong = case.selection();
    wrong.scope.run_id = id("another-run");
    assert!(matches!(
        case.load_selection(wrong)?,
        Err(AgentdCellParameterErrorV1::Binding)
    ));
    let mut wrong = case.selection();
    wrong.definition.runtime.weights_digest = digest("unread substitute identity");
    let loaded = case
        .load_selection(wrong)?
        .expect("data identity before actual decoder comparison");
    assert!(matches!(
        case.bind(loaded),
        Err(codex_hepta_infer_worker_host::SequenceParameterErrorV1::Binding)
    ));
    let mut wrong = case.selection();
    wrong.compatibility.components.composition = digest("different layout");
    wrong.definition.bundle_digest = wrong
        .compatibility
        .digest()
        .expect("different complete host selection");
    assert!(matches!(
        case.bind(case.load_selection(wrong)?.expect("sealed data")),
        Err(codex_hepta_infer_worker_host::SequenceParameterErrorV1::Binding)
    ));
    let mut loaded = case.loaded()?;
    let held = case.parameters.lock().expect("original owner busy");
    assert!(matches!(
        loaded.require_current(),
        Err(AgentdCellParameterErrorV1::Busy)
    ));
    drop(held);
    assert!(matches!(
        loaded.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    Ok(())
}
