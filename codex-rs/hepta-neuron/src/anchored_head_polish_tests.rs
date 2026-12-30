use super::*;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use crate::anchored_head_ridge_objective_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn must<T, E: fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn fixture(anchor: Vec<i64>, features: Vec<Vec<i64>>, targets: Vec<Vec<i64>>)
    -> (HeadStatisticsV1, AnchoredHeadPriorV1, Vec<HeadTrainingRowV1>) {
    let width = features[0].len();
    let actions: Vec<_> = (0..targets[0].len())
        .map(|i| must(StableId::new(format!("action-{i}")))).collect();
    let prior = must(AnchoredHeadPriorV1::new(width, actions.clone(), Q, anchor));
    let contract = HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"polish-fixed-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"polish-feature-schema"),
        normalization_digest: Digest32::of_bytes(b"polish-normalization"),
        target_units_digest: Digest32::of_bytes(b"polish-target-units"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: must(Generation::new(/*value*/ 1)),
        feature_width: width,
        action_ids: actions,
    };
    let rows = features.into_iter().zip(targets).enumerate().map(|(i, (features_q24, targets_q24))| {
        HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&(i as u64).to_be_bytes()),
            features_q24,
            targets_q24,
        }
    }).collect::<Vec<_>>();
    (must(HeadStatisticsV1::from_rows(contract, &rows)), prior, rows)
}

// Independent primal loss/residuals from actual input rows, not stored moments.
// These fixtures are small enough for their full numerator to fit i128.
fn primal(rows: &[HeadTrainingRowV1], prior: &AnchoredHeadPriorV1, words: &[i64]) -> (i128, Vec<i128>) {
    let width = prior.feature_width + 1;
    let mut loss = 0;
    let mut residual = vec![0; words.len()];
    for row in rows {
        let features: Vec<_> = row.features_q24.iter().copied().chain([Q]).collect();
        for (action, parameters) in words.chunks_exact(width).enumerate() {
            let error = parameters.iter().zip(&features)
                .map(|(word, feature)| i128::from(*word) * i128::from(*feature))
                .sum::<i128>() - i128::from(row.targets_q24[action]) * i128::from(Q);
            loss += error.pow(2);
            for (i, feature) in features.iter().enumerate() {
                residual[action * width + i] += i128::from(*feature) * error;
            }
        }
    }
    for (i, (word, anchor)) in words.iter().zip(&prior.parameters_q24).enumerate() {
        let difference = i128::from(*word) - i128::from(*anchor);
        let penalty = i128::from(prior.lambda_q24) * i128::from(Q);
        loss += penalty * difference.pow(2);
        residual[i] += penalty * difference;
    }
    (loss, residual)
}

#[test]
fn represented_rounding_loss_is_removed_by_exact_unit_descent() {
    let (statistics, prior, rows) = fixture(vec![1, 0, 0], vec![vec![3 * Q, -3 * Q]], vec![vec![0]]);
    let result = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 16));
    assert_eq!(result.initial_solution.action_parameters_q24, vec![1, 0, 0]);
    assert_eq!(result.action_parameters_q24, vec![0, 0, 0]);
    let original = primal(&rows, &prior, &result.initial_solution.action_parameters_q24);
    let final_value = primal(&rows, &prior, &result.action_parameters_q24);
    assert_eq!((original.0, final_value.0), (9 * i128::from(Q).pow(2), i128::from(Q).pow(2)));
    assert_eq!(result.normal_residual_q72, final_value.1);
    assert_eq!(result.objective_decrease_q96, 8 * (Q as u128).pow(2));
    assert_eq!((result.accepted_unit_steps, result.completed_sweeps, result.coordinatewise_stable, result.edit_squared_l2_q48), (1, 2, true, 1));
    assert_eq!(result.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn feasible_unit_descent_respects_the_exact_anchor_budget() {
    let (statistics, prior, _) = fixture(vec![1, 0, 0], vec![vec![3 * Q, -3 * Q]], vec![vec![0]]);
    let result = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 0, /*maximum_sweeps*/ 16));
    assert_eq!(result.action_parameters_q24, vec![1, 0, 0]);
    assert_eq!((result.accepted_unit_steps, result.completed_sweeps, result.coordinatewise_stable, result.edit_squared_l2_q48, result.objective_decrease_q96), (0, 1, true, 0, 0));
}

#[test]
fn sweep_limit_is_not_reported_as_a_coordinate_stationary_point() {
    let (statistics, prior, _) = fixture(vec![1, 0, 0], vec![vec![3 * Q, -3 * Q]], vec![vec![0]]);
    let limited = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 1));
    let complete = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 2));
    assert_eq!((limited.completed_sweeps, limited.coordinatewise_stable), (1, false));
    assert_eq!((complete.completed_sweeps, complete.coordinatewise_stable), (2, true));
    assert_eq!(limited.action_parameters_q24, complete.action_parameters_q24);
    assert_ne!(limited.candidate_digest, complete.candidate_digest);
}

#[test]
fn actual_rows_verify_exact_residuals_and_bounded_sweep_prefixes() {
    for case in 0_usize..24 {
        let width = 1 + case % 4;
        let actions = 1 + case % 3;
        let anchor = (0..actions * (width + 1)).map(|i| ((i + case) % 5) as i64 - 2).collect();
        let features = (0..5).map(|row| (0..width).map(|column| (((row * 3 + column * 5 + case) % 7) as i64 - 3) * Q).collect()).collect();
        let targets = (0..5).map(|row| (0..actions).map(|action| ((row * 7 + action * 3 + case) % 9) as i64 - 4).collect()).collect();
        let (statistics, prior, rows) = fixture(anchor, features, targets);
        let initial = must(solve_anchored_head_ridge_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 64));
        let initial_loss = primal(&rows, &prior, &initial.action_parameters_q24).0;
        let mut previous_loss = initial_loss;
        for sweeps in [1, 2, 8, 16] {
            let result = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 64, sweeps));
            let (loss, residual) = primal(&rows, &prior, &result.action_parameters_q24);
            assert!(loss <= previous_loss);
            assert_eq!(result.objective_decrease_q96, (initial_loss - loss) as u128);
            assert_eq!(result.normal_residual_q72, residual);
            assert_eq!(result.initial_solution, initial);
            assert!(result.accepted_unit_steps <= usize::from(sweeps) * actions * (width + 1));
            assert!(result.edit_squared_l2_q48 <= 64_u128.pow(2));
            previous_loss = loss;
        }
    }
}

#[test]
fn source_identity_and_declared_meanings_remain_binding() {
    let (statistics, prior, mut rows) = fixture(vec![1, 0, 0], vec![vec![3 * Q, -3 * Q]], vec![vec![0]]);
    rows[0].sample_id = Digest32::of_bytes(b"different-source-event");
    let different = must(HeadStatisticsV1::from_rows(statistics.contract().clone(), &rows));
    let first = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 16));
    let second = must(solve_anchored_head_polished_v1(&different, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 16));
    assert_eq!(first.action_parameters_q24, second.action_parameters_q24);
    assert_ne!(first.candidate_digest, second.candidate_digest);
    let mut wrong_contract = statistics.contract().clone();
    wrong_contract.objective_digest = Digest32::of_bytes(b"different-objective");
    let wrong = must(HeadStatisticsV1::from_rows(wrong_contract, &rows));
    assert_eq!(solve_anchored_head_polished_v1(&wrong, &prior, /*maximum_delta_l2_q24*/ 1, /*maximum_sweeps*/ 16), Err(AnchoredHeadPolishErrorV1::Ridge(AnchoredHeadRidgeErrorV1::ContractMismatch)));
    for sweeps in [0, 17] {
        assert_eq!(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 1, sweeps), Err(AnchoredHeadPolishErrorV1::InvalidSweepLimit));
    }
}

#[test]
fn original_solver_failure_is_preserved_without_an_old_candidate_fallback() {
    let (statistics, prior, _) = fixture(vec![0, 0], vec![vec![0]], vec![vec![Q]]);
    assert_eq!(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 0, /*maximum_sweeps*/ 16), Err(AnchoredHeadPolishErrorV1::Ridge(AnchoredHeadRidgeErrorV1::TrustRegion)));
}

#[test]
fn maximum_width_and_actions_accept_real_bounded_statistics() {
    let bound = MAX_CELL_HEAD_Q24_V1;
    let (statistics, prior, rows) = fixture(vec![bound; 65 * 16], vec![vec![bound; 64], vec![-bound; 64]], vec![vec![bound; 16], vec![-bound; 16]]);
    let result = must(solve_anchored_head_polished_v1(&statistics, &prior, u64::MAX, /*maximum_sweeps*/ 1));
    let original = primal(&rows, &prior, &result.initial_solution.action_parameters_q24);
    let (loss, residual) = primal(&rows, &prior, &result.action_parameters_q24);
    assert_eq!(result.objective_decrease_q96, (original.0 - loss) as u128);
    assert_eq!(result.normal_residual_q72, residual);
    assert!(result.action_parameters_q24.iter().all(|word| (-bound..=bound).contains(word)));
}

#[test]
fn coordinate_stationarity_does_not_claim_global_integer_optimality() {
    let (statistics, prior, rows) = fixture(vec![-3, -3, -2], vec![vec![-3 * Q, -2 * Q]], vec![vec![0]]);
    let result = must(solve_anchored_head_polished_v1(&statistics, &prior, /*maximum_delta_l2_q24*/ 4, /*maximum_sweeps*/ 16));
    assert_eq!(result.initial_solution.action_parameters_q24, vec![0, -1, -3]);
    assert_eq!(result.action_parameters_q24, vec![-1, -1, -3]);
    assert!(result.coordinatewise_stable);
    let local = primal(&rows, &prior, &result.action_parameters_q24).0;
    let better = primal(&rows, &prior, &[0, -2, -3]).0;
    assert_eq!((local, better), (13 * i128::from(Q).pow(2), 12 * i128::from(Q).pow(2)));
}
