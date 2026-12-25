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

fn bind_utility_inputs(value: &mut Fixture) -> NduEvaluationReceiptV2 {
    let utility = evaluate_candidates_with_policy(
        value.inputs.utility_contributions.clone(),
        value.inputs.utility_profile.clone(),
        value.inputs.utility_scalarization.clone(),
        value.inputs.utility_policy.clone(),
    )
    .expect("actual utility evaluation");
    value.inputs.neural_tick.ndu_digest = utility.evaluation_digest_v2;
    let (_, neural) = sparse_tick(
        &value.inputs.neural_config,
        &value.inputs.neural_tick,
        value.inputs.neural_previous.as_ref(),
    )
    .expect("neural input bound to actual utility");
    value.inputs.intuition_request.state_digest = neural.checkpoint_after;
    utility
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn infeasible_ndu_rejects_preparation_before_later_owners() {
    let (mut value, trust) = signed_fixture();
    for contribution in &mut value.inputs.utility_contributions.contributions {
        if contribution.candidate_id.as_str() != "abstain" {
            contribution.feasibility = FeasibilityPosture::HardConstraintViolation;
        }
    }
    let utility = bind_utility_inputs(&mut value);
    assert_eq!(
        utility.base.disposition,
        EvaluationDisposition::InfeasibleExplicitAbstain
    );
    let intuition = decide_calibrated_v2(value.inputs.intuition_request.clone())
        .expect("unchanged intuition inputs remain valid");
    assert_eq!(
        intuition.disposition,
        CalibratedDispositionV1::Selected(id("action.read"))
    );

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
        .expect("host-root trust");
    let mut coordinator = product_test_coordinator();
    let run_id = value.request.run_id.clone();
    let result = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await;
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::UtilityEvaluated,
                class: CanonicalPortFailureClassV1::Rejected,
                ..
            }
        ))
    ));
    assert!(coordinator.run(run_id.as_str()).is_none());
    assert_eq!(coordinator.active_run_count(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn intuition_cannot_select_an_ndu_rejected_candidate() {
    let mut value = fixture();
    let mut other = value.inputs.utility_contributions.contributions[0].clone();
    other.candidate_id = id("action.other");
    other.support_digest = digest("other-utility-support");
    value.inputs.utility_contributions.contributions.push(other);
    value
        .inputs
        .utility_contributions
        .contributions
        .iter_mut()
        .find(|contribution| contribution.candidate_id.as_str() == "action.read")
        .expect("read contribution")
        .feasibility = FeasibilityPosture::HardConstraintViolation;
    value
        .request
        .legal_candidates
        .candidates
        .push(LegalActionCandidateV1 {
            candidate_id: id("action.other"),
            support_digest: digest("other-action-support"),
        });
    value
        .request
        .legal_candidates
        .candidates
        .sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    let intuition = &mut value.inputs.intuition_request;
    let mut other = intuition
        .candidates
        .iter()
        .find(|candidate| candidate.candidate_id.as_str() == "action.read")
        .expect("read intuition candidate")
        .clone();
    other.candidate_id = id("action.other");
    other.utility = FixedQ32::ZERO;
    other.support_digest = digest("other-action-support");
    intuition.candidates.push(other);
    intuition
        .candidates
        .sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    intuition.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&intuition.candidates).expect("candidate set");
    intuition.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&intuition.candidates).expect("candidate order");
    intuition.completeness.candidate_count =
        u32::try_from(intuition.candidates.len()).expect("candidate count");
    let (mut value, trust) = sign_fixture(value);
    let utility = bind_utility_inputs(&mut value);
    assert_eq!(
        utility.base.advisory_recommendation,
        Some(id("action.other"))
    );
    assert!(
        utility
            .base
            .rejected_candidates
            .iter()
            .any(|candidate| candidate.candidate_id.as_str() == "action.read")
    );
    let intuition = decide_calibrated_v2(value.inputs.intuition_request.clone())
        .expect("valid external intuition request");
    assert_eq!(
        intuition.disposition,
        CalibratedDispositionV1::Selected(id("action.read"))
    );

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
        .expect("host-root trust");
    let mut coordinator = product_test_coordinator();
    let run_id = value.request.run_id.clone();
    let result = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await;
    assert!(
        matches!(
            &result,
            Err(AgentdIntelligenceProductError::Canonical(
                CanonicalIntelligenceError::PortFailure {
                    stage: CanonicalStageV1::IntuitionDecided,
                    class: CanonicalPortFailureClassV1::Rejected,
                    ..
                }
            ))
        ),
        "unexpected preparation result: {result:?}"
    );
    assert!(coordinator.run(run_id.as_str()).is_none());
    assert_eq!(coordinator.active_run_count(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn feasible_intuition_choice_need_not_match_ndu_advisory() {
    let (mut value, trust) = signed_fixture();
    for contribution in &mut value.inputs.utility_contributions.contributions {
        contribution.utility[0].value = if contribution.candidate_id.as_str() == "abstain" {
            FixedQ32::ONE
        } else {
            FixedQ32::ZERO
        };
    }
    let utility = bind_utility_inputs(&mut value);
    assert_eq!(
        (
            utility.base.disposition,
            utility.base.advisory_recommendation
        ),
        (
            EvaluationDisposition::UniqueParetoRecommendation,
            Some(id("abstain"))
        )
    );
    let intuition = decide_calibrated_v2(value.inputs.intuition_request.clone())
        .expect("valid feasible intuition choice");
    assert_eq!(
        intuition.disposition,
        CalibratedDispositionV1::Selected(id("action.read"))
    );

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
        .expect("host-root trust");
    let outcome = runner
        .prepare_and_admit(&mut product_test_coordinator(), value.request, value.inputs)
        .await
        .expect("feasible non-advisory choice reaches the original owner flow");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { run_receipt, .. } = outcome else {
        panic!("feasible non-advisory choice must reach ready");
    };
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn stale_utility_generation_is_rejected_before_owner_work() {
    let mut value = fixture();
    value.inputs.utility_contributions.generation = generation(6);
    for contribution in &mut value.inputs.utility_contributions.contributions {
        contribution.generation = generation(6);
    }
    let directory = tempfile::tempdir().expect("directory");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        directory.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    runner.worker_slots.close();
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::UtilityGenerationMismatch {
            expected,
            actual,
        }) if expected == generation(7) && actual == generation(6)
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_utility_candidate_is_rejected_before_owner_work() {
    let mut value = fixture();
    value
        .inputs
        .utility_contributions
        .contributions
        .retain(|contribution| contribution.candidate_id.as_str() == "abstain");
    let directory = tempfile::tempdir().expect("directory");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        directory.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    runner.worker_slots.close();
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::UtilityCandidateSetMismatch)
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn extra_utility_candidate_is_rejected_before_owner_work() {
    let mut value = fixture();
    let mut extra = value.inputs.utility_contributions.contributions[0].clone();
    extra.candidate_id = id("action.extra");
    value.inputs.utility_contributions.contributions.push(extra);
    let directory = tempfile::tempdir().expect("directory");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        directory.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    runner.worker_slots.close();
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::UtilityCandidateSetMismatch)
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn utility_coverage_accepts_multiple_organs_and_contribution_orders() {
    for reverse in [false, true] {
        let (mut value, trust) = signed_fixture();
        let secondary = value
            .inputs
            .utility_contributions
            .contributions
            .iter()
            .cloned()
            .map(|mut contribution| {
                contribution.organ_id = id("observer");
                contribution.utility[0].value = FixedQ32::ZERO;
                contribution.support_digest = digest("observer-utility-support");
                contribution
            })
            .collect::<Vec<_>>();
        value
            .inputs
            .utility_contributions
            .contributions
            .extend(secondary);
        value
            .inputs
            .utility_profile
            .required_organs
            .organ_ids
            .push(id("observer"));
        if reverse {
            value.inputs.utility_contributions.contributions.reverse();
        }
        let utility = evaluate_candidates_with_policy(
            value.inputs.utility_contributions.clone(),
            value.inputs.utility_profile.clone(),
            value.inputs.utility_scalarization.clone(),
            value.inputs.utility_policy.clone(),
        )
        .expect("complete multi-organ utility");
        value.inputs.neural_tick.ndu_digest = utility.evaluation_digest_v2;
        let (_, neural) = sparse_tick(
            &value.inputs.neural_config,
            &value.inputs.neural_tick,
            value.inputs.neural_previous.as_ref(),
        )
        .expect("neural input bound to actual utility");
        value.inputs.intuition_request.state_digest = neural.checkpoint_after;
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
            .expect("host-root trust");
        let outcome = runner
            .prepare_and_admit(&mut product_test_coordinator(), value.request, value.inputs)
            .await
            .expect("matching coverage reaches the original owner flow");
        let AgentdIntelligenceAdmittedOutcomeV1::Ready {
            prepared,
            run_receipt,
        } = outcome
        else {
            panic!("valid multi-organ inputs must reach ready");
        };
        assert_eq!(
            prepared.envelope.utility_receipt_digest,
            utility.evaluation_digest_v2
        );
        assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_evaluation_completes_existing_owner_preparation_and_run_admission() {
    let (value, trust) = signed_fixture();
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
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        AgentdIntelligenceProductRunnerV1::new(path.clone(), authority_verifier()).expect("runner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier)
    ));

    let (mut value, trust) = signed_fixture();
    value.inputs.context_request.items[0].content_digest = digest("substituted-context");
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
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
