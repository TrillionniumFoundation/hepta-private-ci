use super::*;
use crate::WorkControlError;
use crate::fit_transition_model;
use codex_hepta_types::FixedQ32;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).expect("valid test id")
}

fn row(name: &str, next: &str, outcome: i64) -> WorldModelSampleV1 {
    WorldModelSampleV1 {
        sample_id: id(name),
        state_id: id("state"),
        action_id: id("action"),
        next_state_id: id(next),
        outcome: FixedQ32::from_raw(outcome),
        evidence_digest: Digest32::of_bytes(name.as_bytes()),
    }
}

fn fit(rows: Vec<WorldModelSampleV1>) -> JointWorldModelV1 {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 100_000,
    )
    .expect("valid limits");
    fit_joint_transition_model_v1(id("model"), Digest32::of_bytes(b"dataset"), rows, &control)
        .expect("valid joint fit")
}

fn squared_continuation_sum(prediction: &JointWorldModelPredictionV1<'_>) -> i128 {
    prediction
        .samples
        .iter()
        .map(|sample| {
            let next = if sample.next_state_id == id("positive") {
                FixedQ32::ONE.raw() / 2
            } else {
                -FixedQ32::ONE.raw() / 2
            };
            let value = i128::from(sample.outcome.raw() + next);
            value * value
        })
        .sum()
}

#[test]
fn joint_law_distinguishes_equal_marginals_with_different_nonlinear_value() {
    let half = FixedQ32::ONE.raw() / 2;
    let correlated = vec![row("a", "positive", half), row("b", "negative", -half)];
    let anticorrelated = vec![row("a", "positive", -half), row("b", "negative", half)];
    let marginal = |rows| {
        fit_transition_model(id("model"), Digest32::of_bytes(b"dataset"), rows)
            .expect("valid marginal fit")
    };
    let first = marginal(correlated.clone());
    let second = marginal(anticorrelated.clone());
    assert_eq!(
        first.estimates[0].mean_outcome,
        second.estimates[0].mean_outcome
    );
    assert_eq!(first.estimates[0].branches, second.estimates[0].branches);
    // Existing digests already bind the pairing. The new numerical interface
    // makes the corresponding joint expectation available to a consumer.
    assert_ne!(first.model_digest, second.model_digest);

    let first = fit(correlated);
    let second = fit(anticorrelated);
    let p = predict_joint_transition_v1(&first, &id("state"), &id("action")).unwrap();
    let q = predict_joint_transition_v1(&second, &id("state"), &id("action")).unwrap();
    let scale = i128::from(FixedQ32::ONE.raw());
    assert_eq!(
        (p.probability_denominator, q.probability_denominator),
        (2, 2)
    );
    assert_eq!(squared_continuation_sum(&p), 2 * scale * scale);
    assert_eq!(squared_continuation_sum(&q), 0);
}

#[test]
fn joint_law_preserves_reward_dispersion_even_for_one_next_state() {
    let half = FixedQ32::ONE.raw() / 2;
    let model = fit(vec![row("a", "same", -half), row("b", "same", half)]);
    let p = predict_joint_transition_v1(&model, &id("state"), &id("action")).unwrap();
    let sum: i128 = p.samples.iter().map(|s| i128::from(s.outcome.raw())).sum();
    let square_sum: i128 = p
        .samples
        .iter()
        .map(|s| i128::from(s.outcome.raw()).pow(2))
        .sum();
    assert_eq!(sum, 0);
    assert_eq!(square_sum, 2 * i128::from(half).pow(2));
    assert_eq!(p.samples.len(), p.probability_denominator as usize);
}

#[test]
fn joint_fit_is_permutation_invariant_and_keeps_exact_thirds() {
    let rows = vec![
        row("c", "next", /*outcome*/ 30),
        row("a", "next", /*outcome*/ 10),
        row("b", "next", /*outcome*/ 20),
    ];
    let first = fit(rows.clone());
    let mut reversed = rows;
    reversed.reverse();
    assert_eq!(first, fit(reversed));
    let p = predict_joint_transition_v1(&first, &id("state"), &id("action")).unwrap();
    let expected = vec![
        row("a", "next", /*outcome*/ 10),
        row("b", "next", /*outcome*/ 20),
        row("c", "next", /*outcome*/ 30),
    ];
    assert_eq!(p.samples, expected.as_slice());
    assert_eq!(p.probability_denominator, 3);
}

#[test]
fn joint_prediction_partitions_actions_and_abstains_on_unsupported_pairs() {
    let mut other = row("b", "other-next", /*outcome*/ 20);
    other.action_id = id("other-action");
    let model = fit(vec![other.clone(), row("a", "next", /*outcome*/ 10)]);
    let p = predict_joint_transition_v1(&model, &id("state"), &id("other-action")).unwrap();
    assert_eq!(p.samples, &[other]);
    assert!(p.synthetic);
    assert!(!p.authority.grants_any());
    assert_eq!(
        predict_joint_transition_v1(&model, &id("absent"), &id("action")),
        Err(WorldModelError::UnsupportedStateAction)
    );
}

#[test]
fn joint_fit_extends_the_operation_budget_and_observes_cancellation() {
    let rows = vec![
        row("a", "next", /*outcome*/ 10),
        row("b", "next", /*outcome*/ 20),
        row("c", "next", /*outcome*/ 30),
    ];
    let run = |control: &WorkControlV1| {
        fit_joint_transition_model_v1(
            id("model"),
            Digest32::of_bytes(b"dataset"),
            rows.clone(),
            control,
        )
    };
    let (short, _) = WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 4,
    )
    .unwrap();
    // Four units admit the legacy three-row/one-group fit, but not the three
    // additional retained rows. Returning a partially built model is forbidden.
    assert_eq!(
        run(&short),
        Err(WorldModelError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    let (enough, cancel) = WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 7,
    )
    .unwrap();
    assert!(run(&enough).is_ok());
    cancel.cancel();
    assert_eq!(
        run(&enough),
        Err(WorldModelError::WorkControl(WorkControlError::Cancelled))
    );
}

#[test]
fn joint_fit_preserves_existing_row_validation() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 100,
    )
    .unwrap();
    let first = row("a", "next", /*outcome*/ 0);
    let mut second = row("b", "next", /*outcome*/ 0);
    second.evidence_digest = first.evidence_digest;
    assert_eq!(
        fit_joint_transition_model_v1(
            id("model"),
            Digest32::of_bytes(b"dataset"),
            vec![first, second],
            &control
        ),
        Err(WorldModelError::DuplicateEvidence)
    );
}
