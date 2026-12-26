use super::*;
use crate::CellHeadV1;
use crate::HeadRidgeConfigV1;
use crate::HeadRidgeErrorV1;
use crate::HeadSddMomentsErrorV1;
use crate::HeadSddMomentsV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_congruence_ridge_v1;
use crate::compile_head_ridge_v1;
use crate::head_ridge_objective_digest_v1;
use crate::head_ridge_prior_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
const Q2: i128 = (Q as i128) * (Q as i128);

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn sample_id(value: usize) -> Digest32 {
    Digest32::of_bytes(&(value as u64).to_be_bytes())
}

fn fixture(width: usize) -> (CellHeadV1, HeadLearningContractV1, HeadRidgeConfigV1) {
    let cell = must(StableId::new("cell:congruence"));
    let generation = must(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"congruence:encoder");
    let mut weights = vec![0; 3 * width];
    weights[width] = Q / 4;
    let bias = vec![0, Q / 8, Q / 4];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        width,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q / 2,
    );
    let head = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        width,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q / 2,
    ));
    let actions = vec![must(StableId::new("action:score"))];
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: Digest32::of_bytes(b"congruence:features"),
        normalization_digest: Digest32::of_bytes(b"congruence:identity"),
        target_units_digest: Digest32::of_bytes(b"congruence:target"),
        objective_digest: head_ridge_objective_digest_v1(Q as u32),
        prior_digest: must(head_ridge_prior_digest_v1(&head, &actions)),
        generation,
        feature_width: width,
        action_ids: actions,
    };
    let config = HeadRidgeConfigV1 {
        regularization_q24: Q as u32,
        maximum_delta_squared_q48: u128::MAX,
        maximum_per_action_error_q24: 0,
    };
    (head, contract, config)
}

#[test]
fn singular_and_positive_non_sdd_grams_match_rows_and_closed_form() {
    let (head, contract, config) = fixture(/*width*/ 1);
    let cases = [
        (vec![(2 * Q, 3 * Q)], vec![1, 0, -1, 2], 0, Q / 2),
        (vec![(Q, -Q), (2 * Q, 4 * Q)], vec![1, 0, -3, 5], 5 * Q2, 0),
    ];
    for (data, transform, margin, expected_bias) in cases {
        let rows: Vec<_> = data
            .into_iter()
            .enumerate()
            .map(|(index, (x, y))| HeadTrainingRowV1 {
                sample_id: sample_id(index),
                features_q24: vec![x],
                targets_q24: vec![y],
            })
            .collect();
        let rows_moments = must(HeadStatisticsV1::from_rows(contract.clone(), &rows));
        assert_eq!(
            HeadSddMomentsV1::from_declared_moments(
                contract.clone(),
                rows.iter().map(|r| r.sample_id).collect(),
                rows_moments.gram_q48().to_vec(),
                rows_moments.rhs_q48().to_vec(),
            ),
            Err(HeadSddMomentsErrorV1::NotDiagonallyDominant)
        );
        let declared = must(HeadCongruenceMomentsV1::from_declared_moments(
            contract.clone(),
            rows.iter().map(|r| r.sample_id).collect(),
            rows_moments.gram_q48().to_vec(),
            rows_moments.rhs_q48().to_vec(),
            transform,
        ));
        let before = declared.clone();
        let actual = must(compile_head_congruence_ridge_v1(&declared, &head, &config));
        let mut expected = must(compile_head_ridge_v1(&rows_moments, &head, &config));
        assert_ne!(actual.statistics_digest, expected.statistics_digest);
        expected.statistics_digest = declared.digest();
        assert_eq!(actual, expected);
        assert_eq!(
            (
                actual.candidate.weights_q24(),
                actual.candidate.bias_q24(),
                actual.maximum_normal_residual_q72,
                actual.per_action_error_upper_q24,
                declared.minimum_transformed_margin_q48()
            ),
            (
                [Q, Q / 4, 0].as_slice(),
                [expected_bias, Q / 8, Q / 4].as_slice(),
                0,
                0,
                margin
            )
        );
        assert_eq!(declared, before);
    }
}

#[test]
fn invalid_changes_of_basis_and_indefinite_gram_are_rejected() {
    use HeadCongruenceMomentsErrorV1 as E;
    let (_, contract, _) = fixture(/*width*/ 1);
    let check = |gram, transform| {
        HeadCongruenceMomentsV1::from_declared_moments(
            contract.clone(),
            vec![sample_id(0)],
            gram,
            vec![0; 2],
            transform,
        )
    };
    let good = vec![4 * Q2, 2 * Q2, 2 * Q2, Q2];
    for (transform, error) in [
        (vec![1, 0, 0, 0], E::NotInvertibleLowerTriangular),
        (vec![1, 1, -1, 2], E::NotInvertibleLowerTriangular),
        (vec![1, 0, -1, 1 << 21], E::TransformRange),
        (vec![1, 0, 0, 1], E::NotTransformedDiagonallyDominant),
    ] {
        assert_eq!(check(good.clone(), transform), Err(error));
    }
    assert_eq!(
        check(vec![Q2, 2 * Q2, 2 * Q2, Q2], vec![1, 0, -1, 2]),
        Err(E::NotTransformedDiagonallyDominant)
    );
    assert_eq!(
        check(
            vec![4 * Q2, 2 * Q2 + i128::from(Q), 2 * Q2, Q2],
            vec![1, 0, -1, 2]
        ),
        Err(E::AsymmetricGram)
    );
    assert_eq!(
        check(vec![4 * Q2, 2 * Q2, 2 * Q2, Q2 + 1], vec![1, 0, -1, 2]),
        Err(E::BiasMoment)
    );
}

#[test]
fn maximum_profile_handles_large_cancellation_and_rejects_without_row_sum_overflow() {
    let (_, contract, _) = fixture(/*width*/ 64);
    let width = 65;
    let n = MAX_ROWS as i128;
    let mut row = vec![i128::from(MAX_CELL_HEAD_Q24_V1); width];
    row[width - 1] = i128::from(Q);
    let gram: Vec<_> = (0..width)
        .flat_map(|i| {
            let row = &row;
            (0..width).map(move |j| n * row[i] * row[j])
        })
        .collect();
    let k = MAX_TRANSFORM_WORD as i32;
    let mut cancel = vec![0; width * width];
    for i in 0..width {
        cancel[i * width + i] = k;
        if i > 0 {
            cancel[i * width] = if i == width - 1 { -k / 8 } else { -k };
        }
    }
    let admitted = must(HeadCongruenceMomentsV1::from_declared_moments(
        contract.clone(),
        (0..MAX_ROWS).map(sample_id).collect(),
        gram.clone(),
        vec![0; width],
        cancel,
    ));
    assert_eq!(
        (
            admitted.sample_count(),
            admitted.minimum_transformed_margin_q48()
        ),
        (MAX_ROWS, 0)
    );
    let mut dense_lower = vec![0; width * width];
    for i in 0..width {
        for j in 0..=i {
            dense_lower[i * width + j] = k;
        }
    }
    // This rank-one family has a complete last-row offsum above i128::MAX.
    // The admission fails on a preceding row without computing that full sum.
    assert_eq!(
        HeadCongruenceMomentsV1::from_declared_moments(
            contract,
            (0..MAX_ROWS).map(sample_id).collect(),
            gram,
            vec![0; width],
            dense_lower,
        ),
        Err(HeadCongruenceMomentsErrorV1::NotTransformedDiagonallyDominant)
    );
}

#[test]
fn existing_objective_binding_and_exact_delta_budget_are_preserved() {
    let (head, contract, mut config) = fixture(/*width*/ 1);
    let declared = must(HeadCongruenceMomentsV1::from_declared_moments(
        contract,
        vec![sample_id(0)],
        vec![4 * Q2, 2 * Q2, 2 * Q2, Q2],
        vec![6 * Q2, 3 * Q2],
        vec![1, 0, -1, 2],
    ));
    let result = must(compile_head_congruence_ridge_v1(&declared, &head, &config));
    config.maximum_delta_squared_q48 = result.delta_squared_q48 - 1;
    assert_eq!(
        compile_head_congruence_ridge_v1(&declared, &head, &config),
        Err(HeadRidgeErrorV1::TrustRegion)
    );
    config.maximum_delta_squared_q48 = result.delta_squared_q48;
    assert_eq!(
        must(compile_head_congruence_ridge_v1(&declared, &head, &config)),
        result
    );
    config.regularization_q24 += 1;
    assert_eq!(
        compile_head_congruence_ridge_v1(&declared, &head, &config),
        Err(HeadRidgeErrorV1::Binding)
    );
}
