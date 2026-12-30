use super::*;
use crate::intelligence_product::evaluation_tests::evidence_fixture;
use codex_hepta_intelligence::build_legal_candidates;
use pretty_assertions::assert_eq;

pub(super) fn signed_fixture() -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
) {
    signed_fixture_from(fixture())
}

pub(super) fn signed_fixture_from(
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
    for owner in &mut value.owners {
        if owner.owner_id.as_str() == "learning.eval" {
            owner.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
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
    value.inputs.signed_evaluation = Some(signed.into());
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
    assert_eq!(prepared.consumed_product_qualification(), None);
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
async fn objective_owner_rejects_forbidden_and_undeclared_candidates_before_utility() {
    // Agreement between the supplied legal set, policy and NDU candidates does
    // not extend the compiled Objective's allowed action classes.
    for candidate in ["action.network", "action.not-declared"] {
        let mut value = fixture();
        value.request.legal_candidates.candidates[0].candidate_id = id(candidate);
        value.inputs.intuition_request.candidates[0].candidate_id = id(candidate);
        let intuition = &mut value.inputs.intuition_request;
        intuition.completeness.candidate_set_digest =
            canonical_candidate_set_digest_v1(&intuition.candidates)
                .expect("changed candidate digest");
        intuition.completeness.canonical_order_digest =
            canonical_candidate_order_digest_v1(&intuition.candidates)
                .expect("changed candidate order");
        for contribution in &mut value.inputs.utility_contributions.contributions {
            if contribution.candidate_id == id("action.read") {
                contribution.candidate_id = id(candidate);
            }
        }
        let directory = authority_test_directory().expect("private authority directory");
        let path = directory.path().join("authority.json");
        write_authority_file(
            &path,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = fixture_runner(path, authority_verifier()).expect("runner");
        // Current construction requires this retained guard; it is no longer
        // an optional configuration checked by canonical_profile_ready().
        assert!(runner.authority_rollback.current().is_ok());
        let outcome = runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await;
        assert!(
            matches!(
                &outcome,
                Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        stage: CanonicalStageV1::ObjectiveValidated,
                        class: CanonicalPortFailureClassV1::Rejected,
                        ..
                    }
                ))
            ),
            "candidate {candidate} must fail at its actual Objective owner: {outcome:?}"
        );
    }
}

#[path = "intelligence_physical_admission_tests.rs"]
mod physical_admission;

#[test]
fn utility_universe_rejects_foreign_and_missing_candidates() {
    use crate::intelligence_product::owner_ports::validate_utility_universe;

    let ids = |values: &[&str]| values.iter().map(|value| id(value)).collect();
    let expected = ids(&["action.a", "action.b"]);
    assert!(
        validate_utility_universe(&expected, &ids(&["action.a", "action.b", "abstain"])).is_ok()
    );
    assert!(
        validate_utility_universe(&expected, &ids(&["action.a", "action.b", "foreign"])).is_err()
    );
    assert!(validate_utility_universe(&expected, &ids(&["action.a", "abstain"])).is_err());
}

#[test]
fn utility_owner_rejects_foreign_and_missing_contributions_before_ndu() {
    for variant in ["foreign", "missing"] {
        let mut value = fixture();
        match variant {
            "foreign" => {
                for contribution in &mut value.inputs.utility_contributions.contributions {
                    if contribution.candidate_id == id("action.read") {
                        contribution.candidate_id = id("foreign");
                    }
                }
            }
            "missing" => value
                .inputs
                .utility_contributions
                .contributions
                .retain(|contribution| contribution.candidate_id != id("action.read")),
            _ => unreachable!(),
        }
        let input = CanonicalPortInputV1 {
            run_id: value.request.run_id,
            snapshot_digest: value.request.snapshot.digest(),
            objective_digest: value.request.snapshot.objective_digest(),
            candidate_set_digest: digest("utility-test-candidate-set"),
            predecessor_digest: digest("utility-test-objective-output"),
            budget_micros: 10_000_000,
            stage: CanonicalStageV1::UtilityEvaluated,
        };
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None);
        let failure = ports
            .evaluate_utility(&input)
            .expect_err("invalid utility universe");
        assert_eq!(failure.class, CanonicalPortFailureClassV1::Rejected);
        assert_eq!(
            failure.evidence_digest,
            AgentdOwnerPortsV1::reject(
                CanonicalStageV1::UtilityEvaluated,
                "utility candidate universe",
            )
            .evidence_digest,
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_preparation_accepts_permuted_legal_candidates_with_unchanged_commitment() {
    let (mut value, trust) = signed_fixture();
    let expected_request =
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&value.request)
            .expect("original canonical request");
    let expected_legal =
        build_legal_candidates(value.request.legal_candidates.clone()).expect("original legal set");
    let intuition = value.inputs.intuition_request.clone();
    value.request.legal_candidates.candidates.reverse();
    assert_eq!(
        crate::intelligence_ingress::canonical_intelligence_request_digest_v1(&value.request)
            .expect("permuted canonical request"),
        expected_request
    );
    assert_eq!(value.inputs.intuition_request, intuition);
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
        .expect("signed preparation with permuted legal candidates");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("the same complete legal set must reach ready");
    };
    assert_eq!(prepared.canonical_request_digest(), expected_request);
    assert_eq!(
        prepared.envelope.candidate_set_digest,
        expected_legal.candidate_set_digest
    );
    assert_eq!(
        prepared.candidate_ids,
        vec![id("abstain"), id("action.read")]
    );
    assert_eq!(
        prepared.envelope.decision.decision,
        codex_hepta_intelligence::AdvisoryDecisionV1::Selected {
            candidate_id: id("action.read"),
            propensity: ProbabilityQ32::ONE,
        }
    );
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(run_receipt.run_id, prepared.run_snapshot().run_id);
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_preparation_rejects_candidate_membership_and_multiplicity_mismatches() {
    for variant in ["foreign", "missing", "duplicate"] {
        let (mut value, trust) = signed_fixture();
        match variant {
            "foreign" => {
                value.request.legal_candidates.candidates[0].candidate_id = id("foreign");
            }
            "missing" => value
                .request
                .legal_candidates
                .candidates
                .retain(|candidate| candidate.candidate_id != id("abstain")),
            "duplicate" => {
                let duplicate = value.request.legal_candidates.candidates[0].clone();
                value.request.legal_candidates.candidates.push(duplicate);
            }
            _ => unreachable!("three candidate-set mismatches"),
        }
        let run_id = value.request.run_id.clone();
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
        let checkpoint = runner.authority_rollback.current().expect("checkpoint");
        let mut coordinator = product_test_coordinator();
        let outcome = runner
            .prepare_and_admit(&mut coordinator, value.request, value.inputs)
            .await;
        assert!(
            matches!(
                outcome,
                Err(AgentdIntelligenceProductError::CandidateSetMismatch)
            ),
            "{variant}"
        );
        assert_eq!(coordinator.run(run_id.as_str()), None, "{variant}");
        assert_eq!(coordinator.active_run_count(), 0, "{variant}");
        assert_eq!(
            runner.authority_rollback.current().expect("checkpoint"),
            checkpoint,
            "{variant}"
        );
        assert_eq!(
            runner.worker_slots.available_permits(),
            MAX_CANONICAL_OWNER_WORKERS,
            "{variant}"
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_preparation_keeps_duplicate_rejection_when_both_sets_agree() {
    let (mut value, trust) = signed_fixture();
    let duplicate = value.request.legal_candidates.candidates[0].clone();
    value.request.legal_candidates.candidates.push(duplicate);
    let duplicate = value.inputs.intuition_request.candidates[0].clone();
    value.inputs.intuition_request.candidates.push(duplicate);
    let run_id = value.request.run_id.clone();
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
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::DuplicateCandidate(candidate)
        )) if candidate == id("abstain")
    ));
    assert_eq!(coordinator.run(run_id.as_str()), None);
    assert_eq!(coordinator.active_run_count(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_preparation_keeps_intuition_candidate_order_bound_to_its_receipt() {
    let (mut value, trust) = signed_fixture();
    value.inputs.intuition_request.candidates.reverse();
    let run_id = value.request.run_id.clone();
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
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::IntuitionDecided,
                class: CanonicalPortFailureClassV1::Rejected,
                ..
            }
        ))
    ));
    assert_eq!(coordinator.run(run_id.as_str()), None);
    assert_eq!(coordinator.active_run_count(), 0);
}
