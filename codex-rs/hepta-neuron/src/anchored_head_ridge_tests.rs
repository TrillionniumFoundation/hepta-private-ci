use super::*;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn must<T, E: fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn fixture() -> (
    HeadLearningContractV1,
    AnchoredHeadPriorV1,
    Vec<HeadTrainingRowV1>,
) {
    let actions = ["add", "remove"].map(|id| must(StableId::new(id))).to_vec();
    let prior = must(AnchoredHeadPriorV1::new(
        /*feature_width*/ 2,
        actions.clone(),
        Q,
        vec![Q / 4, -Q / 2, 3 * Q / 4, -Q, Q / 2, 0],
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"fixed-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"two-feature-layout"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"action-utility:q24"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: must(Generation::new(/*value*/ 1)),
        feature_width: 2,
        action_ids: actions,
    };
    let inputs = [[-1, 0], [0, 1], [2, -1], [1, 2]];
    let targets = [[1, 2], [2, -1], [3, 0], [-1, 3]];
    let rows = inputs
        .iter()
        .zip(targets)
        .enumerate()
        .map(|(i, (x, y))| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&(i as u64).to_be_bytes()),
            features_q24: x.iter().map(|v| v * Q).collect(),
            targets_q24: y.iter().map(|v| v * Q).collect(),
        })
        .collect();
    (contract, prior, rows)
}

#[test]
fn merged_solver_equals_centralized_and_independent_rational_oracle() {
    let (contract, prior, rows) = fixture();
    let left = must(HeadStatisticsV1::from_rows(contract.clone(), &rows[..2]));
    let right = must(HeadStatisticsV1::from_rows(contract.clone(), &rows[2..]));
    let merged = must(left.merge_exact(&right));
    let centralized = must(HeadStatisticsV1::from_rows(contract, &rows));
    let solution = must(solve_anchored_head_ridge_v1(&merged, &prior, 8 * Q as u64));
    assert_eq!(
        solution,
        must(solve_anchored_head_ridge_v1(
            &centralized,
            &prior,
            8 * Q as u64
        ))
    );
    // Independent exact Gaussian elimination gives [149/756, -172/189, 155/108,
    // -34/189, 229/378, 17/27]; each is rounded to the nearest Q24 word.
    assert_eq!(
        solution.action_parameters_q24,
        vec![
            3_306_621,
            -15_268_154,
            24_078_412,
            -3_018_124,
            10_163_975,
            10_563_432
        ]
    );
    assert!(solution.maximum_relative_solve_residual < 1e-14);
    assert!(solution.normal_residual_q72.iter().any(|x| *x != 0));
}

#[test]
fn prior_and_objective_substitution_fail_before_solving() {
    let (mut contract, prior, rows) = fixture();
    contract.objective_digest = Digest32::of_bytes(b"different-loss");
    let wrong = must(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    assert_eq!(
        solve_anchored_head_ridge_v1(&wrong, &prior, u64::MAX),
        Err(AnchoredHeadRidgeErrorV1::ContractMismatch)
    );
    contract.objective_digest = anchored_head_ridge_objective_v1();
    contract.prior_digest = Digest32::of_bytes(b"claimed-anchor");
    let wrong = must(HeadStatisticsV1::from_rows(contract, &rows));
    assert_eq!(
        solve_anchored_head_ridge_v1(&wrong, &prior, u64::MAX),
        Err(AnchoredHeadRidgeErrorV1::ContractMismatch)
    );
}

#[test]
fn exact_edit_budget_checks_represented_words_at_the_boundary() {
    let (mut contract, _, _) = fixture();
    contract.feature_width = 1;
    contract.action_ids.truncate(1);
    let prior = must(AnchoredHeadPriorV1::new(
        /*feature_width*/ 1,
        contract.action_ids.clone(),
        Q,
        vec![0, 0],
    ));
    contract.prior_digest = prior.digest();
    let statistics = must(HeadStatisticsV1::from_rows(
        contract,
        &[HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(b"one"),
            features_q24: vec![0],
            targets_q24: vec![Q],
        }],
    ));
    let solution = must(solve_anchored_head_ridge_v1(
        &statistics,
        &prior,
        Q as u64 / 2,
    ));
    assert_eq!(solution.action_parameters_q24, vec![0, Q / 2]);
    assert_eq!(solution.normal_residual_q72, vec![0, 0]);
    assert_eq!(solution.edit_squared_l2_q48, (Q as u128 / 2).pow(2));
    assert_eq!(
        solve_anchored_head_ridge_v1(&statistics, &prior, Q as u64 / 2 - 1),
        Err(AnchoredHeadRidgeErrorV1::TrustRegion)
    );
}

#[test]
fn infeasible_output_range_is_rejected_even_with_large_edit_budget() {
    let (mut contract, _, _) = fixture();
    contract.feature_width = 1;
    contract.action_ids.truncate(1);
    let prior = must(AnchoredHeadPriorV1::new(
        /*feature_width*/ 1,
        contract.action_ids.clone(),
        /*lambda_q24*/ 1,
        vec![0, 0],
    ));
    contract.prior_digest = prior.digest();
    let rows: Vec<_> = [-1, 1]
        .into_iter()
        .map(|sign: i64| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&sign.to_be_bytes()),
            features_q24: vec![sign * Q / 2],
            targets_q24: vec![sign * 8 * Q],
        })
        .collect();
    let statistics = must(HeadStatisticsV1::from_rows(contract, &rows));
    assert_eq!(
        solve_anchored_head_ridge_v1(&statistics, &prior, u64::MAX),
        Err(AnchoredHeadRidgeErrorV1::ParameterRange)
    );
}

#[test]
fn priors_are_action_semantic_and_source_identity_changes_candidate_identity() {
    let (contract, prior, mut rows) = fixture();
    let mut permuted = prior.clone();
    permuted.action_ids.swap(0, 1);
    permuted.parameters_q24.rotate_left(3);
    assert_eq!(prior.digest(), permuted.digest());
    permuted.parameters_q24[0] += 1;
    assert_ne!(prior.digest(), permuted.digest());
    let first = must(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    rows[0].sample_id = Digest32::of_bytes(b"different-event");
    let second = must(HeadStatisticsV1::from_rows(contract, &rows));
    let first = must(solve_anchored_head_ridge_v1(&first, &prior, u64::MAX));
    let second = must(solve_anchored_head_ridge_v1(&second, &prior, u64::MAX));
    assert_eq!(first.action_parameters_q24, second.action_parameters_q24);
    assert_ne!(first.statistics_digest, second.statistics_digest);
    assert_ne!(first.candidate_digest, second.candidate_digest);
}

#[test]
fn prior_rejects_nonpositive_regularization_and_malformed_shapes() {
    let (_, mut prior, _) = fixture();
    assert_eq!(
        AnchoredHeadPriorV1::new(
            /*feature_width*/ 2,
            prior.action_ids.clone(),
            /*lambda_q24*/ 0,
            prior.parameters_q24.clone()
        ),
        Err(AnchoredHeadRidgeErrorV1::InvalidPrior)
    );
    prior.parameters_q24.pop();
    assert_eq!(
        AnchoredHeadPriorV1::new(
            /*feature_width*/ 2,
            prior.action_ids,
            Q,
            prior.parameters_q24
        ),
        Err(AnchoredHeadRidgeErrorV1::InvalidPrior)
    );
}
