use std::fmt::Debug;

use pretty_assertions::assert_eq;

use super::*;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture failed: {error:?}"))
}

fn head(width: usize, actions: usize, id: &str, generation: u64) -> CellHeadV1 {
    let cell = must(StableId::new(id));
    let generation = must(Generation::new(generation));
    let encoder = Digest32::of_bytes(b"codec-test-encoder");
    let mut weights = vec![0; width * (actions + 2)];
    weights[0] = MAX_CELL_HEAD_Q24_V1;
    let last = weights.len() - 1;
    weights[last] = -MAX_CELL_HEAD_Q24_V1;
    let mut bias = vec![0; actions + 2];
    bias[0] = -MAX_CELL_HEAD_Q24_V1;
    bias[actions + 1] = MAX_CELL_HEAD_Q24_V1;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        width,
        actions,
        &weights,
        &bias,
        MAX_CELL_HEAD_Q24_V1,
    );
    must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        width,
        actions,
        weights,
        bias,
        MAX_CELL_HEAD_Q24_V1,
    ))
}

fn fixture() -> CellHeadV1 {
    head(
        /*width*/ 2,
        /*actions*/ 1,
        "cell:codec",
        /*generation*/ 7,
    )
}

fn refuse(bytes: &[u8]) {
    // Rehash deliberately: a matching content pin cannot admit malformed data.
    assert!(decode_cell_head_canonical_v1(bytes, Digest32::of_bytes(bytes)).is_err());
}

#[test]
fn canonical_roundtrip_owns_values_and_requires_the_external_pin() {
    let original = fixture();
    let mut bytes = original.canonical_bytes();
    let decoded = must(decode_cell_head_canonical_v1(
        &bytes,
        original.head_digest(),
    ));
    assert_eq!(decoded, original);
    assert_eq!(decoded.canonical_bytes(), bytes);
    for pin in [Digest32::ZERO, Digest32::of_bytes(b"other-head")] {
        assert_eq!(
            decode_cell_head_canonical_v1(&bytes, pin),
            Err(CellHeadDecodeErrorV1::DigestMismatch)
        );
    }
    bytes.fill(0);
    assert_eq!(decoded, original);
}

#[test]
fn min_and_max_shapes_ids_generations_and_signed_parameters_roundtrip() {
    for original in [
        head(
            /*width*/ 1, /*actions*/ 1, "A", /*generation*/ 1,
        ),
        head(
            MAX_CELL_HEAD_INPUT_WIDTH_V1,
            MAX_CELL_HEAD_ACTION_WIDTH_V1,
            &"A".repeat(MAX_ID_BYTES),
            u64::MAX,
        ),
    ] {
        let bytes = original.canonical_bytes();
        assert_eq!(
            must(decode_cell_head_canonical_v1(
                &bytes,
                original.head_digest()
            )),
            original
        );
        if original.input_width() == MAX_CELL_HEAD_INPUT_WIDTH_V1 {
            assert_eq!(bytes.len(), MAX_BYTES);
            assert_eq!(bytes.len(), 590_209);
        }
    }
    let oversized = vec![0; MAX_BYTES + 1];
    assert_eq!(
        decode_cell_head_canonical_v1(&oversized, Digest32::ZERO),
        Err(CellHeadDecodeErrorV1::SizeLimit)
    );
}

#[test]
fn all_truncated_prefixes_and_trailing_bytes_are_rejected() {
    let bytes = fixture().canonical_bytes();
    for length in 0..bytes.len() {
        refuse(&bytes[..length]);
    }
    for suffix in [&[0][..], &[0; 8][..], &[b'\n'][..]] {
        let mut changed = bytes.clone();
        changed.extend_from_slice(suffix);
        assert_eq!(
            decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
            Err(CellHeadDecodeErrorV1::NonCanonical)
        );
    }
}

#[test]
fn declared_lengths_shape_bounds_and_overflow_are_checked() {
    let original = fixture();
    let bytes = original.canonical_bytes();
    let generation = DOMAIN.len() + 8 + original.cell_id().as_str().len();
    let input = generation + 40;
    let action = generation + 48;
    let weights = generation + 64;
    let bias = generation + 72 + original.weights_q24().len() * 8;
    for (offset, number) in [
        (DOMAIN.len(), 0),
        (DOMAIN.len(), 129),
        (DOMAIN.len(), u64::MAX),
        (input, 0),
        (input, 4097),
        (input, u64::MAX),
        (action, 0),
        (action, 17),
        (action, u64::MAX),
        (weights, 0),
        (weights, 5),
        (weights, 7),
        (weights, u64::MAX),
        (bias, 0),
        (bias, 2),
        (bias, 4),
        (bias, u64::MAX),
    ] {
        let mut changed = bytes.clone();
        changed[offset..offset + 8].copy_from_slice(&number.to_be_bytes());
        refuse(&changed);
    }
}

#[test]
fn version_identity_and_generation_do_not_gain_fallbacks() {
    let original = fixture();
    let bytes = original.canonical_bytes();
    let mut changed = bytes.clone();
    changed[DOMAIN.len() - 1] = b'2';
    assert_eq!(
        decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
        Err(CellHeadDecodeErrorV1::UnsupportedVersion)
    );
    for byte in [b' ', b'/', 0, 255] {
        let mut changed = bytes.clone();
        changed[DOMAIN.len() + 8] = byte;
        assert_eq!(
            decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
            Err(CellHeadDecodeErrorV1::InvalidIdentity)
        );
    }
    let generation = DOMAIN.len() + 8 + original.cell_id().as_str().len();
    let mut changed = bytes;
    changed[generation..generation + 8].fill(0);
    assert_eq!(
        decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
        Err(CellHeadDecodeErrorV1::InvalidGeneration)
    );
}

#[test]
fn original_encoder_threshold_and_parameter_bounds_remain_mandatory() {
    let original = fixture();
    let bytes = original.canonical_bytes();
    let generation = DOMAIN.len() + 8 + original.cell_id().as_str().len();
    let mut changed = bytes.clone();
    changed[generation + 8..generation + 40].fill(0);
    assert_eq!(
        decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
        Err(CellHeadDecodeErrorV1::Head(CellHeadError::EmptyDigest(
            "encoder"
        )))
    );
    for number in [-1, MAX_CELL_HEAD_Q24_V1 + 1] {
        let mut changed = bytes.clone();
        changed[generation + 56..generation + 64].copy_from_slice(&number.to_be_bytes());
        assert_eq!(
            decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
            Err(CellHeadDecodeErrorV1::Head(
                CellHeadError::ThresholdRangeViolation
            ))
        );
    }
    let bias = generation + 80 + original.weights_q24().len() * 8;
    for offset in [generation + 72, bias] {
        for number in [
            i64::MIN,
            -MAX_CELL_HEAD_Q24_V1 - 1,
            MAX_CELL_HEAD_Q24_V1 + 1,
            i64::MAX,
        ] {
            let mut changed = bytes.clone();
            changed[offset..offset + 8].copy_from_slice(&number.to_be_bytes());
            assert_eq!(
                decode_cell_head_canonical_v1(&changed, Digest32::of_bytes(&changed)),
                Err(CellHeadDecodeErrorV1::Head(
                    CellHeadError::ParameterRangeViolation
                ))
            );
        }
    }
}
