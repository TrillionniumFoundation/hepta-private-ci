use super::*;
use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;

fn id(value: &str) -> StableId { StableId::new(value).unwrap() }
fn digest(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }

fn model(rows: &[(&str, i64)]) -> JointWorldModelV1 {
    let samples = rows.iter().enumerate().map(|(i, (next, outcome))| WorldModelSampleV1 {
        sample_id: id(&format!("sample-{i}")), state_id: id("state"), action_id: id("action"),
        next_state_id: id(next), outcome: FixedQ32::from_raw(*outcome),
        evidence_digest: digest(&format!("evidence-{i}")),
    }).collect();
    fit_joint_transition_model(id("model"), digest("dataset"), samples).unwrap()
}

fn target(eta: f64, rows: &[(&str, f64)]) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(id("target"), digest("net-reward-contract"), eta,
        rows.iter().map(|(s, v)| (id(s), *v)).collect()).unwrap()
}

fn call(m: &JointWorldModelV1, t: &FrozenJointEntropicTargetV1)
    -> Result<JointEntropicEstimateV1, JointEntropicError> {
    evaluate_joint_entropic(m, &id("state"), &id("action"), t)
}

fn close(actual: f64, expected: f64) {
    assert!((actual - expected).abs() <= 2e-13 * expected.abs().max(1.0), "{actual} != {expected}");
}

#[test]
fn pairing_changes_risk_and_public_prediction_cannot_mutate_model() {
    let half = FixedQ32::ONE.raw() / 2;
    let a = model(&[("a", half), ("b", -half)]);
    let b = model(&[("a", -half), ("b", half)]);
    let t = target(/*eta*/ 1.0, &[("a", 0.5), ("b", -0.5)]);
    let (ya, yb) = (call(&a, &t).unwrap(), call(&b, &t).unwrap());
    close(ya.value_f64, -1.0_f64.cosh().ln());
    close(yb.value_f64, /*expected*/ 0.0);
    close(ya.tilted_weights_f64[0], 1.0 / (1.0 + 2.0_f64.exp()));
    assert_ne!(ya.source.model_digest, yb.source.model_digest);
    let mut inspection = predict_joint_transition(&a, &id("state"), &id("action")).unwrap();
    inspection.atoms[0].count = 99;
    inspection.atoms[0].outcome = FixedQ32::ZERO;
    assert_eq!(ya, call(&a, &t).unwrap());
}

#[test]
fn constant_translation_small_eta_and_identity_binding() {
    let one = model(&[("a", FixedQ32::ONE.raw() / 4)]);
    let constant = call(&one, &target(/*eta*/ 0.7, &[("a", 2.0)])).unwrap();
    close(constant.value_f64, /*expected*/ 2.25);
    assert_eq!((constant.source.sample_count, constant.tilted_weights_f64), (1, vec![1.0]));
    let two = model(&[("a", 0), ("b", 0)]);
    let t = target(/*eta*/ 0.7, &[("a", 1.0), ("b", 3.0)]);
    assert_eq!(t, target(/*eta*/ 0.7, &[("b", 3.0), ("a", 1.0)]));
    let original = call(&two, &t).unwrap();
    let shifted = call(&two, &target(/*eta*/ 0.7, &[("a", 3.0), ("b", 5.0)])).unwrap();
    close(shifted.value_f64 - original.value_f64, /*expected*/ 2.0);
    assert_ne!(shifted.target_digest, original.target_digest);
    let tiny = call(&two, &target(/*eta*/ 1e-8, &[("a", 1.0), ("b", 3.0)])).unwrap();
    close(tiny.value_f64, 2.0 - 0.5e-8);
    let other = FrozenJointEntropicTargetV1::new(id("target"), digest("other-contract"),
        /*eta*/ 0.7, vec![(id("a"), 1.0), (id("b"), 3.0)]).unwrap();
    let other = call(&two, &other).unwrap();
    assert_eq!(original.value_f64, other.value_f64);
    assert_ne!(original.output_digest, other.output_digest);
    assert_eq!((original.source.synthetic, original.authority, original.numerical_error_bound,
                original.population_error_bound), (true, AuthorityPosture::DENY_ALL, None, None));
}

#[test]
fn three_samples_use_exact_counts_not_q32_projection() {
    let half = FixedQ32::ONE.raw() / 2;
    let m = model(&[("a", 0), ("b", half), ("b", half)]);
    let eta = 2.0 * std::f64::consts::LN_2;
    let result = call(&m, &target(eta, &[("a", 0.0), ("b", 0.0)])).unwrap();
    close(result.value_f64, -(2.0_f64 / 3.0).ln() / eta);
    assert_eq!(result.source.sample_count, 3);
    for q in &result.tilted_weights_f64 { close(*q, /*expected*/ 0.5); }
    let row = predict_joint_transition(&m, &id("state"), &id("action")).unwrap();
    let scale = 4_294_967_296.0;
    let projected_partition = row.atoms[0].probability.raw() as f64 / scale
        + 0.5 * row.atoms[1].probability.raw() as f64 / scale;
    assert!(-projected_partition.ln() / eta - result.value_f64 > 1e-11);
    // In real arithmetic the partition difference is exactly 1/(6*2^32).
}

#[test]
fn target_domain_and_missing_continuation_are_rejected() {
    let new = |eta, entries| FrozenJointEntropicTargetV1::new(
        id("target"), digest("contract"), eta, entries);
    assert_eq!(new(/*eta*/ 1.0, vec![]), Err(JointEntropicError::ContinuationLimit));
    assert_eq!(new(/*eta*/ 1.0, vec![(id("a"), 0.0), (id("a"), 1.0)]),
        Err(JointEntropicError::DuplicateContinuation("a".into())));
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert_eq!(new(/*eta*/ 1.0, vec![(id("a"), value)]),
            Err(JointEntropicError::NonfiniteContinuation));
    }
    assert_eq!(new(/*eta*/ 1.0, vec![(id("a"), 0.0); MAX_COMPATIBILITY_SAMPLES + 1]),
        Err(JointEntropicError::ContinuationLimit));
    for eta in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert_eq!(new(eta, vec![(id("a"), 0.0)]), Err(JointEntropicError::InvalidEta));
    }
    assert_eq!(FrozenJointEntropicTargetV1::new(id("t"), Digest32::ZERO, /*eta*/ 1.0,
        vec![(id("a"), 0.0)]), Err(JointEntropicError::EmptyContractDigest));
    let m = model(&[("a", 0), ("b", 0)]);
    let t = target(/*eta*/ 1.0, &[("a", 0.0)]);
    assert_eq!(call(&m, &t), Err(JointEntropicError::MissingContinuation("b".into())));
    assert_eq!(evaluate_joint_entropic(&m, &id("missing"), &id("action"), &t),
        Err(JointEntropicError::WorldModel(WorldModelError::UnsupportedStateAction)));
}

#[test]
fn numerical_domain_rejects_lost_positive_mass_and_overflow() {
    let m = model(&[("a", 0), ("b", 0)]);
    for (values, eta, reason) in [
        ([0.0, 1000.0], 1.0, "positive weight underflow"),
        ([-f64::MAX, f64::MAX], 1.0, "centered outcome"),
        ([0.0, 2.0], f64::MAX, "entropic exponent"),
        ([0.0, 0.25], f64::from_bits(1), "exponent underflow"),
        ([0.0, 1.0], f64::from_bits(1), "partition perturbation underflow"),
    ] {
        let t = target(eta, &[("a", values[0]), ("b", values[1])]);
        assert_eq!(call(&m, &t), Err(JointEntropicError::NumericalFailure(reason)));
    }
}

#[test]
fn controlled_evaluation_has_the_same_target_and_bounded_work() {
    let m = model(&[("a", 0), ("b", 0)]);
    let t = target(/*eta*/ 0.7, &[("a", 1.0), ("b", 3.0)]);
    let (control, _) = WorkControlV1::new(/*max_duration_millis*/ 60_000, /*max_operations*/ 6).unwrap();
    let expected = call(&m, &t).unwrap();
    assert_eq!(evaluate_joint_entropic_controlled_v1(&m, &id("state"), &id("action"), &t,
        &control).unwrap(), expected);
    let (limited, cancel) = WorkControlV1::new(/*max_duration_millis*/ 60_000, /*max_operations*/ 5).unwrap();
    let attempt = || evaluate_joint_entropic_controlled_v1(
        &m, &id("state"), &id("action"), &t, &limited);
    assert_eq!(attempt(), Err(JointEntropicError::WorkControl(WorkControlError::OperationBudgetExceeded)));
    cancel.cancel();
    assert_eq!(attempt(), Err(JointEntropicError::WorkControl(WorkControlError::Cancelled)));
}
