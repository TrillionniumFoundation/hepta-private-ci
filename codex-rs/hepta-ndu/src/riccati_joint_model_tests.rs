use codex_hepta_bellman_operator::JointWorldModelPredictionV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::CountedRiccatiContextV1;
use super::JOINT_COUNTED_PREDICTION_COPY_WORK_V1;
use super::JointCountedContinuationV1;
use super::JointCountedErrorV1;
use super::JointCountedReceiptV1;
use super::JointCountedRequestV1;
use super::RiccatiErrorV1;
use super::RiccatiIntervalV1;
use super::evaluate_joint_counted_riccati_v1;

const Q: i64 = 1_i64 << 32;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("joint-counted fixture failed: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

fn request_for(prediction: &JointWorldModelPredictionV1) -> JointCountedRequestV1 {
    let context = CountedRiccatiContextV1 {
        objective_digest: Digest32::of_bytes(b"declared-objective"),
        units_digest: Digest32::of_bytes(b"declared-units"),
        conditional_law_digest: prediction.estimate_digest,
        source_counts_digest: prediction.model_digest,
        continuation_digest: Digest32::of_bytes(b"declared-complete-terminal-values"),
        preference_digest: Digest32::of_bytes(b"declared-held-preferences"),
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock: 2,
        deadline: 11,
        accumulated_cost_q32: FixedQ32::from_raw(Q / 8),
    };
    JointCountedRequestV1 {
        model_id: prediction.model_id.clone(),
        dataset_digest: prediction.dataset_digest,
        state_id: prediction.state_id.clone(),
        action_id: prediction.action_id.clone(),
        continuations: prediction
            .atoms
            .iter()
            .map(|atom| JointCountedContinuationV1 {
                next_state_id: atom.next_state_id.clone(),
                outcome: atom.outcome,
                value: checked(RiccatiIntervalV1::point(FixedQ32::from_raw(
                    if atom.outcome.raw() < 0 { -Q } else { 0 },
                ))),
                child_clock: context.clock,
                child_accumulated_cost_q32: context.accumulated_cost_q32,
                evidence_digest: Digest32::of_bytes(b"declared-continuation-source"),
            })
            .collect(),
        context,
        duration: 0,
        terminal_fee_q32: FixedQ32::ZERO,
    }
}

fn fixture(tag: &str) -> (JointWorldModelV1, JointCountedRequestV1) {
    let samples = (0..3)
        .map(|i| WorldModelSampleV1 {
            sample_id: id(&format!("{tag}-{i}")),
            state_id: id("state"),
            action_id: id("action"),
            next_state_id: id("same-next-state"),
            outcome: FixedQ32::from_raw(if i < 2 { -Q } else { Q }),
            evidence_digest: Digest32::of_bytes(format!("{tag}-evidence-{i}").as_bytes()),
        })
        .collect();
    let model = checked(fit_joint_transition_model(
        id("model"),
        Digest32::of_bytes(b"declared-dataset"),
        samples,
    ));
    let prediction = checked(predict_joint_transition(
        &model,
        &id("state"),
        &id("action"),
    ));
    (model, request_for(&prediction))
}

fn control(max_operations: u64) -> WorkControlV1 {
    checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        max_operations,
    ))
    .0
}

fn evaluate_once(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
) -> Result<JointCountedReceiptV1, JointCountedErrorV1> {
    let limits = control(/*max_operations*/ 20_000_000);
    let mut work = 0;
    evaluate_joint_counted_riccati_v1(model, request, &limits, &mut work)
}

#[test]
fn immutable_model_retains_joint_counts_and_does_not_add_outcome_to_value() {
    let (model, request) = fixture("source");
    let original = checked(predict_joint_transition(
        &model,
        &request.state_id,
        &request.action_id,
    ));
    let mut detached = original.clone();
    detached.sample_count = 99;
    detached.atoms[0].sources.clear();
    detached.atoms[0].count = 99;
    let mut work = 7;
    let receipt = checked(evaluate_joint_counted_riccati_v1(
        &model,
        &request,
        &control(/*max_operations*/ 20_000_000),
        &mut work,
    ));
    assert_eq!(receipt.prediction, original);
    assert_ne!(receipt.prediction, detached);
    assert_eq!(
        (
            receipt.numeric.sample_count,
            receipt.numeric.atoms,
            receipt.numeric.mean_lower_q32_numerator,
            receipt.numeric.mean_upper_q32_numerator,
            receipt.numeric.value,
            receipt.numeric.authority
        ),
        (
            3,
            2,
            -2 * i128::from(Q),
            -2 * i128::from(Q),
            RiccatiIntervalV1 {
                lower: FixedQ32::from_raw(/*raw*/ -2_863_311_531),
                upper: FixedQ32::from_raw(/*raw*/ -2_863_311_530)
            },
            AuthorityPosture::DENY_ALL
        )
    );
    assert_eq!(
        receipt
            .service
            .children
            .iter()
            .map(|row| row.count)
            .collect::<Vec<_>>(),
        vec![2, 1]
    );
    assert_eq!(
        (
            receipt.charged_work_units,
            receipt.cumulative_work_units,
            work
        ),
        (
            JOINT_COUNTED_PREDICTION_COPY_WORK_V1 + 6637,
            JOINT_COUNTED_PREDICTION_COPY_WORK_V1 + 6644,
            JOINT_COUNTED_PREDICTION_COPY_WORK_V1 + 6644
        )
    );
}

#[test]
fn requires_exactly_one_canonical_continuation_per_observed_joint_atom() {
    let (model, request) = fixture("mapping");
    let original = model.clone();
    for variant in 0..4 {
        let mut invalid = request.clone();
        match variant {
            0 => invalid.continuations.truncate(/*len*/ 1),
            1 => invalid.continuations.push(invalid.continuations[0].clone()),
            2 => invalid.continuations.swap(/*a*/ 0, /*b*/ 1),
            3 => invalid.continuations[0].outcome = FixedQ32::from_raw(-Q + 1),
            _ => unreachable!(),
        }
        assert_eq!(
            evaluate_once(&model, &invalid),
            Err(JointCountedErrorV1::ContinuationMapping)
        );
    }
    assert_eq!(model, original);
}

#[test]
fn binds_model_dataset_estimate_and_every_continuation_evidence() {
    let (model, request) = fixture("identity");
    for variant in 0..5 {
        let mut invalid = request.clone();
        let changed = Digest32::of_bytes(b"not-the-fitted-source");
        let expected = match variant {
            0 => {
                invalid.model_id = id("other-model");
                JointCountedErrorV1::ModelBinding
            }
            1 => {
                invalid.dataset_digest = changed;
                JointCountedErrorV1::ModelBinding
            }
            2 => {
                invalid.context.source_counts_digest = changed;
                JointCountedErrorV1::ModelBinding
            }
            3 => {
                invalid.context.conditional_law_digest = changed;
                JointCountedErrorV1::ModelBinding
            }
            4 => {
                invalid.continuations[0].evidence_digest = Digest32::ZERO;
                JointCountedErrorV1::MissingEvidence
            }
            _ => unreachable!(),
        };
        assert_eq!(evaluate_once(&model, &invalid), Err(expected));
    }
}

#[test]
fn retains_clock_cost_checks_and_never_subtracts_terminal_fee_again() {
    let (model, request) = fixture("clock");
    let original = checked(evaluate_once(&model, &request));
    let mut invalid = request.clone();
    invalid.continuations[0].child_clock += 1;
    assert_eq!(
        evaluate_once(&model, &invalid),
        Err(JointCountedErrorV1::Numeric(RiccatiErrorV1::Clock))
    );
    invalid = request.clone();
    invalid.continuations[0].child_accumulated_cost_q32 = FixedQ32::ZERO;
    assert_eq!(
        evaluate_once(&model, &invalid),
        Err(JointCountedErrorV1::Numeric(RiccatiErrorV1::Cost))
    );
    let mut declared = request;
    declared.terminal_fee_q32 = FixedQ32::from_raw(Q / 16);
    for child in &mut declared.continuations {
        child.child_accumulated_cost_q32 = FixedQ32::from_raw(3 * Q / 16);
    }
    let changed = checked(evaluate_once(&model, &declared));
    assert_eq!(changed.numeric.value, original.numeric.value);
    assert_ne!(
        changed.numeric.evidence_digest,
        original.numeric.evidence_digest
    );
}

#[test]
fn cancellation_and_clone_reservation_fail_before_even_unsupported_prediction() {
    let (model, mut request) = fixture("control");
    request.action_id = id("unsupported");
    let mut work = 0;
    assert_eq!(
        evaluate_joint_counted_riccati_v1(
            &model,
            &request,
            &control(JOINT_COUNTED_PREDICTION_COPY_WORK_V1),
            &mut work,
        ),
        Err(JointCountedErrorV1::Work(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    assert_eq!(work, 1);
    let (cancelled, handle) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 20_000_000,
    ));
    handle.cancel();
    assert_eq!(
        evaluate_joint_counted_riccati_v1(&model, &request, &cancelled, &mut work),
        Err(JointCountedErrorV1::Work(WorkControlError::Cancelled))
    );
    assert_eq!(work, 1);
    assert_eq!(
        evaluate_once(&model, &request),
        Err(JointCountedErrorV1::Model(
            WorldModelError::UnsupportedStateAction
        ))
    );
}

#[test]
fn repeated_calls_keep_prior_charges_and_failure_does_not_reset_counter() {
    let (model, request) = fixture("cumulative");
    let expected = JOINT_COUNTED_PREDICTION_COPY_WORK_V1 + 6637;
    let limits = control(expected + 1);
    let mut work = 0;
    let first = checked(evaluate_joint_counted_riccati_v1(
        &model, &request, &limits, &mut work,
    ));
    assert_eq!(first.cumulative_work_units, expected);
    assert_eq!(
        evaluate_joint_counted_riccati_v1(&model, &request, &limits, &mut work),
        Err(JointCountedErrorV1::Work(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    assert_eq!(work, expected + 1);
    let mut overflow = u64::MAX;
    assert_eq!(
        evaluate_joint_counted_riccati_v1(&model, &request, &limits, &mut overflow),
        Err(JointCountedErrorV1::Arithmetic)
    );
    assert_eq!(overflow, u64::MAX);
}

#[test]
fn different_original_sources_change_evidence_without_changing_numeric_value() {
    let (left, left_request) = fixture("left");
    let (right, right_request) = fixture("right");
    let a = checked(evaluate_once(&left, &left_request));
    let b = checked(evaluate_once(&right, &right_request));
    assert_eq!(a.numeric.value, b.numeric.value);
    assert_ne!(a.prediction.model_digest, b.prediction.model_digest);
    assert_ne!(a.numeric.evidence_digest, b.numeric.evidence_digest);
}

#[test]
fn accepts_all_original_sample_and_atom_caps_without_reweighting() {
    let samples = (0..16_384)
        .map(|i| WorldModelSampleV1 {
            sample_id: id(&format!("sample-{i}")),
            state_id: id("state"),
            action_id: id("action"),
            next_state_id: id(&format!("next-{}", i / 16)),
            outcome: FixedQ32::ZERO,
            evidence_digest: Digest32::of_bytes(format!("evidence-{i}").as_bytes()),
        })
        .collect();
    let model = checked(fit_joint_transition_model(
        id("full-model"),
        Digest32::of_bytes(b"full-dataset"),
        samples,
    ));
    let prediction = checked(predict_joint_transition(
        &model,
        &id("state"),
        &id("action"),
    ));
    let mut request = request_for(&prediction);
    request.context.clock = 0;
    request.context.preference_axes_q32 = [FixedQ32::from_raw(-Q); 2];
    request.duration = 9;
    for child in &mut request.continuations {
        child.child_clock = 9;
    }
    let receipt = checked(evaluate_once(&model, &request));
    assert_eq!(receipt.prediction, prediction);
    assert_eq!(
        (
            receipt.numeric.sample_count,
            receipt.numeric.atoms,
            receipt.numeric.value
        ),
        (
            16_384,
            1024,
            checked(RiccatiIntervalV1::point(FixedQ32::ZERO))
        )
    );
    assert!(
        receipt
            .service
            .children
            .iter()
            .all(|child| child.count == 16)
    );
    assert_eq!(
        (
            receipt.numeric.projected_child_clock,
            receipt.numeric.series_terms,
            receipt.numeric.exponent_numerator_q38
        ),
        (9, 40, 54 * Q as u64)
    );
}

#[path = "riccati_joint_model_sized_tests.rs"]
mod sized;
