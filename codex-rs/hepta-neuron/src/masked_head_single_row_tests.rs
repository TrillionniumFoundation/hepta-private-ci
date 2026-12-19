//! Numerical fixtures; no source authorization or owner fit is inferred.
use pretty_assertions::assert_eq;
use codex_hepta_types::Generation;
use crate::CellHeadV1;
use crate::HeadLearningContractV1;
use crate::MaskedHeadActionFitV1;
use crate::MaskedHeadParameterErrorMethodV1;
use crate::MaskedHeadRidgeConfigV1;
use crate::MaskedHeadStatisticsV1;
use crate::MaskedHeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_test_support::{checked, d, id};
use crate::solve_masked_head_ridge_v1;
use super::*;

fn base(prior: &[i64]) -> CellHeadV1 {
    let width = prior.len() - 1;
    let generation = checked(Generation::new(/*value*/ 1));
    let mut weights = vec![0; 5 * width];
    weights[..width].copy_from_slice(&prior[..width]);
    weights[width] = -Q24 / 4;
    weights[2 * width] = Q24 / 4;
    let bias = vec![prior[width], Q24 / 2, -Q24 / 4, Q24 / 8, Q24 / 4];
    let digest = canonical_cell_head_digest_v1(&id("single-row-cell"), generation, d("encoder"),
        width, /*action_width*/ 3, &weights, &bias, Q24);
    checked(CellHeadV1::new(id("single-row-cell"), generation, d("encoder"), digest,
        width, /*action_width*/ 3, weights, bias, Q24))
}

fn contract(base: &CellHeadV1) -> HeadLearningContractV1 {
    HeadLearningContractV1 {
        encoder_digest: base.encoder_digest(), feature_schema_digest: d("declared numeric fixture"),
        normalization_digest: d("Q24"), target_units_digest: d("terminal units"),
        objective_digest: d("fixed selected-action mean"), prior_digest: base.head_digest(),
        generation: base.generation(), feature_width: base.input_width(),
        action_ids: vec![id("a"), id("b"), id("abstain")],
    }
}

fn row(label: &str, action: &str, features: &[i64], target: i64) -> MaskedHeadTrainingRowV1 {
    MaskedHeadTrainingRowV1 { sample_id: d(label), action_id: id(action),
        features_q24: features.to_vec(), target_q24: target }
}

fn expected_head(base: &CellHeadV1, updates: &[(usize, Vec<i64>)]) -> CellHeadV1 {
    let width = base.input_width();
    let mut weights = base.weights_q24().to_vec();
    let mut bias = base.bias_q24().to_vec();
    for (action, words) in updates {
        assert_eq!(words.len(), width + 1);
        weights[action * width..(action + 1) * width].copy_from_slice(&words[..width]);
        bias[*action] = words[width];
    }
    let generation = checked(base.generation().next());
    let digest = canonical_cell_head_digest_v1(base.cell_id(), generation, base.encoder_digest(),
        width, base.action_width(), &weights, &bias, base.abstain_threshold_q24());
    checked(CellHeadV1::new(base.cell_id().clone(), generation, base.encoder_digest(), digest,
        width, base.action_width(), weights, bias, base.abstain_threshold_q24()))
}

#[test]
fn signed_half_ties_use_even_raw_words_and_zero_budget_rejects_noninteger_optima() {
    let base = base(&[Q24 / 2, 0]);
    let config = MaskedHeadRidgeConfigV1 { lambda_q24: Q24 as u32, maximum_parameter_error_q24: 1 };
    for (target, expected_bias) in [(-3, -2), (-1, 0), (1, 0), (3, 2)] {
        let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base),
            &[row("signed-tie", "a", &[0], target)]));
        let fit = checked(solve_masked_head_ridge_v1(&statistics, &base, config));
        // x=(0,1), lambda=1: the nonzero weight prior is unchanged and the
        // unique raw bias is target/2, including negative half-integers.
        assert_eq!(fit.candidate, expected_head(&base, &[(0, vec![Q24 / 2, expected_bias])]));
        assert_eq!(fit.actions[0], MaskedHeadActionFitV1 { action_id: id("a"), sample_count: 1,
            residual_l1: Some(i128::from(Q24) * i128::from(Q24)), parameter_error_bound_q24: Some(1),
            parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::SingleRowExact) });
        assert_eq!(solve_masked_head_ridge_v1(&statistics, &base,
            MaskedHeadRidgeConfigV1 { maximum_parameter_error_q24: 0, ..config }), Err(Error::ResidualBound));
    }
}

#[test]
fn declared_65_dimensional_boundary_02_passes_direct_error_and_keeps_large_residual() {
    let base = base(&[-MAX_CELL_HEAD_Q24_V1; 65]);
    let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base),
        &[row("boundary-02", "a", &[MAX_CELL_HEAD_Q24_V1; 64], MAX_CELL_HEAD_Q24_V1)]));
    let config = MaskedHeadRidgeConfigV1 { lambda_q24: 1, maximum_parameter_error_q24: 1 };
    let fit = checked(solve_masked_head_ridge_v1(&statistics, &base, config));
    // Independently frozen Fraction witness boundary-02: D=1153202979600334848.
    let mut words = vec![491_400; 64]; words.push(-117_379_087);
    assert_eq!(fit.candidate, expected_head(&base, &[(0, words)]));
    let residual = 2_021_024_615_463_124_992_i128;
    assert_eq!(fit.actions[0], MaskedHeadActionFitV1 { action_id: id("a"), sample_count: 1,
        residual_l1: Some(residual), parameter_error_bound_q24: Some(1),
        parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::SingleRowExact) });
    let floor = i128::from(Q24);
    let old_bound = residual / floor + i128::from(residual % floor != 0);
    assert_eq!(old_bound, 120_462_454_287);
    assert!(old_bound > i128::from(MAX_CELL_HEAD_Q24_V1));
    assert_eq!(solve_masked_head_ridge_v1(&statistics, &base,
        MaskedHeadRidgeConfigV1 { maximum_parameter_error_q24: 0, ..config }), Err(Error::ResidualBound));
}

#[test]
fn all_65_half_grid_coordinates_require_the_attainable_bound_five() {
    let base = base(&[0; 65]);
    let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base),
        &[row("65-half-coordinates", "a", &[Q24; 64], /*target*/ 33)]));
    let config = MaskedHeadRidgeConfigV1 { lambda_q24: Q24 as u32, maximum_parameter_error_q24: 5 };
    // D=66Q^2, N_i=33Q^2: all 65 exact raw coordinates are 1/2.
    // Ties-even deploys zero; the exact raw L2 error is sqrt(65)/2, above 4.
    let fit = checked(solve_masked_head_ridge_v1(&statistics, &base, config));
    assert_eq!(fit.candidate, expected_head(&base, &[(0, vec![0; 65])]));
    assert_eq!(fit.actions[0], MaskedHeadActionFitV1 { action_id: id("a"), sample_count: 1,
        residual_l1: Some(2145 * i128::from(Q24) * i128::from(Q24)), parameter_error_bound_q24: Some(5),
        parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::SingleRowExact) });
    assert_eq!(solve_masked_head_ridge_v1(&statistics, &base,
        MaskedHeadRidgeConfigV1 { maximum_parameter_error_q24: 4, ..config }), Err(Error::ResidualBound));
}

#[test]
fn out_of_head_domain_exact_candidate_is_rejected_without_clipping() {
    let base = base(&[MAX_CELL_HEAD_Q24_V1, -MAX_CELL_HEAD_Q24_V1]);
    let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base),
        &[row("outside", "a", &[Q24], MAX_CELL_HEAD_Q24_V1)]));
    // p=(8,-8), x=(1,1), y=8, lambda=1 gives theta*=(32/3,-16/3).
    assert_eq!(solve_masked_head_ridge_v1(&statistics, &base, MaskedHeadRidgeConfigV1 {
        lambda_q24: Q24 as u32, maximum_parameter_error_q24: 5,
    }), Err(Error::ParameterRange));
}

#[test]
fn mixed_unobserved_single_and_multiple_actions_keep_their_distinct_methods() {
    let base = base(&[Q24 / 2, Q24 / 4]);
    let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[
        row("a1", "a", &[Q24], 3 * Q24), row("b1", "b", &[-Q24], 3 * Q24),
        row("b2", "b", &[Q24], Q24),
    ]));
    let fit = checked(solve_masked_head_ridge_v1(&statistics, &base, MaskedHeadRidgeConfigV1 {
        lambda_q24: Q24 as u32, maximum_parameter_error_q24: 0,
    }));
    // A: (1/2,1/4)+(3/4,3/4); B retains the original two-row ridge path.
    assert_eq!(fit.candidate, expected_head(&base,
        &[(0, vec![5 * Q24 / 4, Q24]), (1, vec![-5 * Q24 / 8, 5 * Q24 / 4])]));
    assert_eq!(fit.actions, vec![
        MaskedHeadActionFitV1 { action_id: id("a"), sample_count: 1, residual_l1: Some(0),
            parameter_error_bound_q24: Some(0), parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::SingleRowExact) },
        MaskedHeadActionFitV1 { action_id: id("b"), sample_count: 2, residual_l1: Some(0),
            parameter_error_bound_q24: Some(0), parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::ResidualL1) },
        MaskedHeadActionFitV1 { action_id: id("abstain"), sample_count: 0, residual_l1: None,
            parameter_error_bound_q24: None, parameter_error_method: None },
    ]);
    assert!(!fit.authority.grants_any());
}

#[test]
fn direct_proof_requires_complete_single_row_statistics_and_bias_divisibility() {
    enum Change { Count, Bias, FeatureDivisibility, TargetDivisibility, Gram, Rhs, TargetSquare }
    let base = base(&[Q24 / 2, Q24 / 4]);
    let statistics = checked(MaskedHeadStatisticsV1::from_rows(contract(&base),
        &[row("source", "a", &[Q24], 2 * Q24)]));
    for change in [Change::Count, Change::Bias, Change::FeatureDivisibility, Change::TargetDivisibility,
        Change::Gram, Change::Rhs, Change::TargetSquare] {
        let mut gram = statistics.gram_q48()[..4].to_vec();
        let mut rhs = statistics.rhs_q48()[..2].to_vec();
        let mut square = statistics.target_square_q48()[0];
        let mut count = 1;
        match change {
            Change::Count => count = 2,
            Change::Bias => gram[3] += 1,
            Change::FeatureDivisibility => gram[1] += 1,
            Change::TargetDivisibility => rhs[1] += 1,
            Change::Gram => gram[0] += 1,
            Change::Rhs => rhs[0] += 1,
            Change::TargetSquare => square += 1,
        }
        assert!(matches!(propose(&gram, &rhs, square, &[Q24 / 2, Q24 / 4], count, Q24 as u32),
            Err(Error::InvalidRow)));
    }
}
