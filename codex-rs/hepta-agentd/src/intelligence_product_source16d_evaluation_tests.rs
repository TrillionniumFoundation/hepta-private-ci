//! Original Source16d signed-evaluation cases through the strict current host lifecycle.

use super::*;
use crate::intelligence_evaluation_source16d_v1 as source16d;

/// Rebuild using the original Source16d producer; never reinterpret a Current
/// sealed receipt. The common canonical fixture retains its required legal set.
pub(super) fn rebind_fixture(
    mut value: Fixture,
    now: u64,
) -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
    source16d::AgentdSignedEvaluationV1,
) {
    value.inputs.signed_evaluation = None;
    let context = compile(value.inputs.context_request.clone()).expect("actual context");
    let legal =
        codex_hepta_intelligence::build_legal_candidates(value.request.legal_candidates.clone())
            .expect("actual legal set");
    let binding = source16d::AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: value.inputs.evaluation_request.candidate_id.clone(),
    };
    let (trust, signed) = source16d::tests::evidence_fixture(&binding, now);
    (value, trust, signed)
}

fn signed_fixture() -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
    source16d::AgentdSignedEvaluationV1,
) {
    let (value, _) = super::signed::signed_fixture();
    rebind_fixture(value, wall_clock_ms().expect("fixture clock"))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn source16d_route_rejects_mixed_current_evidence_before_owner_work() {
    let (value, _) = super::signed::signed_fixture();
    let (_, trust, signed) = signed_fixture();
    let directory = authority_test_directory().expect("private directory");
    let runner = fixture_runner(
        directory.path().join("must-not-read-mixed-authority.json"),
        authority_verifier(),
    )
    .expect("runner")
    .with_evaluation_trust(trust)
    .expect("trusted evaluator");
    let outcome = runner
        .prepare_with_source16d_evaluation(
            &product_test_coordinator(),
            value.request,
            value.inputs,
            signed,
        )
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::MixedEvaluationProfile)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[test]
fn source16d_provider_rejects_current_evidence_at_composition() {
    let (value, _) = super::signed::signed_fixture();
    let (_, _, signed) = signed_fixture();
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: value.request,
        inputs: value.inputs,
        intuition_product: None,
    };
    assert!(matches!(
        crate::AgentdSource16dEvaluationInvocationV1::new(invocation, signed),
        Err(crate::AgentdError::Invalid(message))
            if message == "Source16d evaluation cannot contain Current signed evaluation"
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_evaluation_completes_existing_owner_preparation_and_run_admission() {
    let (value, trust, signed) = signed_fixture();
    let directory = authority_test_directory().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root trust");
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit_with_source16d_evaluation(
            &mut coordinator,
            value.request,
            value.inputs,
            signed,
        )
        .await
        .expect("signed preparation");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("expected the signed existing path to reach ready");
    };
    assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(run_receipt.run_id, prepared.run_snapshot().run_id);
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_input_cannot_install_host_trust_or_change_actual_context() {
    let (value, _, signed) = signed_fixture();
    let directory = authority_test_directory().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path.clone(), authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare_with_source16d_evaluation(
                &product_test_coordinator(),
                value.request,
                value.inputs,
                signed
            )
            .await,
        Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier)
    ));

    let (mut value, trust, signed) = signed_fixture();
    value.inputs.context_request.items[0].content_digest = digest("substituted-context");
    let runner = fixture_runner(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("trust");
    assert!(matches!(
        runner
            .prepare_with_source16d_evaluation(
                &product_test_coordinator(),
                value.request,
                value.inputs,
                signed
            )
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::EvaluationAdmitted,
                ..
            }
        ))
    ));
}
