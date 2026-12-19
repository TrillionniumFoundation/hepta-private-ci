use super::*;

fn original_numerics(
    inputs: &AgentdIntelligenceOwnerInputsV1,
) -> (NduEvaluationReceiptV2, SparseCheckpoint, SparseSignalReceipt) {
    let utility = evaluate_candidates_with_policy(
        inputs.utility_contributions.clone(),
        inputs.utility_profile.clone(),
        inputs.utility_scalarization.clone(),
        inputs.utility_policy.clone(),
    )
    .expect("original NDU calculation");
    let (checkpoint, signal) = sparse_tick(
        &inputs.neural_config,
        &inputs.neural_tick,
        inputs.neural_previous.as_ref(),
    )
    .expect("original pure sparse calculation");
    (utility, checkpoint, signal)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_numeric_facts_do_not_admit_a_run() {
    let (value, trust) = signed::signed_fixture();
    let run_id = value.request.run_id.to_string();
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let before = std::fs::read(&path).expect("original authority");
    let runner = AgentdIntelligenceProductRunnerV1::new(path.clone(), authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root evaluator trust");
    let coordinator = product_test_coordinator();
    let outcome = runner
        .prepare(&coordinator, value.request, value.inputs)
        .await
        .expect("pure preparation");
    assert!(matches!(outcome, AgentdIntelligenceProductOutcomeV1::Ready(_)));
    assert_eq!(
        (coordinator.run(&run_id), coordinator.active_run_count(), coordinator.unresolved_run_count()),
        (None, 0, 0),
    );
    assert_eq!(std::fs::read(&path).expect("unchanged authority"), before);
    assert_eq!(std::fs::read_dir(directory.path()).expect("directory contents").count(), 1);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn admitted_result_retains_original_utility_checkpoint_and_calibration_requirement() {
    let (value, trust) = signed::signed_fixture();
    let expected = original_numerics(&value.inputs);
    let run_id = value.request.run_id.clone();
    let snapshot = value.request.snapshot.digest();
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root evaluator trust");
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await
        .expect("original preparation and admission");
    let facts = outcome.prepared_numerics().expect("admitted numerical facts");
    assert_eq!(
        (facts.utility_receipt(), facts.neural_checkpoint(), facts.neural_receipt()),
        (&expected.0, &expected.1, &expected.2),
    );
    assert_eq!((facts.run_id(), facts.snapshot_digest()), (&run_id, snapshot));
    assert!(facts.neural_receipt().requires_calibration);
    assert!(!facts.neural_receipt().authority.grants_any());
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { prepared, run_receipt } = &outcome else {
        panic!("signed existing fixture must reach admission");
    };
    assert_eq!(facts.envelope_digest(), prepared.envelope.envelope_digest);
    assert_eq!(
        (facts.utility_receipt().evaluation_digest_v2, facts.neural_checkpoint().digest()),
        (prepared.envelope.utility_receipt_digest, prepared.envelope.neural_receipt_digest),
    );
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert_eq!(coordinator.unresolved_run_count(), 0);
    let mut detached = facts.utility_receipt().clone();
    detached.base.evaluated_candidates.clear();
    assert_eq!(facts.utility_receipt(), &expected.0);
    assert_eq!(outcome.clone().prepared_numerics(), Some(facts));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mismatched_numeric_predecessor_still_fails_before_admission() {
    let (mut value, trust) = signed::signed_fixture();
    value.inputs.neural_tick.ndu_digest = digest("a different utility evaluation");
    let run_id = value.request.run_id.to_string();
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root evaluator trust");
    let mut coordinator = product_test_coordinator();
    let error = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await
        .expect_err("different numerical predecessor");
    assert!(matches!(
        error,
        AgentdIntelligenceProductError::Canonical(CanonicalIntelligenceError::PortFailure {
            stage: CanonicalStageV1::NeuralSignalCollected,
            ..
        })
    ));
    assert_eq!((coordinator.run(&run_id), coordinator.active_run_count()), (None, 0));
}
