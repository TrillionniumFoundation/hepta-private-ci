use super::*;
use crate::trajectory_head::tests as trajectory;
use crate::*;
use pretty_assertions::assert_eq;

const Q24: i64 = 1 << 24;

pub(crate) fn source_case(
    source_weight: i64, source_bias: i64, lambda_q24: i64,
) -> (trajectory::Fixture, CellHeadLearningDeclarationV1) {
    let mut value = trajectory::fixture("dual-anchor", /*x*/ 0, "left");
    let mut weights = value.head.weights_q24().to_vec();
    let mut bias = value.head.bias_q24().to_vec();
    weights[0] = source_weight;
    bias[0] = source_bias;
    let input_width = value.head.input_width();
    let action_width = value.head.action_width();
    let pin = canonical_cell_head_digest_v1(value.head.cell_id(), value.head.generation(),
        value.head.encoder_digest(), input_width, action_width, &weights, &bias, value.head.abstain_threshold_q24());
    value.head = trajectory::must(CellHeadV1::new(value.head.cell_id().clone(),
        value.head.generation(), value.head.encoder_digest(), pin, input_width, action_width, weights, bias,
        value.head.abstain_threshold_q24()));
    value.contract.prior_digest = trajectory::must(AnchoredHeadPriorV1::from_cell_head(
        &value.head, value.contract.action_ids.clone(), lambda_q24)).digest();
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: trajectory::digest("dual:declared-semantic-fixture"),
        source_head_digest: value.head.head_digest(), contract: value.contract.clone(),
    };
    (value, declaration)
}

/// Actual original native-record constructor with existing explicit fixtures;
/// these are one-hot observations, not a claim of external teacher quality.
pub(crate) fn native_batch(
    template: &trajectory::Fixture, tag: &str, features: &[i64],
) -> TrajectoryHeadBatchV1 {
    let samples = features.iter().enumerate().map(|(index, x)| {
        let mut observed = trajectory::fixture(&format!("{tag}:{index}"), *x, "left");
        observed.head = template.head.clone();
        observed.contract = template.contract.clone();
        observed.sample()
    }).collect::<Vec<_>>();
    trajectory::must(TrajectoryHeadBatchV1::from_samples(&template.contract, &samples))
}

fn attempt() -> CellHeadRuntimeObjectiveAttemptV1 {
    CellHeadRuntimeObjectiveAttemptV1 {
        checks: 1, rows_started: 0, rows_completed: 0, head_evaluations: 0,
        retained_rows_bytes: 0, elapsed_micros: 0,
        result: Err(CellHeadRuntimeObjectiveErrorV1::Binding),
    }
}

fn serving_batch(head: &CellHeadV1, tag: &str, feature: i64) -> SharedFeatureBatchV1 {
    let mut owner = trajectory::must(SharedEncoderOwnerV1::new(
        head.encoder_digest(), head.generation(), trajectory::Echo));
    trajectory::must(owner.encode_for_cells(&SharedEncoderRequestV1 {
        request_id: trajectory::id(tag), encoder_digest: head.encoder_digest(),
        generation: head.generation(),
        input_digest: canonical_shared_encoder_input_digest_v1(&[feature]),
        input_features_q24: vec![feature],
    }, std::slice::from_ref(head.cell_id())))
}

#[test]
fn general_ten_row_counterexample_calls_shared_native_arithmetic_and_serving() {
    let (value, mut declaration) = source_case(/*source_weight*/ 2, /*source_bias*/ 0, Q24);
    declaration.contract.target_units_digest = trajectory::digest("dual:general-raw-numeric-targets");
    let features = [5 * Q24 / 8, -5 * Q24 / 8, Q24 / 4, -Q24 / 4, Q24 / 4,
        -Q24 / 4, Q24 / 4, -Q24 / 4, Q24 / 4, -Q24 / 4];
    let targets = [1, -1, 0, 0, 0, 0, 0, 0, 0, 0];
    let rows = features.iter().zip(targets).enumerate().map(|(i, (x, y))| HeadTrainingRowV1 {
        sample_id: trajectory::digest(&format!("dual:general:{i}")),
        features_q24: vec![*x], targets_q24: vec![y, 0],
    }).collect::<Vec<_>>();
    let statistics = trajectory::must(HeadStatisticsV1::from_rows(declaration.contract.clone(), &rows));
    let candidate = trajectory::must(propose_cell_head_ridge_v1(
        &value.head, &declaration, &statistics, Q24, u64::MAX));
    assert_eq!(&candidate.head().weights_q24()[..2], &[1, 0]);
    assert_eq!(&candidate.head().bias_q24()[..2], &[0, 0]);
    let represented = trajectory::must(cell_head_ridge_q24_objective_change_v1(
        &value.head, &candidate, &statistics, Q24));
    assert_eq!(represented.change_q96(), -11 * Q * Q / 32);
    let mut work = attempt();
    let (old, new, change, _) = trajectory::must(losses_on_rows(
        &value.head, candidate.head(), &rows, Q24, &mut work));
    assert_eq!((old, new, change), (0, 2, 3 * Q * Q));
    assert_eq!((work.rows_started(), work.rows_completed(), work.head_evaluations()), (10, 10, 20));
    for (i, feature) in features.iter().copied().enumerate() {
        let old_batch = serving_batch(&value.head, &format!("dual:old:{i}"), feature);
        let new_batch = serving_batch(candidate.head(), &format!("dual:new:{i}"), feature);
        let old_output = trajectory::must(value.head.evaluate(&old_batch));
        let new_output = trajectory::must(candidate.head().evaluate(&new_batch));
        assert_eq!(old_output.action_logits_q24.as_ref(), &[targets[i], 0]);
        assert_eq!(new_output.action_logits_q24.as_ref(), &[0, 0]);
        assert_eq!(candidate.head().evaluate(&old_batch), Err(CellHeadError::GenerationMismatch));
    }
}

#[test]
fn equal_moments_cannot_replace_actual_rows_or_their_runtime_result_binding() {
    let (value, declaration) = source_case(Q24 / 2, /*source_bias*/ 0, Q24);
    // Same occurrence identities, sum, sum-square and one-hot targets. The
    // actual projection bytes differ and the original batch digest binds them.
    let a = native_batch(&value, "same-moments", &[0, 0, 3, 3]);
    let b = native_batch(&value, "same-moments", &[0, 1, 1, 4]);
    assert_eq!(a.statistics(), b.statistics());
    std::assert_ne!(a.digest(), b.digest());
    let mut left = attempt();
    let mut right = attempt();
    let (loss_a, _, _, _) = trajectory::must(losses_on_rows(
        &value.head, &value.head, a.rows(), Q24, &mut left));
    let (loss_b, _, _, _) = trajectory::must(losses_on_rows(
        &value.head, &value.head, b.rows(), Q24, &mut right));
    assert_eq!((loss_a, loss_b), (4 * Q * Q - 4 * Q + 2, 4 * Q * Q - 4 * Q + 4));
    let candidate = trajectory::must(propose_cell_head_ridge_v1(
        &value.head, &declaration, a.statistics(), Q24, u64::MAX));
    let represented = trajectory::must(cell_head_ridge_q24_objective_change_v1(
        &value.head, &candidate, a.statistics(), Q24));
    assert!(represented.is_strict_decrease());
    let checked_a = check_runtime_objective(&value.head, &candidate, &a, Q24, &represented);
    let checked_b = check_runtime_objective(&value.head, &candidate, &b, Q24, &represented);
    let ra = trajectory::must(checked_a.result().as_ref());
    let rb = trajectory::must(checked_b.result().as_ref());
    assert_eq!(ra.source_data_loss_q48(), loss_a);
    assert_eq!(rb.source_data_loss_q48(), loss_b);
    std::assert_ne!(ra.rows_digest(), rb.rows_digest());
    std::assert_ne!(ra.digest(), rb.digest());
    assert_eq!(ra.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn runtime_binding_failure_does_not_claim_any_row_arithmetic() {
    let (value, declaration) = source_case(/*source_weight*/ 0, /*source_bias*/ 0, Q24);
    let dataset = native_batch(&value, "binding", &[0, Q24]);
    let other = native_batch(&value, "other-source", &[0, Q24]);
    let candidate = trajectory::must(propose_cell_head_ridge_v1(
        &value.head, &declaration, dataset.statistics(), Q24, u64::MAX));
    let represented = trajectory::must(cell_head_ridge_q24_objective_change_v1(
        &value.head, &candidate, dataset.statistics(), Q24));
    let mismatches = [
        check_runtime_objective(&value.head, &candidate, &other, Q24, &represented),
        check_runtime_objective(&value.head, &candidate, &dataset, 2 * Q24, &represented),
        check_runtime_objective(candidate.head(), &candidate, &dataset, Q24, &represented),
    ];
    for checked in mismatches {
        assert_eq!(checked.result(), &Err(CellHeadRuntimeObjectiveErrorV1::Binding));
        assert_eq!((checked.checks(), checked.rows_started(), checked.rows_completed(),
            checked.head_evaluations()), (1, 0, 0, 0));
        assert!(checked.elapsed_micros() > 0);
    }
}
