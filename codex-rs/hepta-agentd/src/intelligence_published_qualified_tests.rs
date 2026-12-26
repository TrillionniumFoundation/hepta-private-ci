use super::*;
use crate::intelligence_product::evaluation_tests::product::product_fixture;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use pretty_assertions::assert_eq;

pub(super) fn qualified_fixture(
    mut value: Fixture,
    body_generation: Generation,
) -> (Fixture, ActivatedLearningTrustV1, AgentdProductEvaluationV1) {
    value.inputs.signed_evaluation = None;
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation,
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })
    .unwrap();
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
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

#[cfg(unix)]
pub(crate) fn objective_start_fixture(
    directory: &std::path::Path,
    body_generation: Generation,
) -> (
    AgentdIntelligenceProductRunnerV1,
    crate::AgentdProductQualifiedInvocationV1,
) {
    // Preserve the existing frozen source-admission clock. A long-lived test
    // objective remains within its deadline at the live daemon admission clock;
    // the actual owner worker still has the original bounded 70-second budget.
    let mut envelope = objective_envelope();
    envelope.deadline = Some("2099-01-01T00:00:00Z".to_string());
    envelope.intent_digest = canonical_objective_intent_digest_v1(&envelope).unwrap();
    let (value, _) = signed::signed_fixture_from(fixture_with_envelope(owner_bindings(), envelope));
    let (value, trust, product) = qualified_fixture(value, body_generation);
    let path = directory.join("product-authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
        .unwrap()
        .with_evaluation_trust(trust)
        .unwrap();
    (
        runner,
        crate::AgentdProductQualifiedInvocationV1 {
            invocation: crate::AgentdIntelligenceInvocationV1 {
                request: value.request,
                inputs: value.inputs,
                intuition_product: None,
            },
            evaluation: product,
        },
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn sealed_product_receipt_completes_existing_owner_preparation_without_granting_authority() {
    let (value, trust, product) =
        qualified_fixture(signed::signed_fixture().0, generation(/*value*/ 7));
    let directory = authority_test_directory().unwrap();
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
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
    let (value, _, product) =
        qualified_fixture(signed::signed_fixture().0, generation(/*value*/ 7));
    let directory = authority_test_directory().unwrap();
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier()).unwrap();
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
