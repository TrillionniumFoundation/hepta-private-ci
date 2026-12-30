//! The original seven-owner runner consumes one existing qualification and
//! obtains only its use attestation after actual selection/context compilation.

use super::*;
use std::sync::Arc;
use std::sync::Mutex;

type Calls = Arc<Mutex<Vec<(AgentdEvaluationBindingV1, u64)>>>;

enum Mode {
    Exact,
    WrongContext,
    WrongCandidate,
    Delay,
    AdvanceAuthority(PathBuf, Vec<OwnerBindingV1>, Digest32),
    Announce(Arc<tokio::sync::Notify>),
}

struct FixtureEvaluationPort {
    qualified: Option<AgentdSignedEvaluationV1>,
    calls: Calls,
    mode: Mode,
}

impl AgentdSelectedEvaluationPortV1 for FixtureEvaluationPort {
    fn material_for_use(
        &mut self,
        binding: &AgentdEvaluationBindingV1,
        remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        self.calls.lock().expect("call log").push((binding.clone(), remaining_micros));
        assert!(remaining_micros > 0);
        let mut signed = self.qualified.take().expect("consume fixture once");
        // Retain the original bundle, roles, plan and evaluation signatures.
        // The fixture signs only a new use attestation; no holdout is rerun.
        let mut signed_binding = binding.clone();
        match &self.mode {
            Mode::WrongContext => signed_binding.context_receipt_digest = digest("wrong-context"),
            Mode::WrongCandidate => signed_binding.selected_candidate_id = id("wrong-candidate"),
            _ => {}
        }
        let payload = intelligence_evaluation_binding_payload_v1(&signed_binding, &signed.evidence)
            .expect("fixture use payload");
        signed.use_attestation.payload_digest = Digest32::of_bytes(&payload);
        let key = SigningKey::from_bytes(&[47; 32]);
        signed.use_attestation.signature = key.sign(&signed.use_attestation.signing_bytes()).to_bytes();
        match &self.mode {
            Mode::Delay => std::thread::sleep(Duration::from_micros(remaining_micros + 2_000)),
            Mode::AdvanceAuthority(path, owners, frontier) => {
                write_authority_file(path, owners, *frontier);
            }
            Mode::Announce(ready) => ready.notify_one(),
            _ => {}
        }
        Ok(signed)
    }
}

fn evaluator(value: &mut Fixture, mode: Mode) -> (Box<dyn AgentdSelectedEvaluationPortV1>, Calls) {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let port = FixtureEvaluationPort {
        qualified: value.inputs.signed_evaluation.take(),
        calls: Arc::clone(&calls),
        mode,
    };
    (Box::new(port), calls)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_selected_evaluation_uses_new_context_and_existing_qualification() {
    let (mut value, trust) = signed::signed_fixture();
    value.inputs.context_request.items[0].content_digest = digest("new-actual-context");
    value.inputs.evaluation_request.candidate_id = id("preselection-placeholder");
    let context = compile(value.inputs.context_request.clone()).expect("actual context");
    let legal = codex_hepta_intelligence::build_legal_candidates(value.request.legal_candidates.clone())
        .expect("actual legal set");
    let expected = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let (port, calls) = evaluator(&mut value, Mode::Exact);
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("authority.json");
    write_authority_file(&path, &value.owners, value.request.snapshot.revocation_frontier_digest());
    let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .expect("runner").with_evaluation_trust(trust).expect("host trust");
    let outcome = runner.prepare_with_selected_evaluation(
        &product_test_coordinator(), value.request, value.inputs, port,
    ).await.expect("selected evaluation preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("selected evaluation should reach preparation");
    };
    let calls = calls.lock().expect("call log");
    assert_eq!(calls.len(), 1);
    assert_eq!(calls[0].0, expected);
    assert!(calls[0].1 > 0);
    assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn selected_evaluation_rejects_ambiguous_untrusted_stale_and_overbudget_uses() {
    for case in ["ambiguous", "no-trust", "wrong-context", "wrong-candidate", "delay", "authority-advance"] {
        let (mut value, trust) = signed::signed_fixture();
        let original = value.inputs.signed_evaluation.clone();
        let directory = tempfile::tempdir().expect("directory");
        let path = directory.path().join("authority.json");
        let frontier = value.request.snapshot.revocation_frontier_digest();
        write_authority_file(&path, &value.owners, frontier);
        let mode = match case {
            "wrong-context" => Mode::WrongContext,
            "wrong-candidate" => Mode::WrongCandidate,
            "delay" => {
                value.request.budget.evaluation_micros = 5_000;
                Mode::Delay
            }
            "authority-advance" => {
                let mut next = value.owners.clone();
                next.iter_mut().find(|owner| owner.owner_id.as_str() == "learning.eval")
                    .expect("evaluator owner").key_epoch += 1;
                Mode::AdvanceAuthority(path.clone(), next, frontier)
            }
            _ => Mode::Exact,
        };
        let (port, calls) = evaluator(&mut value, mode);
        if case == "ambiguous" {
            value.inputs.signed_evaluation = original;
        }
        let mut runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier()).expect("runner");
        if case != "no-trust" {
            runner = runner.with_evaluation_trust(trust).expect("host trust");
        }
        let outcome = runner.prepare_with_selected_evaluation(
            &product_test_coordinator(), value.request, value.inputs, port,
        ).await;
        match case {
            "ambiguous" => assert!(matches!(outcome, Err(AgentdIntelligenceProductError::AmbiguousEvaluationSource))),
            "no-trust" => assert!(matches!(outcome, Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier))),
            "authority-advance" => assert!(outcome.is_err(), "{case}"),
            _ => assert!(matches!(outcome, Err(AgentdIntelligenceProductError::Canonical(
                CanonicalIntelligenceError::PortFailure { stage: CanonicalStageV1::EvaluationAdmitted, .. }
            ))), "{case}: {outcome:?}"),
        }
        let expected_calls = usize::from(!matches!(case, "ambiguous" | "no-trust"));
        assert_eq!(calls.lock().expect("call log").len(), expected_calls, "{case}");
    }
}

struct BudgetProbe(Arc<Mutex<Vec<u64>>>);

impl AgentdSelectedEvaluationPortV1 for BudgetProbe {
    fn material_for_use(
        &mut self,
        _binding: &AgentdEvaluationBindingV1,
        remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        self.0.lock().expect("budget log").push(remaining_micros);
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: digest("budget-probe-does-not-issue-evidence"),
        })
    }
}

#[test]
fn selected_material_source_clamps_callback_to_the_owner_run_deadline() {
    for global_micros in [0_u64, 250_000] {
        let (value, trust) = signed::signed_fixture();
        let input = CanonicalPortInputV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            snapshot_digest: value.request.snapshot.digest(),
            predecessor_digest: digest("compiled-context"),
            candidate_set_digest: digest("actual-candidate-set"),
            budget_micros: 10_000_000,
            stage: CanonicalStageV1::EvaluationAdmitted,
        };
        let owner = value.owners.iter().find(|owner| owner.owner_id.as_str() == "learning.eval")
            .expect("evaluator owner");
        let calls = Arc::new(Mutex::new(Vec::new()));
        let source = AgentdEvaluationSourceV1 {
            run_id: input.run_id.clone(),
            current_owner: CurrentOwnerStateV1 {
                owner_id: owner.owner_id.clone(),
                generation: owner.generation,
                implementation_digest: owner.implementation_digest,
                key_digest: owner.key_digest,
                key_epoch: owner.key_epoch,
                authority_epoch: value.request.snapshot.authority_epoch(),
                revocation_frontier_digest: value.request.snapshot.revocation_frontier_digest(),
            },
            trust: Arc::new(trust),
            material: AgentdEvaluationMaterialV1::ForSelected(Box::new(BudgetProbe(Arc::clone(&calls)))),
            execution_deadline: Instant::now() + Duration::from_micros(global_micros),
        };
        assert!(source.evaluate(&input, &id("action.read"), value.inputs.evaluation_request).is_err());
        let calls = calls.lock().expect("budget log");
        if global_micros == 0 {
            assert!(calls.is_empty());
        } else {
            assert_eq!(calls.len(), 1);
            assert!(calls[0] > 0 && calls[0] <= global_micros);
            assert!(calls[0] < input.budget_micros);
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn selected_owner_delivery_polled_after_shared_deadline_is_rejected() {
    let (mut value, trust) = signed::signed_fixture();
    value.request.budget = CanonicalBudgetV1 {
        total_micros: 2_000_000,
        objective_micros: 250_000,
        utility_micros: 250_000,
        neural_micros: 250_000,
        prompt_micros: 250_000,
        intuition_micros: 250_000,
        context_micros: 250_000,
        evaluation_micros: 250_000,
    };
    let evaluation_observed = Arc::new(tokio::sync::Notify::new());
    let (port, calls) = evaluator(&mut value, Mode::Announce(Arc::clone(&evaluation_observed)));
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
        .expect("host trust");
    let coordinator = product_test_coordinator();
    let total_budget = Duration::from_micros(value.request.budget.total_micros);
    let preparation = runner.prepare_with_selected_evaluation(
        &coordinator,
        value.request,
        value.inputs,
        port,
    );
    tokio::pin!(preparation);
    tokio::select! {
        biased;
        () = evaluation_observed.notified() => {}
        result = &mut preparation => panic!("preparation returned before the evaluator signal: {result:?}"),
    }

    // The signal proves that the actual selected-evaluation callback ran. It
    // does not prove that validation/final freshness or the worker has finished.
    assert_eq!(calls.lock().expect("call log").len(), 1);
    // Stop polling delivery for one full total budget after that observation.
    // The original preparation deadline was established before evaluation,
    // so it has elapsed even if initial scheduling was delayed. Waiting here
    // is not used as evidence of worker completion.
    std::thread::sleep(total_budget + Duration::from_millis(/*millis*/ 1));
    // The independent invocation-budget ready/ready regression observes the
    // real JoinHandle's AbortHandle::is_finished before its late poll.
    assert!(matches!(
        preparation.await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
}
