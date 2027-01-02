use super::*;

const Q: i64 = 1 << 24;
const H: i64 = MAX_MULTIMODAL_Q24_V1;

pub(super) fn projector(width: usize, weights: Vec<i64>, bias: Vec<i64>) -> ModalityProjectorV1 {
    let modality = StableId::new("modality:affine".to_owned()).expect("valid modality");
    let generation = Generation::new(1).expect("nonzero generation");
    let output_width = bias.len();
    let digest = canonical_modality_projector_digest_v1(
        &modality,
        generation,
        width,
        output_width,
        &weights,
        &bias,
    );
    ModalityProjectorV1::new(
        modality,
        generation,
        digest,
        width,
        output_width,
        weights,
        bias,
    )
    .expect("valid projector")
}

#[test]
fn products_are_accumulated_before_one_truncation() {
    for (features, expected) in [(vec![1, 1], 1), (vec![-1, -1], -1)] {
        let projector = projector(2, vec![Q / 2, Q / 2], vec![0]);
        assert_eq!(projector.project(&features), Ok(vec![expected]));
    }
    let projector = projector(1, vec![1], vec![0]);
    assert_eq!(projector.project(&[-1]), Ok(vec![0]));
}

#[test]
fn output_limit_is_checked_after_signed_truncation() {
    for sign in [-1, 1] {
        let projector = projector(1, vec![sign], vec![sign * H]);
        assert_eq!(projector.project(&[Q - 1]), Ok(vec![sign * H]));
        assert_eq!(
            projector.project(&[Q]),
            Err(MultimodalStemError::OutputRangeViolation {
                modality: "modality:affine".to_owned(),
            })
        );
    }
}

#[test]
fn wide_accumulator_preserves_cancellation_in_both_orders() {
    let width = MAX_MULTIMODAL_INPUT_WIDTH_V1;
    let projector = projector(width, vec![H; width], vec![7]);
    let mut features = vec![H; width];
    features[width / 2..].fill(-H);
    assert_eq!(projector.project(&features), Ok(vec![7]));
    features.reverse();
    assert_eq!(projector.project(&features), Ok(vec![7]));
}

#[test]
fn a_multiple_of_two_to_the_sixty_four_is_not_zero() {
    for sign in [-1, 1] {
        let projector = projector(1024, vec![H; 1024], vec![0]);
        assert_eq!(
            projector.project(&vec![sign * H; 1024]),
            Err(MultimodalStemError::OutputRangeViolation {
                modality: "modality:affine".to_owned(),
            })
        );
    }
}

#[test]
fn original_maximum_weight_inventory_remains_admitted() {
    for (width, rows) in [(4096, 64), (256, 1024)] {
        let projector = projector(width, vec![0; width * rows], vec![3; rows]);
        assert_eq!(projector.project(&vec![H; width]), Ok(vec![3; rows]));
        assert_eq!(
            projector.weights_q24.len(),
            MAX_MULTIMODAL_PROJECTOR_PARAMS_V1
        );
    }
}

#[test]
fn later_row_failure_returns_no_partial_vector_and_keeps_inputs() {
    let projector = projector(1, vec![0, 1, H, 0], vec![0, 0, 0, 0]);
    let features = vec![H];
    let before = projector.clone();
    assert_eq!(
        projector.project(&features),
        Err(MultimodalStemError::OutputRangeViolation {
            modality: "modality:affine".to_owned(),
        })
    );
    assert_eq!(projector, before);
    assert_eq!(features, vec![H]);
}

#[test]
fn full_public_stem_keeps_missing_mask_and_all_digests() {
    let projector = projector(2, vec![Q, 0, 0, Q], vec![0, 0]);
    let stem = MultimodalStemProjectionV1::new(projector.generation(), vec![projector])
        .expect("valid stem");
    let inputs = vec![ModalityInputV1 {
        modality_id: StableId::new("modality:affine".to_owned()).expect("valid modality"),
        features_q24: vec![Q, -Q],
    }];
    let request = MultimodalStemRequestV1 {
        generation: stem.generation(),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: stem.manifest_digest(),
        inputs,
    };
    let output = stem.project(&request).expect("valid projection");
    assert_eq!(output.feature_vector_q24(), &[Q, -Q, 0]);
    assert_eq!(output.missing_mask(), 0);
    assert_eq!(output.projected_feature_width(), 2);
    assert_eq!(
        output.stem_digest(),
        canonical_multimodal_stem_digest_v1(
            request.generation,
            request.source_digest,
            request.modality_manifest_digest,
            0,
            output.feature_vector_q24(),
        )
    );
}
