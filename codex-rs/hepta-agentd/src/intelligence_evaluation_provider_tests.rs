use super::*;
use codex_hepta_intelligence::build_legal_candidates;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Clone, Copy)]
enum Behavior {
    Valid,
    StaleContext,
    Unavailable,
    Expire,
}

struct Evaluator {
    template: AgentdSignedEvaluationV1,
    behavior: Behavior,
    calls: Mutex<Vec<AgentdEvaluationBindingV1>>,
}

impl AgentdEvaluationProviderV1 for Evaluator {
    fn provide(
        &self,
        binding: &AgentdEvaluationBindingV1,
        deadline: Instant,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        self.calls.lock().unwrap().push(binding.clone());
        let mut binding = binding.clone();
        match self.behavior {
            Behavior::Valid => {}
            Behavior::StaleContext => binding.context_receipt_digest = digest("foreign-context"),
            Behavior::Unavailable => {
                return Err(CanonicalPortFailureV1 {
                    class: CanonicalPortFailureClassV1::Unavailable,
                    evidence_digest: digest("evaluation-source-unavailable"),
                });
            }
            Behavior::Expire => std::thread::sleep(
                deadline.saturating_duration_since(Instant::now()) + Duration::from_millis(2),
            ),
        }
        let mut signed = self.template.clone();
        let payload = intelligence_evaluation_binding_payload_v1(&binding, &signed.evidence)
            .expect("actual evaluation-use payload");
        signed.use_attestation.payload_digest = Digest32::of_bytes(&payload);
        signed.use_attestation.signature = SigningKey::from_bytes(&[47; 32])
            .sign(&signed.use_attestation.signing_bytes())
            .to_bytes();
        Ok(signed)
    }
}

fn deferred_fixture(
    behavior: Behavior,
) -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
    Arc<Evaluator>,
) {
    let (mut value, trust) = signed::signed_fixture();
    let provider = Arc::new(Evaluator {
        template: value
            .inputs
            .signed_evaluation
            .take()
            .expect("signed fixture"),
        behavior,
        calls: Mutex::new(Vec::new()),
    });
    (value, trust, provider)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn deferred_evidence_uses_actual_context_then_admits_the_same_candidate() {
    let (mut value, trust, provider) = deferred_fixture(Behavior::Valid);
    value.inputs.context_request.items[0].content_digest = digest("late-actual-context");
    let expected = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: compile(value.inputs.context_request.clone())
            .expect("expected context")
            .context_digest,
        candidate_set_digest: build_legal_candidates(value.request.legal_candidates.clone())
            .expect("expected legal set")
            .candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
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
        .expect("host trust")
        .with_evaluation_provider(provider.clone())
        .expect("host provider");
    let outcome = runner
        .prepare_and_admit(&mut product_test_coordinator(), value.request, value.inputs)
        .await
        .expect("late signed preparation");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("expected ready");
    };
    assert_eq!(*provider.calls.lock().unwrap(), vec![expected.clone()]);
    assert_eq!(
        prepared.envelope.context_receipt_digest,
        expected.context_receipt_digest
    );
    let codex_hepta_intelligence::AdvisoryDecisionV1::Selected { candidate_id, .. } =
        &prepared.envelope.decision.decision
    else {
        panic!("selected")
    };
    assert_eq!(candidate_id, &expected.selected_candidate_id);
    assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn deferred_evidence_rejects_wrong_context_unavailability_and_late_return() {
    for (behavior, expected_class) in [
        (
            Behavior::StaleContext,
            CanonicalPortFailureClassV1::Rejected,
        ),
        (
            Behavior::Unavailable,
            CanonicalPortFailureClassV1::Unavailable,
        ),
        (Behavior::Expire, CanonicalPortFailureClassV1::TimedOut),
    ] {
        let (mut value, trust, provider) = deferred_fixture(behavior);
        value.request.budget.evaluation_micros = 100_000;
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
            .expect("host trust")
            .with_evaluation_provider(provider.clone())
            .expect("host provider");
        let result = runner
            .prepare_and_admit(&mut product_test_coordinator(), value.request, value.inputs)
            .await;
        assert!(
            matches!(result, Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::EvaluationAdmitted, class, ..
            }
        )) if class == expected_class),
            "{result:?}"
        );
        assert_eq!(provider.calls.lock().unwrap().len(), 1);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn deferred_evidence_cannot_replace_trust_or_choose_between_two_sources() {
    let (mut value, trust, provider) = deferred_fixture(Behavior::Valid);
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    assert!(matches!(
        AgentdIntelligenceProductRunnerV1::new(path.clone(), authority_verifier())
            .expect("runner")
            .with_evaluation_provider(provider.clone()),
        Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier)
    ));
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host trust")
        .with_evaluation_provider(provider.clone())
        .expect("host provider");
    value.inputs.signed_evaluation = Some(provider.template.clone());
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::EvaluationSourceConflict)
    ));
    assert!(matches!(
        runner.with_evaluation_provider(provider.clone()),
        Err(AgentdIntelligenceProductError::EvaluationSourceConflict)
    ));
    assert!(provider.calls.lock().unwrap().is_empty());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn rejected_utility_never_contacts_the_deferred_evaluator() {
    let (mut value, trust, provider) = deferred_fixture(Behavior::Valid);
    for contribution in &mut value.inputs.utility_contributions.contributions {
        if contribution.candidate_id.as_str() != "abstain" {
            contribution.feasibility = FeasibilityPosture::HardConstraintViolation;
        }
    }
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
        .expect("host trust")
        .with_evaluation_provider(provider.clone())
        .expect("host provider");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), value.request, value.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::UtilityEvaluated,
                ..
            }
        ))
    ));
    assert!(provider.calls.lock().unwrap().is_empty());
}
