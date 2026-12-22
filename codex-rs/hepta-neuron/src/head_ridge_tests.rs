use super::*;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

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

// Original mean-loss compilation cases share the original public namespace.
const Q: i64 = 1 << 24;


fn mean_loss_prior(weights: Vec<i64>, bias: Vec<i64>) -> CellHeadV1 {
    let input_width = weights.len() / 4;
    let id = must(StableId::new("cell:ridge"));
    let generation = must(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"encoder:fixed");
    let digest = canonical_cell_head_digest_v1(
        &id,
        generation,
        encoder,
        input_width,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    must(CellHeadV1::new(
        id,
        generation,
        encoder,
        digest,
        input_width,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    ))
}

fn schema(head: &CellHeadV1, ids: &[&str]) -> HeadLearningContractV1 {
    let action_ids = ids
        .iter()
        .map(|id| must(StableId::new(*id)))
        .collect::<Vec<_>>();
    HeadLearningContractV1 {
        encoder_digest: head.encoder_digest(),
        feature_schema_digest: Digest32::of_bytes(b"x"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"utility"),
        objective_digest: head_ridge_objective_digest_v1(Q as u32),
        prior_digest: must(head_ridge_prior_digest_v1(head, &action_ids)),
        generation: head.generation(),
        feature_width: head.input_width(),
        action_ids,
    }
}

fn row(id: u8, x: i64, targets: [i64; 2]) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&[id]),
        features_q24: vec![x * Q],
        targets_q24: targets.into_iter().map(|value| value * Q).collect(),
    }
}

fn config() -> HeadRidgeConfigV1 {
    HeadRidgeConfigV1 {
        regularization_q24: Q as u32,
        maximum_delta_squared_q48: (7 * i128::from(Q).pow(2) / 4) as u128,
        maximum_per_action_error_q24: 0,
    }
}

#[test]
fn distributed_fit_matches_closed_form_and_preserves_non_action_rows() {
    let original = mean_loss_prior(
        vec![Q / 2, -Q / 2, Q / 4, 0],
        vec![-Q / 2, Q / 2, Q / 8, Q / 8],
    );
    let contract = schema(&original, &["left", "right"]);
    let central = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, -1, [-1, 3]), row(2, 1, [3, -1])],
    ));
    let left = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, -1, [-1, 3])],
    ));
    let swapped_prior = mean_loss_prior(
        vec![-Q / 2, Q / 2, Q / 4, 0],
        vec![Q / 2, -Q / 2, Q / 8, Q / 8],
    );
    let swapped_schema = schema(&swapped_prior, &["right", "left"]);
    assert_eq!(contract.prior_digest, swapped_schema.prior_digest);
    let right = must(HeadStatisticsV1::from_rows(
        swapped_schema,
        &[row(2, 1, [-1, 3])],
    ));
    let merged = must(left.merge_permuted(&right, &[1, 0]));
    let before = merged.clone();
    assert_eq!(merged, central);
    assert_eq!(must(merged.digest()), must(central.digest()));
    let solution = must(compile_head_ridge_v1(&merged, &original, &config()));
    // For x=(-1,+1), the augmented Gram/n is I. At lambda=1,
    // each coefficient is (mean(x*y) + prior)/2, independently of the other.
    let expected = mean_loss_prior(
        vec![5 * Q / 4, -5 * Q / 4, Q / 4, 0],
        vec![Q / 4, 3 * Q / 4, Q / 8, Q / 8],
    );
    assert_eq!(
        solution,
        HeadRidgeSolutionV1 {
            candidate: expected,
            statistics_digest: must(central.digest()),
            source_head_digest: original.head_digest(),
            maximum_normal_residual_q72: 0,
            per_action_error_upper_q24: 0,
            delta_squared_q48: config().maximum_delta_squared_q48,
        }
    );
    assert_eq!(merged, before);
    assert_eq!(
        solution,
        must(compile_head_ridge_v1(&central, &original, &config()))
    );
    assert_eq!(original.weights_q24(), &[Q / 2, -Q / 2, Q / 4, 0]);
}

#[test]
fn exact_budget_boundary_and_actual_prior_objective_are_enforced() {
    let original = mean_loss_prior(
        vec![Q / 2, -Q / 2, Q / 4, 0],
        vec![-Q / 2, Q / 2, Q / 8, Q / 8],
    );
    let contract = schema(&original, &["left", "right"]);
    let stats = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, -1, [-1, 3]), row(2, 1, [3, -1])],
    ));
    let mut request = config();
    request.maximum_delta_squared_q48 -= 1;
    assert_eq!(
        compile_head_ridge_v1(&stats, &original, &request),
        Err(HeadRidgeErrorV1::TrustRegion)
    );
    request = config();
    request.regularization_q24 += 1;
    assert_eq!(
        compile_head_ridge_v1(&stats, &original, &request),
        Err(HeadRidgeErrorV1::Binding)
    );
    request.regularization_q24 = 0;
    assert_eq!(
        compile_head_ridge_v1(&stats, &original, &request),
        Err(HeadRidgeErrorV1::InvalidRegularization)
    );
    let changed = mean_loss_prior(
        vec![Q / 2 + 1, -Q / 2, Q / 4, 0],
        vec![-Q / 2, Q / 2, Q / 8, Q / 8],
    );
    assert_eq!(
        compile_head_ridge_v1(&stats, &changed, &config()),
        Err(HeadRidgeErrorV1::Binding)
    );
}

#[test]
fn quantization_has_an_outward_integer_error_bound() {
    let original = mean_loss_prior(vec![0; 4], vec![0; 4]);
    let mut contract = schema(&original, &["left", "right"]);
    let mut request = config();
    request.regularization_q24 = 2 * Q as u32;
    request.maximum_delta_squared_q48 = u128::MAX;
    request.maximum_per_action_error_q24 = 2;
    contract.objective_digest = head_ridge_objective_digest_v1(request.regularization_q24);
    let stats = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, -1, [-1, -1]), row(2, 1, [1, 1])],
    ));
    let result = must(compile_head_ridge_v1(&stats, &original, &request));
    // The real weight is Q/3; 2^24 mod 3 = 1. Rounded weights lose 1/3 word.
    assert_eq!(result.candidate.weights_q24(), &[Q / 3, Q / 3, 0, 0]);
    assert_eq!(result.candidate.bias_q24(), &[0; 4]);
    assert_eq!(result.per_action_error_upper_q24, 1);
    assert_eq!(result.maximum_normal_residual_q72, 2 * (Q as u128).pow(2));
    request.maximum_per_action_error_q24 = 0;
    assert_eq!(
        compile_head_ridge_v1(&stats, &original, &request),
        Err(HeadRidgeErrorV1::NumericallyUnresolved)
    );
}

#[test]
fn correlated_features_and_bias_match_an_independent_constructed_solution() {
    let original = mean_loss_prior(vec![0; 8], vec![0; 4]);
    let contract = schema(&original, &["left", "right"]);
    let rows = [
        ([0, 0], [2 * Q, -Q]),
        ([Q, 0], [9 * Q / 2, -9 * Q / 4]),
        ([0, Q], [-7 * Q / 2, 7 * Q / 4]),
    ]
    .into_iter()
    .enumerate()
    .map(|(index, (features, targets))| HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&(index as u64).to_be_bytes()),
        features_q24: features.to_vec(),
        targets_q24: targets.to_vec(),
    })
    .collect::<Vec<_>>();
    let stats = must(HeadStatisticsV1::from_rows(contract, &rows));
    let mut request = config();
    request.maximum_delta_squared_q48 = u128::MAX;
    let result = must(compile_head_ridge_v1(&stats, &original, &request));
    // Direct substitution into A^T(Aw-y)+3w=0 gives w=(1,-1,1/2)
    // for the first action and exactly minus half that vector for the second.
    let expected = mean_loss_prior(
        vec![Q, -Q, -Q / 2, Q / 2, 0, 0, 0, 0],
        vec![Q / 2, -Q / 4, 0, 0],
    );
    assert_eq!(result.candidate, expected);
    assert_eq!(result.maximum_normal_residual_q72, 0);
}

#[test]
fn one_endpoint_retains_unobserved_prior_directions() {
    let original = mean_loss_prior(vec![Q / 2, -Q / 2, 0, 0], vec![0; 4]);
    let contract = schema(&original, &["left", "right"]);
    let stats = must(HeadStatisticsV1::from_rows(contract, &[row(1, 0, [2, -2])]));
    let mut request = config();
    request.maximum_delta_squared_q48 = u128::MAX;
    let result = must(compile_head_ridge_v1(&stats, &original, &request));
    assert_eq!(result.candidate.weights_q24(), original.weights_q24());
    assert_eq!(result.candidate.bias_q24(), &[Q, -Q, 0, 0]);
    assert_eq!(result.maximum_normal_residual_q72, 0);
}

#[test]
fn statistics_identity_retains_sample_provenance_and_merge_order() {
    let original = mean_loss_prior(vec![0; 4], vec![0; 4]);
    let contract = schema(&original, &["left", "right"]);
    let first = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, 1, [1, 1])],
    ));
    let second = must(HeadStatisticsV1::from_rows(contract, &[row(2, 1, [1, 1])]));
    assert_eq!(first.gram_q48(), second.gram_q48());
    assert_eq!(first.rhs_q48(), second.rhs_q48());
    assert_ne!(must(first.digest()), must(second.digest()));
    assert_eq!(
        must(must(first.merge_exact(&second)).digest()),
        must(must(second.merge_exact(&first)).digest())
    );
}

#[test]
fn repeating_the_data_with_new_ids_preserves_the_mean_loss_solution() {
    let original = mean_loss_prior(
        vec![Q / 2, -Q / 2, Q / 4, 0],
        vec![-Q / 2, Q / 2, Q / 8, Q / 8],
    );
    let contract = schema(&original, &["left", "right"]);
    let first = must(HeadStatisticsV1::from_rows(
        contract.clone(),
        &[row(1, -1, [-1, 3]), row(2, 1, [3, -1])],
    ));
    let repeated = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(3, -1, [-1, 3]), row(4, 1, [3, -1])],
    ));
    let once = must(compile_head_ridge_v1(&first, &original, &config()));
    let twice = must(compile_head_ridge_v1(
        &must(first.merge_exact(&repeated)),
        &original,
        &config(),
    ));
    assert_eq!(once.candidate, twice.candidate);
    assert_eq!(once.delta_squared_q48, twice.delta_squared_q48);
    assert_ne!(once.statistics_digest, twice.statistics_digest);
}

#[test]
fn a_valid_candidate_still_uses_the_existing_runtime_output_domain_check() {
    use crate::CellHeadError;
    use crate::SharedEncoderDriver;
    use crate::SharedEncoderDriverError;
    use crate::SharedEncoderOutputV1;
    use crate::SharedEncoderOwnerV1;
    use crate::SharedEncoderRequestV1;
    use crate::canonical_shared_encoder_feature_digest_v1;
    use crate::canonical_shared_encoder_input_digest_v1;

    struct IdentityDriver;
    impl SharedEncoderDriver for IdentityDriver {
        fn encode(
            &mut self,
            request: &SharedEncoderRequestV1,
        ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
            Ok(SharedEncoderOutputV1 {
                request_id: request.request_id.clone(),
                generation: request.generation,
                encoder_digest: request.encoder_digest,
                input_digest: request.input_digest,
                feature_digest: canonical_shared_encoder_feature_digest_v1(
                    &request.input_features_q24,
                ),
                feature_vector_q24: request.input_features_q24.clone(),
            })
        }
    }
    let original = mean_loss_prior(vec![0; 4], vec![0; 4]);
    let mut contract = schema(&original, &["left", "right"]);
    let mut request = config();
    request.regularization_q24 = 2 * Q as u32;
    request.maximum_delta_squared_q48 = u128::MAX;
    contract.objective_digest = head_ridge_objective_digest_v1(request.regularization_q24);
    let stats = must(HeadStatisticsV1::from_rows(contract, &[row(1, 1, [8, 8])]));
    let solution = must(compile_head_ridge_v1(&stats, &original, &request));
    assert_eq!(solution.candidate.weights_q24(), &[2 * Q, 2 * Q, 0, 0]);
    assert_eq!(solution.candidate.bias_q24(), &[2 * Q, 2 * Q, 0, 0]);
    let mut encoder = must(SharedEncoderOwnerV1::new(
        original.encoder_digest(),
        original.generation(),
        IdentityDriver,
    ));
    for (input, expected) in [
        (Q, Ok(vec![4 * Q, 4 * Q])),
        (8 * Q, Err(CellHeadError::OutputRangeViolation)),
    ] {
        let features = vec![input];
        let encode_request = SharedEncoderRequestV1 {
            request_id: must(StableId::new("ridge:holdout")),
            generation: original.generation(),
            encoder_digest: original.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let batch = must(encoder.encode_for_cells(&encode_request, &[original.cell_id().clone()]));
        assert_eq!(
            solution
                .candidate
                .evaluate(&batch)
                .map(|value| value.action_logits_q24.to_vec()),
            expected
        );
    }
}
