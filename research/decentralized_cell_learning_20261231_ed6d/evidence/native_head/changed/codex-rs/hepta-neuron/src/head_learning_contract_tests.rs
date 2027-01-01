use super::*;
use crate::canonical_cell_head_digest_v1;
use pretty_assertions::assert_eq;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn contract(actions: &[&str]) -> HeadLearningContractV1 {
    HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"features-v1"),
        feature_schema_digest: Digest32::of_bytes(b"features:x,y"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"action-utility:q24"),
        objective_digest: Digest32::of_bytes(b"unit-weight-squared-error"),
        prior_digest: Digest32::of_bytes(b"zero-prior;lambda=1;bias=unregularized"),
        generation: must(Generation::new(/*value*/ 1)),
        feature_width: 2,
        action_ids: actions.iter().map(|id| must(StableId::new(*id))).collect(),
    }
}

fn row(sample: u8, features: [i64; 2], targets: [i64; 2]) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&[sample]),
        features_q24: features.into_iter().map(|x| x * Q24).collect(),
        targets_q24: targets.into_iter().map(|x| x * Q24).collect(),
    }
}

#[test]
fn swapped_actions_fail_exact_merge_but_explicit_permutation_equals_centralized() {
    let left = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove"]),
        &[row(1, [1, 2], [3, -1])],
    ));
    let right = must(HeadStatisticsV1::from_rows(
        contract(&["remove", "add"]),
        &[row(2, [-2, 1], [4, 2])],
    ));
    assert_ne!(
        must(left.contract().digest()),
        must(right.contract().digest())
    );
    let before = left.clone();
    assert_eq!(
        left.merge_exact(&right),
        Err(HeadLearningErrorV1::ContractMismatch)
    );
    assert_eq!(left, before);
    let merged = must(left.merge_permuted(&right, &[1, 0]));
    let centralized = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove"]),
        &[row(1, [1, 2], [3, -1]), row(2, [-2, 1], [2, 4])],
    ));
    assert_eq!(merged, centralized);
    assert_eq!(merged.sample_count(), 2);
    assert_eq!(merged.rhs_q48()[0], -i128::from(Q24).pow(2));
    assert_eq!(
        merged.target_energy_q48(),
        &[13 * i128::from(Q24).pow(2), 17 * i128::from(Q24).pow(2)]
    );
}

#[test]
fn target_energy_distinguishes_unfittable_targets_with_identical_gram_and_rhs() {
    let schema = contract(&["add", "remove"]);
    let noisy = must(HeadStatisticsV1::from_rows(
        schema.clone(),
        &[row(1, [0, 0], [1, 3]), row(2, [0, 0], [-1, -3])],
    ));
    let zero = must(HeadStatisticsV1::from_rows(
        schema,
        &[row(3, [0, 0], [0, 0]), row(4, [0, 0], [0, 0])],
    ));
    assert_eq!(noisy.gram_q48(), zero.gram_q48());
    assert_eq!(noisy.rhs_q48(), zero.rhs_q48());
    assert_eq!(zero.target_energy_q48(), &[0, 0]);
    assert_eq!(
        noisy.target_energy_q48(),
        &[2 * i128::from(Q24).pow(2), 18 * i128::from(Q24).pow(2)]
    );
}

#[test]
fn complete_moments_reconstruct_direct_affine_residuals_including_bias() {
    let rows = [row(1, [1, 2], [3, -1]), row(2, [-2, 1], [2, 4])];
    let stats = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove"]),
        &rows,
    ));
    let width = 3;
    for (action, coefficients) in [[1_i128, -1, 2], [-2, 0, 1]].iter().enumerate() {
        let mut objective = stats.target_energy_q48()[action];
        for (i, left) in coefficients.iter().enumerate() {
            objective -= 2 * left * stats.rhs_q48()[action * width + i];
            for (j, right) in coefficients.iter().enumerate() {
                objective += left * right * stats.gram_q48()[i * width + j];
            }
        }
        let direct: i128 = rows
            .iter()
            .map(|row| {
                let prediction: i128 = row
                    .features_q24
                    .iter()
                    .copied()
                    .chain([Q24])
                    .zip(coefficients)
                    .map(|(feature, coefficient)| i128::from(feature) * coefficient)
                    .sum();
                (prediction - i128::from(row.targets_q24[action])).pow(2)
            })
            .sum();
        assert_eq!(objective, direct);
    }
}

#[test]
fn target_energy_uses_wide_arithmetic_at_both_signed_input_limits() {
    let stats = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove"]),
        &[row(1, [0, 0], [8, -8]), row(2, [0, 0], [-8, 8])],
    ));
    let energy = 2 * i128::from(MAX_CELL_HEAD_Q24_V1).pow(2);
    assert_eq!(stats.target_energy_q48(), &[energy, energy]);
}

#[test]
fn duplicate_unknown_partial_and_out_of_range_actions_are_rejected() {
    assert_eq!(
        contract(&["add", "add"]).digest(),
        Err(HeadLearningErrorV1::InvalidContract)
    );
    let left = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove"]),
        &[row(1, [1, 2], [1, 2])],
    ));
    let swapped = must(HeadStatisticsV1::from_rows(
        contract(&["remove", "add"]),
        &[row(2, [1, 2], [2, 1])],
    ));
    for mapping in [vec![1, 1], vec![1, 2], vec![1], vec![0, 1]] {
        assert_eq!(
            left.merge_permuted(&swapped, &mapping),
            Err(HeadLearningErrorV1::InvalidPermutation)
        );
    }
    let unknown = must(HeadStatisticsV1::from_rows(
        contract(&["unknown", "add"]),
        &[row(2, [1, 2], [2, 1])],
    ));
    assert_eq!(
        left.merge_permuted(&unknown, &[1, 0]),
        Err(HeadLearningErrorV1::InvalidPermutation)
    );
    let mut extra_row = row(2, [1, 2], [1, 2]);
    extra_row.targets_q24.push(Q24);
    let extra = must(HeadStatisticsV1::from_rows(
        contract(&["add", "remove", "extra"]),
        &[extra_row],
    ));
    assert_eq!(
        left.merge_permuted(&extra, &[0, 1]),
        Err(HeadLearningErrorV1::InvalidPermutation)
    );
}

#[test]
fn semantic_pins_cannot_be_permuted_or_silently_changed() {
    let base = contract(&["add", "remove"]);
    let left = must(HeadStatisticsV1::from_rows(
        base.clone(),
        &[row(1, [1, 2], [1, 2])],
    ));
    for field in 0..7 {
        let mut changed = base.clone();
        let replacement = Digest32::of_bytes(b"different");
        match field {
            0 => changed.encoder_digest = replacement,
            1 => changed.feature_schema_digest = replacement,
            2 => changed.normalization_digest = replacement,
            3 => changed.target_units_digest = replacement,
            4 => changed.objective_digest = replacement,
            5 => changed.prior_digest = replacement,
            _ => changed.generation = must(Generation::new(/*value*/ 2)),
        }
        let right = must(HeadStatisticsV1::from_rows(
            changed,
            &[row(2, [1, 2], [1, 2])],
        ));
        assert_eq!(
            left.merge_permuted(&right, &[0, 1]),
            Err(HeadLearningErrorV1::ContractMismatch)
        );
    }
}

#[test]
fn bounded_rows_reject_duplicates_and_out_of_range_values() {
    let schema = contract(&["add", "remove"]);
    let left = must(HeadStatisticsV1::from_rows(
        schema.clone(),
        &[row(1, [1, 2], [1, 2])],
    ));
    assert_eq!(
        left.merge_exact(&left),
        Err(HeadLearningErrorV1::DuplicateSample)
    );
    assert_eq!(
        HeadStatisticsV1::from_rows(
            schema.clone(),
            &[row(1, [1, 2], [1, 2]), row(1, [2, 1], [1, 2])]
        ),
        Err(HeadLearningErrorV1::DuplicateSample)
    );
    assert_eq!(
        HeadStatisticsV1::from_rows(schema.clone(), &[row(2, [9, 1], [1, 2])]),
        Err(HeadLearningErrorV1::InvalidRow)
    );
    assert_eq!(
        HeadStatisticsV1::from_rows(schema, &[]),
        Err(HeadLearningErrorV1::Capacity)
    );
}

#[test]
fn legacy_head_digest_and_bytes_are_unchanged_and_binding_is_checked() {
    let schema = contract(&["add", "remove"]);
    let id = must(StableId::new("cell:semantic"));
    let weights = vec![Q24, 0, 0, Q24, 0, 0, 0, 0];
    let bias = vec![0; 4];
    let digest = canonical_cell_head_digest_v1(
        &id,
        schema.generation,
        schema.encoder_digest,
        2,
        2,
        &weights,
        &bias,
        Q24,
    );
    // Independently encoded from main 494689d's documented big-endian byte stream.
    assert_eq!(
        digest.to_string(),
        "65f97b121419499ec4def7ad59c0db2d5ff229905da1ca0bf762c681d146a031"
    );
    let head = must(CellHeadV1::new(
        id,
        schema.generation,
        schema.encoder_digest,
        digest,
        2,
        2,
        weights.clone(),
        bias.clone(),
        Q24,
    ));
    must(schema.require_head(&head));
    let mut wrong = schema.clone();
    wrong.encoder_digest = Digest32::of_bytes(b"other");
    assert_eq!(
        wrong.require_head(&head),
        Err(HeadLearningErrorV1::HeadMismatch)
    );
    let stats = must(HeadStatisticsV1::from_rows(
        schema,
        &[row(1, [1, 2], [1, 2])],
    ));
    assert_eq!(stats.sample_count(), 1);
    assert_eq!(head.head_digest(), digest);
    assert_eq!(head.weights_q24(), weights);
    assert_eq!(head.bias_q24(), bias);
}
