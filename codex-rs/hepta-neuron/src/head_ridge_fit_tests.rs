use super::*;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadTrainingRowV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fmt;

const ONE: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn prior() -> CellHeadV1 {
    let id = must(StableId::new("cell:ridge"));
    let generation = must(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"fixed-features:x,y");
    let weights = vec![ONE / 2, -ONE / 4, -ONE / 2, ONE, 0, 0, 0, 0];
    let bias = vec![ONE / 2, -ONE / 4, ONE / 3, ONE / 8];
    let digest =
        canonical_cell_head_digest_v1(&id, generation, encoder, 2, 2, &weights, &bias, ONE);
    must(CellHeadV1::new(
        id, generation, encoder, digest, 2, 2, weights, bias, ONE,
    ))
}

fn contract(head: &CellHeadV1, lambda: u64) -> HeadLearningContractV1 {
    let ids = vec![must(StableId::new("a")), must(StableId::new("b"))];
    HeadLearningContractV1 {
        encoder_digest: head.encoder_digest(),
        feature_schema_digest: Digest32::of_bytes(b"x,y"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"action-utility"),
        objective_digest: must(ridge_objective_digest_v1(lambda)),
        prior_digest: must(ridge_prior_digest_v1(head, &ids)),
        generation: head.generation(),
        feature_width: 2,
        action_ids: ids,
    }
}

fn rows() -> Vec<HeadTrainingRowV1> {
    [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&id.to_be_bytes()),
            features_q24: vec![x * ONE, y * ONE],
            targets_q24: vec![(2 * x - y) * ONE, (-x + 3 * y) * ONE],
        })
        .collect()
}

#[test]
fn solves_known_regularized_problem_and_preserves_non_action_rows() {
    let head = prior();
    let original = head.clone();
    let lambda = 4 * ONE as u64;
    let statistics = must(HeadStatisticsV1::from_rows(
        contract(&head, lambda),
        &rows(),
    ));
    let fit = must(fit_cell_head_ridge_v1(&statistics, &head, lambda));
    // X'X is 4I, so each parameter is (X'y + 4 prior)/8.
    assert_eq!(
        fit.head.weights_q24(),
        &[5 * ONE / 4, -5 * ONE / 8, -3 * ONE / 4, 2 * ONE, 0, 0, 0, 0]
    );
    assert_eq!(fit.head.bias_q24(), &[ONE / 4, -ONE / 8, ONE / 3, ONE / 8]);
    assert_eq!(head, original);
    assert_eq!(fit.sample_count, 4);
    assert_eq!(fit.quantization_output_bound_q24, 10);
    assert!(fit.quantized_normal_residual < 1e-14);
    assert_eq!(fit.exact_normal_residual_q72, vec![0; 6]);
    assert_eq!(fit.objective_gap_upper_bound, 0.0);
    assert_ne!(fit.head.head_digest(), head.head_digest());
}

#[test]
fn merging_disjoint_statistics_matches_pooled_fit_with_one_global_prior() {
    let head = prior();
    let lambda = 3 * ONE as u64;
    let schema = contract(&head, lambda);
    let observations = rows();
    let pooled = must(HeadStatisticsV1::from_rows(schema.clone(), &observations));
    let left = must(HeadStatisticsV1::from_rows(
        schema.clone(),
        &observations[..1],
    ));
    let right = must(HeadStatisticsV1::from_rows(schema, &observations[1..]));
    let merged = must(left.merge_exact(&right));
    assert_eq!(merged, pooled);
    let fit = must(fit_cell_head_ridge_v1(&merged, &head, lambda));
    assert_eq!(
        fit.head,
        must(fit_cell_head_ridge_v1(&pooled, &head, lambda)).head
    );
    assert!(fit.quantized_normal_residual < 1e-7);
    assert!(fit.objective_gap_upper_bound > 0.0);
    assert!(fit.objective_gap_upper_bound < 1e-12);
    assert_eq!(
        left.merge_exact(&left),
        Err(HeadLearningErrorV1::DuplicateSample)
    );
}

#[test]
fn exact_residual_includes_quantization_and_bounds_objective_suboptimality() {
    let head = prior();
    let lambda = 3 * ONE as u64;
    let statistics = must(HeadStatisticsV1::from_rows(
        contract(&head, lambda),
        &rows(),
    ));
    let fit = must(fit_cell_head_ridge_v1(&statistics, &head, lambda));
    // Independent diagonal normal equation: A=7I, b=(X'y + 3 prior).
    let right_q24 = [
        19 * ONE / 2,
        -19 * ONE / 4,
        3 * ONE / 2,
        -11 * ONE / 2,
        15 * ONE,
        -3 * ONE / 4,
    ];
    let fitted = [
        fit.head.weights_q24()[0],
        fit.head.weights_q24()[1],
        fit.head.bias_q24()[0],
        fit.head.weights_q24()[2],
        fit.head.weights_q24()[3],
        fit.head.bias_q24()[1],
    ];
    let expected: Vec<_> = fitted
        .iter()
        .zip(right_q24)
        .map(|(coefficient, right)| i128::from(7 * coefficient - right) * (1_i128 << 48))
        .collect();
    assert_eq!(fit.exact_normal_residual_q72, expected);
    let actual_gap: f64 = fitted
        .iter()
        .zip(right_q24)
        .map(|(coefficient, right)| {
            let difference = *coefficient as f64 / Q24 - right as f64 / (7.0 * Q24);
            7.0 * difference * difference
        })
        .sum();
    assert!(actual_gap > 0.0);
    assert!(actual_gap <= fit.objective_gap_upper_bound);
}

#[test]
fn rejects_changed_objective_prior_and_encoder_before_fitting() {
    let head = prior();
    let lambda = ONE as u64;
    for (field, expected) in [
        ("objective", HeadRidgeErrorV1::ObjectiveMismatch),
        ("prior", HeadRidgeErrorV1::PriorMismatch),
        (
            "encoder",
            HeadRidgeErrorV1::Contract(HeadLearningErrorV1::HeadMismatch),
        ),
    ] {
        let mut schema = contract(&head, lambda);
        let changed = Digest32::of_bytes(b"changed");
        match field {
            "objective" => schema.objective_digest = changed,
            "prior" => schema.prior_digest = changed,
            "encoder" => schema.encoder_digest = changed,
            _ => unreachable!(),
        }
        let stats = must(HeadStatisticsV1::from_rows(schema, &rows()));
        assert_eq!(
            fit_cell_head_ridge_v1(&stats, &head, lambda).err(),
            Some(expected)
        );
    }
    assert_eq!(
        ridge_objective_digest_v1(0),
        Err(HeadRidgeErrorV1::InvalidRegularization)
    );
    assert_eq!(
        ridge_objective_digest_v1((1 << 40) + 1),
        Err(HeadRidgeErrorV1::InvalidRegularization)
    );
}

#[test]
fn action_prior_pin_tracks_semantics_independent_of_wire_order() {
    let head = prior();
    let schema = contract(&head, ONE as u64);
    let mut weights = head.weights_q24().to_vec();
    let mut bias = head.bias_q24().to_vec();
    weights.swap(0, 2);
    weights.swap(1, 3);
    bias.swap(0, 1);
    let digest = canonical_cell_head_digest_v1(
        head.cell_id(),
        head.generation(),
        head.encoder_digest(),
        2,
        2,
        &weights,
        &bias,
        ONE,
    );
    let swapped = must(CellHeadV1::new(
        head.cell_id().clone(),
        head.generation(),
        head.encoder_digest(),
        digest,
        2,
        2,
        weights,
        bias,
        ONE,
    ));
    let ids = vec![schema.action_ids[1].clone(), schema.action_ids[0].clone()];
    assert_eq!(
        must(ridge_prior_digest_v1(&swapped, &ids)),
        schema.prior_digest
    );
    assert_ne!(
        must(ridge_prior_digest_v1(&swapped, &schema.action_ids)),
        schema.prior_digest
    );
    assert_eq!(
        ridge_prior_digest_v1(&head, &ids[..1]),
        Err(HeadRidgeErrorV1::InvalidActionIds)
    );
}

#[test]
fn rank_deficient_data_is_regularized_and_excessive_fit_is_rejected() {
    let head = prior();
    let mut observations = rows();
    for row in &mut observations {
        row.features_q24[1] = row.features_q24[0];
    }
    let stats = must(HeadStatisticsV1::from_rows(
        contract(&head, ONE as u64),
        &observations,
    ));
    assert!(fit_cell_head_ridge_v1(&stats, &head, ONE as u64).is_ok());
    for row in &mut observations {
        row.features_q24[0] /= 64;
        row.features_q24[1] = 0;
        row.targets_q24 = vec![row.features_q24[0].signum() * 8 * ONE; 2];
    }
    let lambda = ONE as u64 / 4096;
    let stats = must(HeadStatisticsV1::from_rows(
        contract(&head, lambda),
        &observations,
    ));
    assert_eq!(
        fit_cell_head_ridge_v1(&stats, &head, lambda).err(),
        Some(HeadRidgeErrorV1::ParameterRange)
    );
}

#[test]
fn sum_and_mean_objectives_keep_distinct_bindings_and_scaling() {
    let head = prior();
    let lambda = 4 * ONE as u64;
    let schema = contract(&head, lambda);
    let summed = must(HeadStatisticsV1::from_rows(schema.clone(), &rows()));
    let sum_fit = must(fit_cell_head_ridge_v1(&summed, &head, lambda));
    let config = crate::HeadRidgeConfigV1 {
        regularization_q24: lambda as u32,
        maximum_delta_squared_q48: u128::MAX,
        maximum_per_action_error_q24: u64::MAX,
    };
    let mut normalized_schema = schema;
    normalized_schema.objective_digest =
        crate::head_ridge_objective_digest_v1(config.regularization_q24);
    normalized_schema.prior_digest = must(crate::head_ridge_prior_digest_v1(
        &head,
        &normalized_schema.action_ids,
    ));
    let normalized = must(HeadStatisticsV1::from_rows(normalized_schema, &rows()));
    let mean_fit = must(crate::compile_head_ridge_v1(&normalized, &head, &config));
    assert_ne!(sum_fit.head, mean_fit.candidate);
    assert_eq!(
        crate::compile_head_ridge_v1(&summed, &head, &config),
        Err(HeadRidgeErrorV1::Binding)
    );
    assert_eq!(
        fit_cell_head_ridge_v1(&normalized, &head, lambda).err(),
        Some(HeadRidgeErrorV1::ObjectiveMismatch)
    );
}
