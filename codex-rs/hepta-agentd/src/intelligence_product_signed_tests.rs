use super::*;
use crate::intelligence_product::evaluation_tests::evidence_fixture;
use codex_hepta_intelligence::build_legal_candidates;

pub(super) fn signed_fixture() -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
) {
    sign_fixture(fixture())
}

fn sign_fixture(
    mut value: Fixture,
) -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
) {
    value.request.legal_candidates.candidates.insert(
        /*index*/ 0,
        LegalActionCandidateV1 {
            candidate_id: id("abstain"),
            support_digest: digest("abstain-support"),
        },
    );
    let intuition = &mut value.inputs.intuition_request;
    let mut abstain = intuition.candidates[0].clone();
    abstain.candidate_id = id("abstain");
    abstain.utility = FixedQ32::ZERO;
    abstain.support_digest = digest("abstain-support");
    intuition.candidates.insert(/*index*/ 0, abstain);
    intuition.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&intuition.candidates)
            .expect("complete candidate digest");
    intuition.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&intuition.candidates)
            .expect("complete candidate order");
    intuition.completeness.candidate_count =
        u32::try_from(intuition.candidates.len()).expect("candidate count");
    let key = SigningKey::from_bytes(&[47; 32]);
    for owner in &mut value.owners {
        if owner.owner_id.as_str() == "learning.eval" {
            owner.key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
        }
    }
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation: snapshot.body_generation(),
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })
    .expect("snapshot with real test evaluator key");
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    let context = compile(value.inputs.context_request.clone()).expect("context compilation");
    let legal = build_legal_candidates(value.request.legal_candidates.clone()).expect("legal set");
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let (trust, signed) = evidence_fixture(&binding, wall_clock_ms().expect("clock"));
    value.inputs.signed_evaluation = Some(signed);
    (value, trust)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_evaluation_completes_existing_owner_preparation_and_run_admission() {
    let (value, trust) = signed_fixture();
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
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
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
    let (value, _) = signed_fixture();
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
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier)
    ));

    let (mut value, trust) = signed_fixture();
    value.inputs.context_request.items[0].content_digest = digest("substituted-context");
    let runner = fixture_runner(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("trust");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::EvaluationAdmitted,
                ..
            }
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_ordinary_run_observes_separate_longitudinal_selection_without_effect() {
    let (value, trust) = signed_fixture();
    let legal = build_legal_candidates(value.request.legal_candidates.clone())
        .expect("fixed test action set before admission");
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(path, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("host-root trust");
    let mut coordinator = product_test_coordinator();
    let admitted = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await
        .expect("ordinary signed preparation and run admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = &admitted
    else {
        panic!("ordinary signed fixture must be ready");
    };
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert_eq!(run_receipt.run_id, prepared.run_snapshot().run_id);
    assert_eq!(
        run_receipt.compilation_receipt_digest.as_deref(),
        Some(prepared.envelope.envelope_digest.to_string().as_str())
    );
    let before = admitted.clone();
    crate::cross_owner_terminal::observe_admitted_for_selection(prepared, &legal).await;
    assert_eq!(admitted, before);
    eprintln!("B05_OBSERVE v2_ready=true context_attached=true admitted_unchanged=true");
}
#[cfg(unix)]
#[path = "intelligence_canonical_runtime_tests.rs"]
mod canonical_runtime;
