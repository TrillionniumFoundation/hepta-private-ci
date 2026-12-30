use super::*;
use pretty_assertions::assert_eq;
use crate::CellHeadQ24ObjectiveChangeV1;
use crate::CellHeadQ24ObjectiveErrorV1;
use crate::cell_head_ridge_q24_objective_change_v1;

fn numerical_fixture(
    width: usize,
    actions: usize,
    anchor: Vec<i64>,
    features: Vec<Vec<i64>>,
    targets: Vec<Vec<i64>>,
) -> (Fixture, Vec<HeadTrainingRowV1>) {
    let mut value = fixture(/*target_scale*/ 0);
    let mut weights = vec![0; (actions + 2) * width];
    let mut bias = vec![0; actions + 2];
    bias[actions] = Q / 4;
    bias[actions + 1] = Q / 8;
    for (action, row) in anchor.chunks_exact(width + 1).enumerate() {
        weights[action * width..(action + 1) * width].copy_from_slice(&row[..width]);
        bias[action] = row[width];
    }
    let digest = canonical_cell_head_digest_v1(
        value.source.cell_id(), value.source.generation(), value.source.encoder_digest(),
        width, actions, &weights, &bias, Q / 2,
    );
    value.source = must(CellHeadV1::new(
        value.source.cell_id().clone(), value.source.generation(), value.source.encoder_digest(),
        digest, width, actions, weights, bias, Q / 2,
    ));
    let action_ids = (0..actions).map(|i| id(&format!("strict:action-{i}"))).collect::<Vec<_>>();
    let prior = must(AnchoredHeadPriorV1::from_cell_head(&value.source, action_ids.clone(), Q));
    let contract = &mut value.declaration.contract;
    contract.feature_width = width;
    contract.action_ids = action_ids;
    contract.prior_digest = prior.digest();
    value.declaration.source_head_digest = digest;
    let rows = features.into_iter().zip(targets).enumerate().map(|(i, (features_q24, targets_q24))| {
        HeadTrainingRowV1 {
            sample_id: pin(&format!("strict:row-{i}")), features_q24, targets_q24,
        }
    }).collect::<Vec<_>>();
    value.statistics = must(HeadStatisticsV1::from_rows(value.declaration.contract.clone(), &rows));
    value.binding.action_row_parameters = (0..actions)
        .map(|i| id(&format!("strict:action-row-with-bias-{i}"))).collect();
    value.binding.dataset_bytes = rows.len() as u64 * ((width + actions) as u64 * 8 + 32);
    value.request.dataset_bytes = value.binding.dataset_bytes;
    value.request.budget.maximum_dataset_bytes = value.binding.dataset_bytes;
    value.request.trainable_parameters = value.binding.action_row_parameters.clone();
    value.request.trainable_mask_digest = mask(&value.request.trainable_parameters);
    (value, rows)
}

enum Mode { Legacy, Strict }

fn port_for(value: &Fixture, mode: Mode) -> CellHeadRidgeUpdatePortV1<'_> {
    let solver = CellHeadUpdateSolverV1 { lambda_q24: Q, maximum_delta_l2_q24: u64::MAX };
    if matches!(mode, Mode::Strict) {
        must(CellHeadRidgeUpdatePortV1::new_strict_q24(
            &value.source, &value.declaration, &value.statistics, value.binding.clone(), solver,
        ))
    } else {
        must(CellHeadRidgeUpdatePortV1::new(
            &value.source, &value.declaration, &value.statistics, value.binding.clone(), solver,
        ))
    }
}

fn checked<'p>(port: &'p CellHeadRidgeUpdatePortV1<'_>) -> &'p CellHeadQ24ObjectiveChangeV1 {
    port.last_attempt_cost().expect("actual attempt").objective_check.as_ref()
        .expect("actual objective check").as_ref().expect("verified objective")
}

// Independent per-row primal calculation, using actual head words and raw
// training rows rather than Gram/RHS, the solve residual, or the gate formula.
fn primal(head: &CellHeadV1, source: &CellHeadV1, rows: &[HeadTrainingRowV1], lambda_q24: i64) -> i128 {
    let width = source.input_width();
    let mut value = 0_i128;
    for row in rows {
        for action in 0..source.action_width() {
            let error = head.weights_q24()[action * width..(action + 1) * width].iter()
                .zip(&row.features_q24).map(|(word, feature)| i128::from(*word) * i128::from(*feature))
                .sum::<i128>() + i128::from(head.bias_q24()[action] - row.targets_q24[action]) * i128::from(Q);
            value += error.pow(2);
        }
    }
    for action in 0..source.action_width() {
        for coordinate in 0..=width {
            let (after, before) = if coordinate == width {
                (head.bias_q24()[action], source.bias_q24()[action])
            } else {
                (head.weights_q24()[action * width + coordinate], source.weights_q24()[action * width + coordinate])
            };
            value += i128::from(lambda_q24) * i128::from(Q)
                * (i128::from(after) - i128::from(before)).pow(2);
        }
    }
    value
}

#[test]
fn single_generation_rounding_increase_returns_no_update_with_actual_cost() {
    let (value, rows) = numerical_fixture(
        /*width*/ 1, /*actions*/ 1, vec![0, 0], vec![vec![0], vec![Q], vec![2 * Q]],
        vec![vec![-1], vec![0], vec![1]],
    );
    let mut legacy = port_for(&value, Mode::Legacy);
    let original = receipt(must(legacy.propose(&value.request)));
    let candidate = legacy.retained_candidate(&original).expect("original represented ridge candidate");
    assert_eq!(candidate.candidate().head().weights_q24()[0], 1);
    assert_eq!(candidate.candidate().head().bias_q24()[0], 0);
    assert_eq!(primal(&value.source, &value.source, &rows, Q), 2 * i128::from(Q).pow(2));
    assert_eq!(primal(candidate.candidate().head(), &value.source, &rows, Q), 4 * i128::from(Q).pow(2));
    let mut strict = port_for(&value, Mode::Strict);
    assert_eq!(must(strict.propose(&value.request)), CellUpdateOutcomeV1::NoUpdate);
    assert_eq!(checked(&strict).change_q96(), 2 * i128::from(Q).pow(2));
    assert_eq!(strict.last_attempt_cost().expect("cost").solver_invocations, 1);
    assert_eq!(strict.last_attempt_cost().expect("cost").objective_checks, 1);
    assert!(strict.prepared.is_none());
    assert_eq!(checked(&strict).authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn changed_but_equal_objective_is_also_no_update() {
    let (value, rows) = numerical_fixture(/*width*/ 1, /*actions*/ 1, vec![0, 1], vec![vec![0]], vec![vec![0]]);
    let mut legacy = port_for(&value, Mode::Legacy);
    let original = receipt(must(legacy.propose(&value.request)));
    let candidate = legacy.retained_candidate(&original).expect("changed rounded candidate");
    assert_eq!(candidate.candidate().head().bias_q24()[0], 0);
    assert_eq!(primal(candidate.candidate().head(), &value.source, &rows, Q),
        primal(&value.source, &value.source, &rows, Q));
    let mut strict = port_for(&value, Mode::Strict);
    assert_eq!(must(strict.propose(&value.request)), CellUpdateOutcomeV1::NoUpdate);
    assert_eq!(checked(&strict).change_q96(), 0);
    assert_eq!(strict.last_attempt_cost().expect("cost").objective_checks, 1);
}

#[test]
fn strict_candidate_keeps_original_payload_but_binds_mode_and_replays_no_new_gain() {
    let (value, rows) = numerical_fixture(
        /*width*/ 1, /*actions*/ 2, vec![0, 0, 0, 0], vec![vec![0], vec![Q]],
        vec![vec![Q, 0], vec![2 * Q, 0]],
    );
    let mut legacy = port_for(&value, Mode::Legacy);
    let left = receipt(must(legacy.propose(&value.request)));
    let original = legacy.retained_candidate(&left).expect("legacy").clone();
    let mut strict = port_for(&value, Mode::Strict);
    let right = receipt(must(strict.propose(&value.request)));
    let retained = strict.retained_candidate(&right).expect("strict").clone();
    let change = retained.q24_objective_change().expect("negative objective proof");
    assert!(change.is_strict_decrease());
    assert_eq!(change.change_q96(), primal(retained.candidate().head(), &value.source, &rows, Q)
        - primal(&value.source, &value.source, &rows, Q));
    assert_eq!(retained.payload(), original.payload());
    std::assert_ne!(retained.binding_digest(), original.binding_digest());
    assert!(original.q24_objective_change().is_none());
    assert_eq!(change.contract_digest(), must(value.declaration.contract.digest()));
    assert_eq!(change.statistics_digest(), must(value.statistics.digest()));
    assert_eq!(change.source_head_digest(), value.source.head_digest());
    assert_eq!(change.candidate_head_digest(), retained.candidate().head().head_digest());
    assert_eq!(change.candidate_digest(), retained.candidate().candidate_digest());
    let loaded = must(LoadedCellHeadPayloadV1::from_payload(retained.payload(), right.candidate_artifact_digest));
    assert_eq!(loaded.head(), retained.candidate().head());
    assert_eq!(receipt(must(strict.propose(&value.request))), right);
    assert_eq!(strict.last_attempt_cost().expect("retry").solver_invocations, 0);
    assert_eq!(strict.last_attempt_cost().expect("retry").objective_checks, 0);
    assert_eq!(checked(&strict), change);
    assert!(strict.last_attempt_cost().expect("retry").replayed_receipt);
    let mut altered = value.request.clone();
    altered.budget.maximum_steps += 1;
    assert_eq!(strict.propose(&altered), Err(CellExecutionError::OperationConflict));
    assert_eq!(strict.last_attempt_cost().expect("conflict").objective_checks, 0);
    assert!(strict.last_attempt_cost().expect("conflict").objective_check.is_none());
    assert_eq!(strict.retained_candidate(&right), Some(&retained));
}

#[test]
fn exact_change_matches_independent_primal_rows_with_multiple_actions_and_fractional_features() {
    for case in 0..24_usize {
        let width = 1 + case % 4;
        let actions = 1 + case % 3;
        let anchor = (0..actions * (width + 1)).map(|i| ((i + case) % 5) as i64 - 2).collect();
        let features = (0..5).map(|row| (0..width).map(|column|
            (((row * 3 + column * 5 + case) % 7) as i64 - 3) * Q + 1).collect()).collect();
        let targets = (0..5).map(|row| (0..actions).map(|action|
            ((row * 7 + action * 3 + case) % 9) as i64 - 4).collect()).collect();
        let (mut value, rows) = numerical_fixture(width, actions, anchor, features, targets);
        let lambda_q24 = [Q / 2, Q, 3 * Q][case % 3];
        let prior = must(AnchoredHeadPriorV1::from_cell_head(
            &value.source, value.declaration.contract.action_ids.clone(), lambda_q24,
        ));
        value.declaration.contract.prior_digest = prior.digest();
        value.statistics = must(HeadStatisticsV1::from_rows(value.declaration.contract.clone(), &rows));
        let candidate = must(propose_cell_head_ridge_v1(
            &value.source, &value.declaration, &value.statistics, lambda_q24, u64::MAX,
        ));
        let change = must(cell_head_ridge_q24_objective_change_v1(
            &value.source, &candidate, &value.statistics, lambda_q24,
        ));
        assert_eq!(change.change_q96(), primal(candidate.head(), &value.source, &rows, lambda_q24)
            - primal(&value.source, &value.source, &rows, lambda_q24));
        let mut port = must(CellHeadRidgeUpdatePortV1::new_strict_q24(
            &value.source, &value.declaration, &value.statistics, value.binding.clone(),
            CellHeadUpdateSolverV1 { lambda_q24, maximum_delta_l2_q24: u64::MAX },
        ));
        let outcome = must(port.propose(&value.request));
        assert_eq!(matches!(outcome, CellUpdateOutcomeV1::Candidate(_)), change.is_strict_decrease());
        assert_eq!(checked(&port), &change);
    }
}

#[test]
fn actual_candidate_contract_prior_generation_and_source_statistics_stay_pinned() {
    let (value, mut rows) = numerical_fixture(/*width*/ 1, /*actions*/ 1, vec![0, 0], vec![vec![Q]], vec![vec![Q]]);
    let candidate = must(propose_cell_head_ridge_v1(&value.source, &value.declaration, &value.statistics, Q, u64::MAX));
    assert_eq!(cell_head_ridge_q24_objective_change_v1(&value.source, &candidate, &value.statistics, 2 * Q),
        Err(CellHeadQ24ObjectiveErrorV1::Binding));
    rows[0].sample_id = pin("strict:other-actual-source");
    let different = must(HeadStatisticsV1::from_rows(value.declaration.contract.clone(), &rows));
    assert_eq!(cell_head_ridge_q24_objective_change_v1(&value.source, &candidate, &different, Q),
        Err(CellHeadQ24ObjectiveErrorV1::Binding));
    assert_eq!(cell_head_ridge_q24_objective_change_v1(candidate.head(), &candidate, &value.statistics, Q),
        Err(CellHeadQ24ObjectiveErrorV1::Binding));
    let second = must(propose_cell_head_ridge_v1(&value.source, &value.declaration, &different, Q, u64::MAX));
    let first_change = must(cell_head_ridge_q24_objective_change_v1(&value.source, &candidate, &value.statistics, Q));
    let second_change = must(cell_head_ridge_q24_objective_change_v1(&value.source, &second, &different, Q));
    assert_eq!(first_change.change_q96(), second_change.change_q96());
    std::assert_ne!(first_change.digest(), second_change.digest());
}

#[test]
fn strict_budget_preflight_does_not_claim_a_solve_or_objective_check() {
    let value = fixture(Q);
    let mut port = port_for(&value, Mode::Strict);
    let mut requests = vec![value.request.clone(); 4];
    requests[0].budget.maximum_steps = 0;
    requests[1].budget.maximum_dataset_bytes = value.binding.dataset_bytes - 1;
    requests[2].budget.maximum_working_bytes = port.working_bytes_upper_bound(&value.request) - 1;
    requests[3].budget.maximum_elapsed_micros = 0;
    for request in requests {
        assert!(port.propose(&request).is_err());
        let cost = port.last_attempt_cost().expect("denied attempt");
        assert_eq!(cost.solver_invocations, 0);
        assert_eq!(cost.objective_checks, 0);
        assert!(cost.objective_check.is_none());
    }
}

#[test]
fn checked_objective_capacity_failure_retains_actual_solver_and_verification_cost() {
    let bound = crate::MAX_CELL_HEAD_Q24_V1;
    let (value, _) = numerical_fixture(
        /*width*/ 8, /*actions*/ 1, vec![bound; 9], vec![vec![bound; 8]; 16_384], vec![vec![0]; 16_384],
    );
    let mut port = port_for(&value, Mode::Strict);
    assert_eq!(port.propose(&value.request), Err(CellExecutionError::CapacityExceeded));
    let cost = port.last_attempt_cost().expect("failed numerical work cost");
    assert_eq!(cost.solver_invocations, 1);
    assert_eq!(cost.objective_checks, 1);
    assert_eq!(cost.objective_check, Some(Err(CellHeadQ24ObjectiveErrorV1::ArithmeticOverflow)));
    assert!(cost.elapsed_micros > 0);
    assert!(port.prepared.is_none());
}
