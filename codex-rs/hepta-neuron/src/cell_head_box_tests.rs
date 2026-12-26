use super::*;
use crate::CellHeadError;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
const M: i64 = MAX_CELL_HEAD_Q24_V1;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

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
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn owner(name: &[u8], generation: u64) -> SharedEncoderOwnerV1<IdentityDriver> {
    must(SharedEncoderOwnerV1::new(
        Digest32::of_bytes(name),
        must(Generation::new(generation)),
        IdentityDriver,
    ))
}

fn head(
    owner: &SharedEncoderOwnerV1<IdentityDriver>,
    weights: Vec<i64>,
    bias: Vec<i64>,
) -> CellHeadV1 {
    let cell = must(StableId::new("cell:box"));
    let input_width = weights.len() / bias.len();
    let action_width = bias.len() - 2;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        owner.generation(),
        owner.encoder_digest(),
        input_width,
        action_width,
        &weights,
        &bias,
        Q,
    );
    must(CellHeadV1::new(
        cell,
        owner.generation(),
        owner.encoder_digest(),
        digest,
        input_width,
        action_width,
        weights,
        bias,
        Q,
    ))
}

fn bounds(
    owner: &SharedEncoderOwnerV1<IdentityDriver>,
    lower: Vec<i64>,
    upper: Vec<i64>,
) -> CellHeadInputBoxV1 {
    must(CellHeadInputBoxV1::from_encoder_owner(
        owner,
        Digest32::of_bytes(b"owner:explicit-service-domain-v1"),
        lower,
        upper,
    ))
}

fn batch(
    owner: &mut SharedEncoderOwnerV1<IdentityDriver>,
    head: &CellHeadV1,
    features: Vec<i64>,
) -> SharedFeatureBatchV1 {
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("box:query")),
        generation: owner.generation(),
        encoder_digest: owner.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    must(owner.encode_for_cells(&request, &[head.cell_id().clone()]))
}

#[test]
fn explicit_domain_changes_whether_the_ridge_counterexample_fits() {
    let mut encoder = owner(b"encoder:box", 1);
    let candidate = head(&encoder, vec![2 * Q, 0, 0], vec![2 * Q, 0, 0]);
    let narrow = bounds(&encoder, vec![-Q], vec![Q]);
    let broad = bounds(&encoder, vec![-8 * Q], vec![8 * Q]);
    let accepted = must(check_cell_head_input_box_v1(&candidate, &narrow));
    assert!(accepted.output_domain_holds());
    assert_eq!(
        (
            accepted.rows()[0].minimum_output_q24,
            accepted.rows()[0].maximum_output_q24
        ),
        (0, 4 * Q)
    );
    let rejected = must(check_cell_head_input_box_v1(&candidate, &broad));
    assert!(!rejected.output_domain_holds());
    assert_eq!(
        (
            rejected.rows()[0].minimum_output_q24,
            rejected.rows()[0].maximum_output_q24
        ),
        (-14 * Q, 18 * Q)
    );
    assert_eq!(accepted.head_digest(), candidate.head_digest());
    assert_eq!(accepted.input_box_digest(), narrow.digest());
    assert_eq!(accepted.domain_claim_digest(), narrow.domain_claim_digest());
    let inside = batch(&mut encoder, &candidate, vec![Q]);
    assert_eq!(narrow.require_batch(&inside), Ok(()));
    assert_eq!(
        must(candidate.evaluate(&inside)).action_logits_q24.as_ref(),
        &[4 * Q]
    );
    let outside = batch(&mut encoder, &candidate, vec![8 * Q]);
    assert_eq!(
        narrow.require_batch(&outside),
        Err(CellHeadBoxErrorV1::OutsideBox(0))
    );
    assert_eq!(
        candidate.evaluate(&outside),
        Err(CellHeadError::OutputRangeViolation)
    );
}

#[test]
fn signed_output_boundaries_use_one_truncation_toward_zero() {
    let mut encoder = owner(b"encoder:box", 1);
    for (bias, input, expected, holds) in [
        (M, Q - 1, M, true),
        (M, Q, M + 1, false),
        (-M, -Q + 1, -M, true),
        (-M, -Q, -M - 1, false),
    ] {
        let candidate = head(&encoder, vec![1, 0, 0], vec![bias, 0, 0]);
        let domain = bounds(&encoder, vec![input], vec![input]);
        let report = must(check_cell_head_input_box_v1(&candidate, &domain));
        assert_eq!(report.output_domain_holds(), holds);
        assert_eq!(report.rows()[0].minimum_output_q24, expected);
        assert_eq!(report.rows()[0].maximum_output_q24, expected);
        let actual = candidate.evaluate(&batch(&mut encoder, &candidate, vec![input]));
        if holds {
            assert_eq!(must(actual).action_logits_q24.as_ref(), &[expected]);
        } else {
            assert_eq!(actual, Err(CellHeadError::OutputRangeViolation));
        }
    }
}

#[test]
fn negative_uncertainty_accumulator_can_truncate_to_zero() {
    let mut encoder = owner(b"encoder:box", 1);
    let candidate = head(&encoder, vec![0, 0, 1], vec![0, 0, 0]);
    for (input, expected, holds) in [(-Q + 1, 0, true), (-Q, -1, false)] {
        let domain = bounds(&encoder, vec![input], vec![input]);
        let report = must(check_cell_head_input_box_v1(&candidate, &domain));
        assert_eq!(report.rows()[2].minimum_accumulator_q48, i128::from(input));
        assert_eq!(report.rows()[2].minimum_output_q24, expected);
        assert_eq!(report.output_domain_holds(), holds);
        let actual = candidate.evaluate(&batch(&mut encoder, &candidate, vec![input]));
        if holds {
            assert_eq!(must(actual).uncertainty_q24, expected);
        } else {
            assert_eq!(actual, Err(CellHeadError::OutputRangeViolation));
        }
    }
}

#[test]
fn fractional_terms_are_accumulated_before_division() {
    let mut encoder = owner(b"encoder:box", 1);
    let candidate = head(&encoder, vec![1, 1, 0, 0, -1, -1], vec![M, 0, 0]);
    let domain = bounds(&encoder, vec![Q / 2, Q / 2], vec![Q / 2, Q / 2]);
    let report = must(check_cell_head_input_box_v1(&candidate, &domain));
    // Truncating each product first would incorrectly obtain (M, 0).
    assert_eq!(report.rows()[0].minimum_output_q24, M + 1);
    assert_eq!(report.rows()[2].minimum_output_q24, -1);
    assert!(!report.rows()[0].output_domain_holds());
    assert!(!report.rows()[2].output_domain_holds());
    assert_eq!(
        candidate.evaluate(&batch(&mut encoder, &candidate, vec![Q / 2, Q / 2])),
        Err(CellHeadError::OutputRangeViolation)
    );
}

#[test]
fn value_and_uncertainty_rows_are_checked_even_when_actions_fit() {
    let mut encoder = owner(b"encoder:box", 1);
    let domain = bounds(&encoder, vec![0], vec![8 * Q]);
    for (weights, bias, row, expected) in [
        (vec![0, 2 * Q, 0], vec![0, 2 * Q, 0], 1, 18 * Q),
        (vec![0, 0, 0], vec![0, 0, -1], 2, -1),
    ] {
        let candidate = head(&encoder, weights, bias);
        let report = must(check_cell_head_input_box_v1(&candidate, &domain));
        assert!(report.rows()[0].output_domain_holds());
        assert!(!report.rows()[row].output_domain_holds());
        assert_eq!(report.rows()[row].maximum_output_q24, expected);
        assert_eq!(report.rows()[1].kind, CellHeadBoxRowKindV1::Value);
        assert_eq!(report.rows()[2].kind, CellHeadBoxRowKindV1::Uncertainty);
        assert!(!report.output_domain_holds());
        assert_eq!(
            candidate.evaluate(&batch(&mut encoder, &candidate, vec![8 * Q])),
            Err(CellHeadError::OutputRangeViolation)
        );
    }
}

#[test]
fn exhaustive_integer_box_matches_the_real_native_consumer() {
    let mut encoder = owner(b"encoder:box", 1);
    let candidate = head(
        &encoder,
        vec![2 * Q, -Q, -Q, 3 * Q, Q / 2, Q / 4, Q / 4, -Q / 2],
        vec![0, 0, 0, Q],
    );
    let domain = bounds(&encoder, vec![-2, -1], vec![3, 2]);
    let report = must(check_cell_head_input_box_v1(&candidate, &domain));
    assert!(report.output_domain_holds());
    let mut observed_min = [i64::MAX; 4];
    let mut observed_max = [i64::MIN; 4];
    let mut calls = 0;
    for x in -2..=3 {
        for y in -1..=2 {
            let encoded = batch(&mut encoder, &candidate, vec![x, y]);
            must(domain.require_batch(&encoded));
            let output = must(candidate.evaluate(&encoded));
            let scores = [
                output.action_logits_q24[0],
                output.action_logits_q24[1],
                output.value_q24,
                output.uncertainty_q24,
            ];
            for row in 0..4 {
                observed_min[row] = observed_min[row].min(scores[row]);
                observed_max[row] = observed_max[row].max(scores[row]);
            }
            calls += 1;
        }
    }
    assert_eq!(calls, 24);
    for row in 0..4 {
        assert_eq!(report.rows()[row].minimum_output_q24, observed_min[row]);
        assert_eq!(report.rows()[row].maximum_output_q24, observed_max[row]);
    }
}

#[test]
fn constructor_rejects_invalid_declarations_and_digest_binds_the_claim() {
    let encoder = owner(b"encoder:box", 1);
    let claim = Digest32::of_bytes(b"scope:first");
    assert_eq!(
        CellHeadInputBoxV1::from_encoder_owner(&encoder, Digest32::ZERO, vec![0], vec![0]),
        Err(CellHeadBoxErrorV1::EmptyDomainClaim)
    );
    for (lower, upper, expected) in [
        (vec![], vec![], CellHeadBoxErrorV1::FeatureWidth),
        (vec![0], vec![0, 0], CellHeadBoxErrorV1::FeatureWidth),
        (vec![1], vec![0], CellHeadBoxErrorV1::ReversedBounds(0)),
        (vec![-M - 1], vec![0], CellHeadBoxErrorV1::InputRange(0)),
        (vec![0], vec![M + 1], CellHeadBoxErrorV1::InputRange(0)),
        (
            vec![0; MAX_CELL_HEAD_INPUT_WIDTH_V1 + 1],
            vec![0; MAX_CELL_HEAD_INPUT_WIDTH_V1 + 1],
            CellHeadBoxErrorV1::FeatureWidth,
        ),
    ] {
        assert_eq!(
            CellHeadInputBoxV1::from_encoder_owner(&encoder, claim, lower, upper),
            Err(expected)
        );
    }
    let base = must(CellHeadInputBoxV1::from_encoder_owner(
        &encoder,
        claim,
        vec![0],
        vec![Q],
    ));
    let changed_bound = must(CellHeadInputBoxV1::from_encoder_owner(
        &encoder,
        claim,
        vec![0],
        vec![Q + 1],
    ));
    let changed_claim = must(CellHeadInputBoxV1::from_encoder_owner(
        &encoder,
        Digest32::of_bytes(b"scope:second"),
        vec![0],
        vec![Q],
    ));
    assert_ne!(base.digest(), changed_bound.digest());
    assert_ne!(base.digest(), changed_claim.digest());
    assert_eq!(base.encoder_digest(), encoder.encoder_digest());
    assert_eq!(base.generation(), encoder.generation());
    assert_eq!(base.lower_q24(), &[0]);
    assert_eq!(base.upper_q24(), &[Q]);
}

#[test]
fn head_and_batch_bindings_are_checked_independently_of_box_membership() {
    let mut original = owner(b"encoder:box", 1);
    let mut other_encoder = owner(b"encoder:other", 1);
    let mut other_generation = owner(b"encoder:box", 2);
    let one = head(&original, vec![0; 3], vec![0; 3]);
    let two = head(&original, vec![0; 6], vec![0; 3]);
    let domain = bounds(&original, vec![0], vec![Q]);
    let wrong_encoder_head = head(&other_encoder, vec![0; 3], vec![0; 3]);
    let wrong_generation_head = head(&other_generation, vec![0; 3], vec![0; 3]);
    assert_eq!(
        check_cell_head_input_box_v1(&wrong_encoder_head, &domain),
        Err(CellHeadBoxErrorV1::EncoderBinding)
    );
    assert_eq!(
        check_cell_head_input_box_v1(&wrong_generation_head, &domain),
        Err(CellHeadBoxErrorV1::GenerationBinding)
    );
    assert_eq!(
        check_cell_head_input_box_v1(&two, &domain),
        Err(CellHeadBoxErrorV1::FeatureWidth)
    );
    assert_eq!(
        domain.require_batch(&batch(&mut other_encoder, &wrong_encoder_head, vec![0])),
        Err(CellHeadBoxErrorV1::EncoderBinding)
    );
    assert_eq!(
        domain.require_batch(&batch(
            &mut other_generation,
            &wrong_generation_head,
            vec![0]
        )),
        Err(CellHeadBoxErrorV1::GenerationBinding)
    );
    assert_eq!(
        domain.require_batch(&batch(&mut original, &two, vec![0, 0])),
        Err(CellHeadBoxErrorV1::FeatureWidth)
    );
    assert_eq!(
        domain.require_batch(&batch(&mut original, &one, vec![-1])),
        Err(CellHeadBoxErrorV1::OutsideBox(0))
    );
}

#[test]
fn maximum_native_width_is_evaluated_without_narrow_integer_overflow() {
    let encoder = owner(b"encoder:box", 1);
    let width = MAX_CELL_HEAD_INPUT_WIDTH_V1;
    let mut weights = vec![0; 3 * width];
    weights[..width].fill(M);
    let candidate = head(&encoder, weights, vec![M, 0, 0]);
    let domain = bounds(&encoder, vec![M; width], vec![M; width]);
    let report = must(check_cell_head_input_box_v1(&candidate, &domain));
    let exact = (width as i128) * i128::from(M).pow(2) + i128::from(M) * i128::from(Q);
    assert_eq!(report.rows()[0].minimum_accumulator_q48, exact);
    assert_eq!(report.rows()[0].maximum_accumulator_q48, exact);
    assert_eq!(
        report.rows()[0].maximum_output_q24,
        (exact / i128::from(Q)) as i64
    );
    assert!(!report.output_domain_holds());
}
