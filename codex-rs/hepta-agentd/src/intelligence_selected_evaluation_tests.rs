//! Actual Cell journal, A/B selection, context compilation and signed evaluation.
//! The scorer remains a test fixture; these do not claim V3 product qualification.
use super::cell::support::ControlState;
use super::cell::support::stage;
use super::*;
use crate::AgentdPreparedCellRunV1;
use crate::intelligence_product::evaluation_tests::evidence_fixture;
use crate::intelligence_product::evaluation_tests::fixture_evaluator_key_digest;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use std::sync::Arc;
use std::sync::Mutex;

#[path = "intelligence_mem_selected_tests.rs"]
mod memory;

#[path = "intelligence_sparse_mem_selected_tests.rs"]
mod composite;

pub(super) fn two_actions() -> Fixture {
    let mut owners = owner_bindings();
    owners
        .iter_mut()
        .find(|owner| owner.owner_id == id("learning.eval"))
        .expect("evaluation owner")
        .key_digest = fixture_evaluator_key_digest();
    add_alternate(fixture_with_owners(owners))
}

pub(super) fn add_alternate(mut value: Fixture) -> Fixture {
    for (name, utility, support) in [
        ("abstain", FixedQ32::ZERO, "abstain-support"),
        (
            "action.read.alternate",
            FixedQ32::from_raw(FixedQ32::ONE.raw() / 2),
            "alternate-support",
        ),
    ] {
        value
            .request
            .legal_candidates
            .candidates
            .push(LegalActionCandidateV1 {
                candidate_id: id(name),
                support_digest: digest(support),
            });
        let mut candidate = value.inputs.intuition_request.candidates[0].clone();
        candidate.candidate_id = id(name);
        candidate.utility = utility;
        candidate.support_digest = digest(support);
        value.inputs.intuition_request.candidates.push(candidate);
    }
    value
        .request
        .legal_candidates
        .candidates
        .sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    let intuition = &mut value.inputs.intuition_request;
    intuition
        .candidates
        .sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    intuition.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&intuition.candidates).expect("completeness");
    intuition.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&intuition.candidates).expect("order");
    intuition.completeness.candidate_count =
        u32::try_from(intuition.candidates.len()).expect("count");
    let mut contribution = value.inputs.utility_contributions.contributions[0].clone();
    contribution.candidate_id = id("action.read.alternate");
    contribution.utility[0].value = FixedQ32::from_raw(FixedQ32::ONE.raw() / 2);
    contribution.support_digest = digest("alternate-utility-support");
    value
        .inputs
        .utility_contributions
        .contributions
        .push(contribution);
    value.inputs.neural_tick.ndu_digest = evaluate_candidates_with_policy(
        value.inputs.utility_contributions.clone(),
        value.inputs.utility_profile.clone(),
        value.inputs.utility_scalarization.clone(),
        value.inputs.utility_policy.clone(),
    )
    .expect("actual NDU")
    .evaluation_digest_v2;
    value
}

#[derive(Clone, Copy)]
pub(super) enum ReturnMode {
    Exact,
    WrongCandidate,
    OldContext,
    Rejected,
}

fn attest_use(material: &mut AgentdSignedEvaluationV1, binding: &AgentdEvaluationBindingV1) {
    let payload = intelligence_evaluation_binding_payload_v1(binding, &material.evidence)
        .expect("use payload");
    material.use_attestation.payload_digest = Digest32::of_bytes(&payload);
    material.use_attestation.signature = SigningKey::from_bytes(&[47; 32])
        .sign(&material.use_attestation.signing_bytes())
        .to_bytes();
}

struct SelectedEvaluator {
    qualified: Vec<AgentdSignedEvaluationV1>,
    observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
    mode: ReturnMode,
}

pub(super) fn selected_port(
    qualified: Vec<AgentdSignedEvaluationV1>,
    observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
    mode: ReturnMode,
) -> Box<dyn AgentdSelectedEvaluationPortV1> {
    Box::new(SelectedEvaluator {
        qualified,
        observed,
        mode,
    })
}

impl AgentdSelectedEvaluationPortV1 for SelectedEvaluator {
    fn material_for_use(
        &mut self,
        binding: &AgentdEvaluationBindingV1,
        remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        assert!((1..=10_000_000).contains(&remaining_micros));
        self.observed
            .lock()
            .expect("observed")
            .push(binding.clone());
        if matches!(self.mode, ReturnMode::Rejected) {
            return Err(AgentdOwnerPortsV1::reject(
                CanonicalStageV1::EvaluationAdmitted,
                "evaluator unavailable",
            ));
        }
        let wanted = if matches!(self.mode, ReturnMode::WrongCandidate) {
            id("action.read")
        } else {
            binding.selected_candidate_id.clone()
        };
        let mut material = self
            .qualified
            .iter()
            .find(|material| material.bundle.candidate_id == wanted)
            .expect("already qualified candidate")
            .clone();
        // No new holdout consumption or qualification happens during online use.
        if !matches!(self.mode, ReturnMode::OldContext) {
            attest_use(&mut material, binding);
        }
        Ok(material)
    }
}

struct ObservedRun {
    result: Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError>,
    expected_binding: AgentdEvaluationBindingV1,
    observed: Vec<AgentdEvaluationBindingV1>,
    checkpoints: Vec<CellWitnessedCheckpointV1>,
}

enum PolicySlot {
    Legacy,
    BoundDecision,
    MixedCohort,
    Linked([u8; 3]),
}

async fn run(observation: u8, mode: Option<ReturnMode>) -> ObservedRun {
    run_slot(observation, mode, PolicySlot::Legacy).await
}

async fn run_slot(observation: u8, mode: Option<ReturnMode>, slot: PolicySlot) -> ObservedRun {
    let mut value = two_actions();
    assert_eq!(
        decide_calibrated_v2(value.inputs.intuition_request.clone())
            .expect("original policy")
            .disposition,
        CalibratedDispositionV1::Selected(id("action.read"))
    );
    let context = compile(value.inputs.context_request.clone()).expect("expected compiled context");
    let candidates =
        build_legal_candidates(value.request.legal_candidates.clone()).expect("candidate set");
    let mut expected_binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: candidates.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let mut prequalified_binding = expected_binding.clone();
    prequalified_binding.context_receipt_digest = digest("context-before-online-compilation");
    let now = wall_clock_ms().expect("clock");
    let (trust, first) = evidence_fixture(&prequalified_binding, now);
    prequalified_binding.selected_candidate_id = id("action.read.alternate");
    let (_, alternate) = evidence_fixture(&prequalified_binding, now);
    let mut legacy = first.clone();
    attest_use(&mut legacy, &expected_binding);
    value.inputs.signed_evaluation = Some(legacy);
    if observation == 1 {
        expected_binding.selected_candidate_id = id("action.read.alternate");
    }
    let observed = Arc::new(Mutex::new(Vec::new()));
    let selected =
        mode.map(|mode| selected_port(vec![first, alternate], Arc::clone(&observed), mode));
    let directory = tempfile::tempdir().expect("directory");
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("independently activated trust");
    let record = cell::live_record(&value);
    let checkpoints = Arc::new(Mutex::new(Vec::new()));
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::clone(&checkpoints);
    let path = directory.path();
    let cell = match slot {
        PolicySlot::Legacy => stage(path, &value, observation, control, capture),
        PolicySlot::BoundDecision => {
            super::cell::support::role::decision(path, &value, observation, control, capture)
        }
        PolicySlot::MixedCohort => super::cell::support::role::cohort::decision(
            path,
            &value,
            observation,
            control,
            capture,
        ),
        PolicySlot::Linked(inputs) => {
            super::cell::support::role::cohort::linked(path, &value, inputs, control, capture)
        }
    };
    let result = runner
        .prepare_cell_for_run_start(
            &record,
            value.request,
            value.inputs,
            cell.scope().clone(),
            cell,
            selected,
        )
        .await;
    ObservedRun {
        result,
        expected_binding,
        observed: observed.lock().expect("observed").clone(),
        checkpoints: checkpoints.lock().expect("checkpoints").clone(),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_cell_output_switches_a_to_b_and_late_signed_evaluation_reaches_ready() {
    for observation in [3, 1] {
        let result = run(observation, Some(ReturnMode::Exact)).await;
        assert_eq!(result.observed, vec![result.expected_binding.clone()]);
        assert_eq!(result.checkpoints.len(), 1);
        let checkpoint = &result.checkpoints[0];
        assert_eq!(
            checkpoint.activation_q24().expect("activation")[0],
            i64::from(observation) * Q24 / 4
        );
        let completed = result
            .result
            .expect("actual Cell, selection, context and independent evaluation");
        assert_eq!(
            completed.policy.request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome else {
            panic!("expected Ready")
        };
        assert_eq!(
            prepared.envelope.decision.decision,
            AdvisoryDecisionV1::Selected {
                candidate_id: result.expected_binding.selected_candidate_id,
                propensity: ProbabilityQ32::ONE,
            }
        );
        assert_eq!(
            prepared.envelope.context_receipt_digest,
            result.expected_binding.context_receipt_digest
        );
        assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn selected_evaluation_rejects_old_candidate_context_and_provider_failure_without_fallback() {
    for (observation, mode) in [
        (1, ReturnMode::WrongCandidate),
        (1, ReturnMode::OldContext),
        (3, ReturnMode::Rejected),
    ] {
        let result = run(observation, Some(mode)).await;
        assert_eq!(result.observed, vec![result.expected_binding]);
        assert_eq!(result.checkpoints.len(), 1);
        assert!(matches!(
            result.result,
            Err(AgentdIntelligenceProductError::Canonical(_))
        ));
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn legacy_prebuilt_a_stays_valid_for_a_and_cannot_follow_cell_selection_to_b() {
    let first = run(/*observation*/ 3, /*mode*/ None).await;
    assert!(first.observed.is_empty());
    assert!(matches!(
        first.result.expect("legacy A").outcome,
        AgentdIntelligenceProductOutcomeV1::Ready(_)
    ));
    let alternate = run(/*observation*/ 1, /*mode*/ None).await;
    assert!(alternate.observed.is_empty());
    assert_eq!(alternate.checkpoints.len(), 1);
    assert!(matches!(
        alternate.result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn bound_decision_reaches_signed_evaluation_for_both_choices_and_keeps_failures() {
    for observation in [3, 1] {
        let run = run_slot(
            observation,
            Some(ReturnMode::Exact),
            PolicySlot::BoundDecision,
        )
        .await;
        assert_eq!(run.observed, vec![run.expected_binding.clone()]);
        assert_eq!(run.checkpoints.len(), 1);
        let Ok(complete) = run.result else {
            panic!("bound decision product")
        };
        let checkpoint = &run.checkpoints[0];
        assert_eq!(
            complete.policy.request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        assert_eq!(
            checkpoint.activation_q24().and_then(|x| x.first()).copied(),
            Some(i64::from(observation) * Q24 / 4)
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = complete.outcome else {
            panic!("ready")
        };
        assert_eq!(
            prepared.envelope.decision.decision,
            AdvisoryDecisionV1::Selected {
                candidate_id: run.expected_binding.selected_candidate_id,
                propensity: ProbabilityQ32::ONE,
            }
        );
        assert_eq!(
            prepared.envelope.context_receipt_digest,
            run.expected_binding.context_receipt_digest
        );
        assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    }
    for mode in [
        ReturnMode::WrongCandidate,
        ReturnMode::OldContext,
        ReturnMode::Rejected,
    ] {
        let outcome = run_slot(
            /*observation*/ 1,
            Some(mode),
            PolicySlot::BoundDecision,
        )
        .await;
        assert_eq!(outcome.observed, vec![outcome.expected_binding]);
        assert_eq!(outcome.checkpoints.len(), 1);
        assert!(matches!(
            outcome.result,
            Err(AgentdIntelligenceProductError::Canonical(_))
        ));
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mixed_cohort_keeps_the_calibrated_action_and_external_evaluation_binding() {
    for observation in [3, 1] {
        let live = run_slot(
            observation,
            Some(ReturnMode::Exact),
            PolicySlot::MixedCohort,
        )
        .await;
        assert_eq!(live.observed, vec![live.expected_binding.clone()]);
        assert_eq!(live.checkpoints.len(), 1);
        let Ok(complete) = live.result else {
            panic!("mixed policy")
        };
        assert_eq!(
            complete.policy.request.state_digest,
            live.checkpoints[0].receipt.checkpoint_after
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = complete.outcome else {
            panic!("ready")
        };
        assert_eq!(
            prepared.envelope.decision.decision,
            AdvisoryDecisionV1::Selected {
                candidate_id: live.expected_binding.selected_candidate_id,
                propensity: ProbabilityQ32::ONE,
            }
        );
        assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    }
    let wrong = run_slot(
        /*observation*/ 1,
        Some(ReturnMode::WrongCandidate),
        PolicySlot::MixedCohort,
    )
    .await;
    assert!(matches!(
        wrong.result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn linked_decision_changes_action_when_each_current_source_changes() {
    let mut states = std::collections::BTreeSet::new();
    for (inputs, expected) in [
        ([3, 3, 3], 3),
        ([1, 3, 3], 1),
        ([3, 1, 3], 1),
        ([3, 3, 1], 1),
    ] {
        let result = run_slot(
            expected,
            Some(ReturnMode::Exact),
            PolicySlot::Linked(inputs),
        )
        .await;
        assert_eq!(result.observed, vec![result.expected_binding.clone()]);
        assert_eq!(result.checkpoints.len(), 1);
        let checkpoint = &result.checkpoints[0];
        assert_eq!(
            checkpoint.activation_q24().and_then(|v| v.first()).copied(),
            Some(i64::from(expected) * Q24 / 4)
        );
        assert!(states.insert(checkpoint.receipt.semantic_request_digest.to_string()));
        let Ok(complete) = result.result else {
            panic!("linked policy")
        };
        assert_eq!(
            complete.policy.request.state_digest,
            checkpoint.receipt.checkpoint_after
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = complete.outcome else {
            panic!("ready")
        };
        assert_eq!(
            prepared.envelope.decision.decision,
            AdvisoryDecisionV1::Selected {
                candidate_id: result.expected_binding.selected_candidate_id,
                propensity: ProbabilityQ32::ONE,
            }
        );
        assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    }
    let wrong = run_slot(
        1,
        Some(ReturnMode::WrongCandidate),
        PolicySlot::Linked([3, 1, 3]),
    )
    .await;
    assert!(matches!(
        wrong.result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
}
