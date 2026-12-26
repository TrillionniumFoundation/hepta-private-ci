use super::*;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn prior(weights: Vec<i64>, bias: Vec<i64>) -> CellHeadV1 {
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
    let original = prior(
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
    let swapped_prior = prior(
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
    let expected = prior(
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
    let original = prior(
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
    let changed = prior(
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
    let original = prior(vec![0; 4], vec![0; 4]);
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
    let original = prior(vec![0; 8], vec![0; 4]);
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
    let expected = prior(
        vec![Q, -Q, -Q / 2, Q / 2, 0, 0, 0, 0],
        vec![Q / 2, -Q / 4, 0, 0],
    );
    assert_eq!(result.candidate, expected);
    assert_eq!(result.maximum_normal_residual_q72, 0);
}

#[test]
fn one_endpoint_retains_unobserved_prior_directions() {
    let original = prior(vec![Q / 2, -Q / 2, 0, 0], vec![0; 4]);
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
    let original = prior(vec![0; 4], vec![0; 4]);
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
    let original = prior(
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
    let original = prior(vec![0; 4], vec![0; 4]);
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
