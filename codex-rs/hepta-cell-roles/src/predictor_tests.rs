use super::*;
use crate::LearnedRoleRuntimeErrorV1;
use crate::LearnedRoleRuntimeInputV1;
use crate::LearnedRoleRuntimeOutputV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_transition_model;
use codex_hepta_bellman_operator::predict_transition;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::of_bytes(&[seed])
}

fn context() -> CellAdapterContextV1 {
    CellAdapterContextV1 {
        cell_id: id("cell.predictor.contract"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        scope_digest: digest(/*seed*/ 1),
        role: CellRoleV1::Predictor,
        capability_digest: digest(/*seed*/ 2),
        input_frontier_digest: digest(/*seed*/ 3),
        state_predecessor_digest: digest(/*seed*/ 4),
        resource_receipt_digest: digest(/*seed*/ 5),
        evidence_digest: digest(/*seed*/ 6),
    }
}

fn owner_prediction() -> WorldModelPredictionV1 {
    let samples = [
        ("sample.a", "state.a", -FixedQ32::ONE.raw(), 10),
        ("sample.b", "state.b", 0, 11),
        ("sample.c", "state.b", FixedQ32::ONE.raw(), 12),
    ]
    .into_iter()
    .map(
        |(sample, next_state, outcome, evidence)| WorldModelSampleV1 {
            sample_id: id(sample),
            state_id: id("state.before"),
            action_id: id("action.inspect"),
            next_state_id: id(next_state),
            outcome: FixedQ32::from_raw(outcome),
            evidence_digest: digest(evidence),
        },
    )
    .collect();
    let model = fit_transition_model(id("world.model"), digest(/*seed*/ 13), samples)
        .expect("fit original world model");
    predict_transition(&model, &id("state.before"), &id("action.inspect"))
        .expect("original owner prediction")
}

fn rejects_on_runtime_bridge(prediction: WorldModelPredictionV1, reason: &'static str) {
    let error = PredictorAdapterV1::adapt(&context(), &prediction).expect_err(reason);
    let input = LearnedRoleRuntimeInputV1::Predictor(prediction);
    assert_eq!(
        input.adapt(&context(), b"supplied-successor-state-fixture"),
        Err(LearnedRoleRuntimeErrorV1::Adapter(error))
    );
}

#[test]
fn predictor_accepts_real_owner_output_on_state_bridge() {
    let prediction = owner_prediction();
    assert_eq!(
        prediction
            .branches
            .iter()
            .map(|branch| (branch.count, branch.probability.raw()))
            .collect::<Vec<_>>(),
        vec![(1, 1_431_655_765), (2, 2_863_311_531)]
    );
    let expected = PredictorAdapterV1::adapt(&context(), &prediction).expect("projection");
    let input = LearnedRoleRuntimeInputV1::Predictor(prediction);
    let state = b"supplied-successor-state-fixture";
    let execution = input.adapt(&context(), state).expect("state bridge");
    let mut expected_receipt = expected.receipt.clone();
    expected_receipt.state_successor_digest = Digest32::of_bytes(state);
    assert_eq!(execution.receipt, expected_receipt);
    let expected_output = CellRoleStepV1 {
        result: expected.result,
        receipt: expected_receipt,
    };
    assert_eq!(
        execution.output,
        LearnedRoleRuntimeOutputV1::Predictor(expected_output)
    );
    assert_eq!(execution.receipt.status, CellStepStatusV1::Accepted);
    assert_eq!(execution.receipt.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn predictor_rejects_changed_synthetic_marker_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.synthetic = false;
    rejects_on_runtime_bridge(prediction, "synthetic marker");
}

#[test]
fn predictor_rejects_outcome_above_owner_domain_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.mean_outcome = FixedQ32::from_raw(FixedQ32::ONE.raw() + 1);
    rejects_on_runtime_bridge(prediction, "mean outcome");
}

#[test]
fn predictor_rejects_outcome_below_owner_domain_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.mean_outcome = FixedQ32::from_raw(-FixedQ32::ONE.raw() - 1);
    rejects_on_runtime_bridge(prediction, "mean outcome");
}

#[test]
fn predictor_rejects_zero_branch_count_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.branches[0].count = 0;
    rejects_on_runtime_bridge(prediction, "branch count");
}

#[test]
fn predictor_rejects_duplicate_next_state_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.branches[1].next_state_id = prediction.branches[0].next_state_id.clone();
    rejects_on_runtime_bridge(prediction, "duplicate next state");
}

#[test]
fn predictor_rejects_missing_probability_mass_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.branches[0].probability = ProbabilityQ32::ZERO;
    rejects_on_runtime_bridge(prediction, "probability mass");
}

#[test]
fn predictor_rejects_excess_probability_mass_on_state_bridge() {
    let mut prediction = owner_prediction();
    prediction.branches[0].probability = ProbabilityQ32::ONE;
    rejects_on_runtime_bridge(prediction, "probability mass");
}
