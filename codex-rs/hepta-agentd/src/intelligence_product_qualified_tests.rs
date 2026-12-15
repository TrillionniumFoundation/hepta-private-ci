use super::*;
use crate::intelligence_product::evaluation_tests::product::product_fixture;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;

fn qualified_fixture() -> (Fixture, ActivatedLearningTrustV1, AgentdProductEvaluationV1) {
    let (mut value, _) = signed::signed_fixture();
    value.inputs.signed_evaluation = None;
    let context = compile(value.inputs.context_request.clone()).unwrap();
    let legal = build_legal_candidates(value.request.legal_candidates.clone()).unwrap();
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let (trust, product) = product_fixture(&binding, wall_clock_ms().unwrap());
    (value, trust, product)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn sealed_product_receipt_completes_existing_owner_preparation_without_granting_authority() {
    let (value, trust, product) = qualified_fixture();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .unwrap()
        .with_evaluation_trust(trust)
        .unwrap();
    let coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_product_qualified_for_composition(
            coordinator.composition(),
            value.request,
            value.inputs,
            product,
        )
        .await
        .unwrap();
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("expected sealed product qualification to reach advisory Ready");
    };
    assert_eq!(
        (
            prepared.envelope.evaluation_receipt_digest.is_zero(),
            prepared.envelope.authority,
        ),
        (false, AuthorityPosture::DENY_ALL),
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn sealed_product_receipt_requires_separately_activated_host_trust() {
    let (value, _, product) = qualified_fixture();
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier()).unwrap();
    let coordinator = product_test_coordinator();
    assert!(matches!(
        runner
            .prepare_product_qualified_for_composition(
                coordinator.composition(),
                value.request,
                value.inputs,
                product,
            )
            .await,
        Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier)
    ));
}
