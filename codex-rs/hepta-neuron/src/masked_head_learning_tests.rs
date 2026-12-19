use pretty_assertions::assert_eq;
use codex_hepta_types::Generation;
use crate::CellHeadV1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_test_support::{checked, d, id};
use super::*;

fn base(width: usize, encoder: Digest32) -> CellHeadV1 {
    let generation = checked(Generation::new(/*value*/ 1));
    let mut weights = vec![0; 5 * width];
    weights[0] = Q24 / 2;
    weights[width] = -Q24 / 4;
    weights[2 * width] = Q24 / 4;
    let bias = vec![Q24 / 4, Q24 / 2, -Q24 / 4, Q24 / 8, Q24 / 4];
    let digest = canonical_cell_head_digest_v1(&id("cell"), generation, encoder,
        width, /*action_width*/ 3, &weights, &bias, Q24);
    checked(CellHeadV1::new(id("cell"), generation, encoder, digest,
        width, /*action_width*/ 3, weights, bias, Q24))
}

fn contract(base: &CellHeadV1) -> HeadLearningContractV1 {
    HeadLearningContractV1 {
        encoder_digest: base.encoder_digest(), feature_schema_digest: d("declared fixture features"),
        normalization_digest: d("Q24 fixture units"), target_units_digest: d("scalar terminal units"),
        objective_digest: d("selected-action conditional mean"), prior_digest: base.head_digest(),
        generation: base.generation(), feature_width: base.input_width(),
        action_ids: vec![id("a"), id("b"), id("abstain")],
    }
}

fn row(label: &str, action: &str, feature: i64, target: i64) -> MaskedHeadTrainingRowV1 {
    MaskedHeadTrainingRowV1 { sample_id: d(label), action_id: id(action),
        features_q24: vec![feature], target_q24: target }
}

#[test]
fn selected_actions_have_separate_moments_and_disjoint_merges_match_all_rows() {
    let base = base(/*width*/ 1, d("encoder"));
    let rows = vec![row("a1", "a", Q24, 2 * Q24), row("a2", "a", -Q24, Q24),
        row("b1", "b", 2 * Q24, -Q24)];
    let all = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &rows));
    let left = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &rows[..1]));
    let right = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &rows[1..]));
    assert_eq!(checked(left.merge_exact(&right)), all);
    assert_eq!(checked(right.merge_exact(&left)), all);
    assert_eq!(all.action_sample_counts(), &[2, 1, 0]);
    let q2 = i128::from(Q24) * i128::from(Q24);
    assert_eq!(all.gram_q48(), [2, 0, 0, 2, 4, 2, 2, 1, 0, 0, 0, 0].map(|x| x * q2));
    assert_eq!(all.rhs_q48(), [1, 3, -2, -1, 0, 0].map(|x| x * q2));
    assert_eq!(all.target_square_q48(), [5, 1, 0].map(|x| x * q2));
    assert_eq!(checked(all.digest()), checked(checked(left.merge_exact(&right)).digest()));
}

#[test]
fn sample_identity_cannot_be_reused_for_another_action_or_merge_partition() {
    let base = base(/*width*/ 1, d("encoder"));
    let first = row("shared observation", "a", Q24, Q24);
    let second = row("shared observation", "b", -Q24, -Q24);
    assert_eq!(MaskedHeadStatisticsV1::from_rows(contract(&base), &[first.clone(), second.clone()]),
        Err(MaskedHeadLearningErrorV1::DuplicateSample));
    let left = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[first]));
    let right = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[second]));
    assert_eq!(left.merge_exact(&right), Err(MaskedHeadLearningErrorV1::DuplicateSample));
}

#[test]
fn actual_ridge_updates_two_observed_rows_and_preserves_every_other_parameter() {
    let base = base(/*width*/ 1, d("encoder"));
    let stats = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[
        row("a1", "a", -Q24, -Q24), row("a2", "a", Q24, 3 * Q24),
        row("b1", "b", -Q24, 3 * Q24), row("b2", "b", Q24, Q24),
    ]));
    let fit = checked(solve_masked_head_ridge_v1(&stats, &base, MaskedHeadRidgeConfigV1 {
        lambda_q24: Q24 as u32, maximum_parameter_error_q24: 0,
    }));
    // x = +/-1 makes G/N = I. With lambda=1 each coefficient is the
    // midpoint of its unregularized target coefficient and its nonzero prior.
    let weights = vec![5 * Q24 / 4, -5 * Q24 / 8, Q24 / 4, 0, 0];
    let bias = vec![5 * Q24 / 8, 5 * Q24 / 4, -Q24 / 4, Q24 / 8, Q24 / 4];
    let generation = checked(base.generation().next());
    let digest = canonical_cell_head_digest_v1(base.cell_id(), generation, base.encoder_digest(),
        /*input_width*/ 1, /*action_width*/ 3, &weights, &bias, Q24);
    let expected = checked(CellHeadV1::new(base.cell_id().clone(), generation, base.encoder_digest(),
        digest, /*input_width*/ 1, /*action_width*/ 3, weights, bias, Q24));
    assert_eq!(fit.candidate, expected);
    assert_eq!(fit.actions, vec![
        MaskedHeadActionFitV1 { action_id: id("a"), sample_count: 2, residual_l1: Some(0), parameter_error_bound_q24: Some(0),
            parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::ResidualL1) },
        MaskedHeadActionFitV1 { action_id: id("b"), sample_count: 2, residual_l1: Some(0), parameter_error_bound_q24: Some(0),
            parameter_error_method: Some(MaskedHeadParameterErrorMethodV1::ResidualL1) },
        MaskedHeadActionFitV1 { action_id: id("abstain"), sample_count: 0, residual_l1: None, parameter_error_bound_q24: None,
            parameter_error_method: None },
    ]);
    assert!(!fit.authority.grants_any());
}

#[test]
fn exact_integer_residual_accepts_one_raw_unit_and_rejects_zero_after_quantization() {
    let base = base(/*width*/ 1, d("encoder"));
    let stats = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[
        row("left", "a", -Q24, -Q24 / 2), row("right", "a", Q24, -Q24 / 2),
    ]));
    let mut config = MaskedHeadRidgeConfigV1 {
        lambda_q24: (2 * Q24) as u32, maximum_parameter_error_q24: 1,
    };
    let fit = checked(solve_masked_head_ridge_v1(&stats, &base, config));
    // Exact solution (1/3,0): Q=2^24 is 1 modulo 3. R has magnitude 2Q^2
    // after rounding, while NPQ=4Q^2, so its integer upper bound is 1.
    assert_eq!(fit.candidate.weights_q24()[0], Q24 / 3);
    assert_eq!(fit.candidate.bias_q24()[0], 0);
    assert_eq!(fit.actions[0].residual_l1, Some(2 * i128::from(Q24) * i128::from(Q24)));
    assert_eq!(fit.actions[0].parameter_error_bound_q24, Some(1));
    config.maximum_parameter_error_q24 = 0;
    assert_eq!(solve_masked_head_ridge_v1(&stats, &base, config), Err(MaskedHeadLearningErrorV1::ResidualBound));
}

#[test]
fn unsupported_sources_priors_ridge_and_quantized_parameter_range_reject() {
    let base = base(/*width*/ 1, d("encoder"));
    assert_eq!(MaskedHeadStatisticsV1::from_rows(contract(&base), &[row("bad", "unobserved-id", Q24, Q24)]),
        Err(MaskedHeadLearningErrorV1::InvalidRow));
    let rows = [row("one", "a", Q24, Q24)];
    let mut wrong = contract(&base);
    wrong.prior_digest = d("another prior");
    let wrong_stats = checked(MaskedHeadStatisticsV1::from_rows(wrong, &rows));
    let config = MaskedHeadRidgeConfigV1 { lambda_q24: Q24 as u32, maximum_parameter_error_q24: 1 };
    assert_eq!(solve_masked_head_ridge_v1(&wrong_stats, &base, config), Err(MaskedHeadLearningErrorV1::InvalidPrior));
    let stats = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &rows));
    for lambda_q24 in [0, MAX_CELL_HEAD_Q24_V1 as u32 + 1] {
        assert_eq!(solve_masked_head_ridge_v1(&stats, &base, MaskedHeadRidgeConfigV1 { lambda_q24, ..config }),
            Err(MaskedHeadLearningErrorV1::InvalidConfig));
    }
    let steep = checked(MaskedHeadStatisticsV1::from_rows(contract(&base), &[
        row("steep-", "a", -Q24 / 16, -8 * Q24), row("steep+", "a", Q24 / 16, 8 * Q24),
    ]));
    assert_eq!(solve_masked_head_ridge_v1(&steep, &base, MaskedHeadRidgeConfigV1 {
        lambda_q24: 1, maximum_parameter_error_q24: Q24 as u64,
    }), Err(MaskedHeadLearningErrorV1::ParameterRange));
}

#[path = "masked_head_f32_tests.rs"]
mod f32_layout;
