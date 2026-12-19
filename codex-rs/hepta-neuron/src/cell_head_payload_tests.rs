use pretty_assertions::assert_eq;

use super::*;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::SharedFeatureBatchV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::cell_test_support::checked;
use crate::cell_test_support::id;

const Q: i64 = 1 << 24;

fn make_head(
    cell: StableId,
    shape: [usize; 2],
    weights: Vec<i64>,
    bias: Vec<i64>,
    threshold: i64,
) -> CellHeadV1 {
    let generation = checked(Generation::new(/*value*/ 7));
    let encoder = Digest32::of_bytes(b"payload-encoder");
    let head = canonical_cell_head_digest_v1(
        &cell, generation, encoder, shape[0], shape[1], &weights, &bias, threshold,
    );
    checked(CellHeadV1::new(
        cell, generation, encoder, head, shape[0], shape[1], weights, bias, threshold,
    ))
}

fn fixture() -> CellHeadV1 {
    make_head(
        id("cell:payload"), [2, 2],
        vec![Q, 0, -Q, Q / 2, Q / 2, Q / 2, 0, Q / 4],
        vec![Q / 4, -Q / 8, Q / 8, Q / 4], Q / 2,
    )
}

// The independently retained fixture head is the identity source here. In a
// host the pin comes from its existing owner/registry and model definitions.
fn pin(head: &CellHeadV1, bytes: &[u8]) -> CellHeadPayloadPinV1 {
    CellHeadPayloadPinV1 {
        payload_digest: Digest32::of_bytes(bytes),
        cell_id: head.cell_id().clone(), generation: head.generation(),
        encoder_digest: head.encoder_digest(), head_digest: head.head_digest(),
        input_width: head.input_width(), action_width: head.action_width(),
    }
}

// Updating only this transport pin lets malformed-body tests reach the parser.
// The independent semantic identity remains unchanged.
fn load_test_body(bytes: &[u8], expected: &CellHeadPayloadPinV1)
    -> Result<CellHeadV1, CellHeadPayloadErrorV1>
{
    let mut transport = expected.clone();
    transport.payload_digest = Digest32::of_bytes(bytes);
    load_pinned_cell_head_payload_v1(bytes, &transport)
}

struct FixtureEncoder;

impl SharedEncoderDriver for FixtureEncoder {
    fn encode(&mut self, request: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>
    {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn batch(features: Vec<i64>, cell: StableId, encoder: Digest32, generation: Generation)
    -> SharedFeatureBatchV1
{
    let request = SharedEncoderRequestV1 {
        request_id: id("execution:cell-head-payload"), generation, encoder_digest: encoder,
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    let mut owner = checked(SharedEncoderOwnerV1::new(encoder, generation, FixtureEncoder));
    checked(owner.encode_for_cells(&request, &[cell]))
}

#[test]
fn canonical_bytes_roundtrip_preserves_actual_evaluation_and_all_digests() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    // Independently framed big-endian fixture, including signed parameters.
    assert_eq!(head.head_digest().to_string(),
        "1f24357e8dcfbd614dcffbfc3499e40fc3123ed7abede395a8fc663d3384cc8a");
    assert_eq!(Digest32::of_bytes(&bytes).to_string(),
        "fe78925343aa53e2f26ae76575ba2c310c33e1bc9401c10c10d2b1ffe5846a21");
    assert_eq!(bytes.len(), 208);
    assert_ne!(Digest32::of_bytes(&bytes), head.head_digest());
    let loaded = checked(load_pinned_cell_head_payload_v1(&bytes, &pin(&head, &bytes)));
    assert_eq!(loaded, head);
    assert_eq!(checked(encode_cell_head_payload_v1(&loaded)), bytes);
    for (features, logits, value, uncertainty, abstain) in [
        (vec![Q / 2, Q], [3 * Q / 4, -Q / 8], 7 * Q / 8, Q / 2, false),
        (vec![Q, 2 * Q], [5 * Q / 4, -Q / 8], 13 * Q / 8, 3 * Q / 4, true),
    ] {
        let features = batch(features, head.cell_id().clone(), head.encoder_digest(), head.generation());
        let actual = checked(loaded.evaluate(&features));
        assert_eq!(actual, checked(head.evaluate(&features)));
        assert_eq!(actual.action_logits_q24.as_ref(), &logits);
        assert_eq!((actual.value_q24, actual.uncertainty_q24, actual.abstain),
            (value, uncertainty, abstain));
    }
}

#[test]
fn every_external_identity_and_content_pin_is_required() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    let expected = pin(&head, &bytes);
    let mut wrong = expected.clone();
    wrong.payload_digest = Digest32::of_bytes(b"other bytes");
    assert_eq!(load_pinned_cell_head_payload_v1(&bytes, &wrong),
        Err(CellHeadPayloadErrorV1::PayloadDigestMismatch));
    for field in 0..4 {
        let mut wrong = expected.clone();
        match field {
            0 => wrong.cell_id = id("cell:other"),
            1 => wrong.generation = checked(head.generation().next()),
            2 => wrong.encoder_digest = Digest32::of_bytes(b"other encoder"),
            _ => wrong.head_digest = Digest32::of_bytes(b"other head"),
        }
        assert_eq!(load_pinned_cell_head_payload_v1(&bytes, &wrong),
            Err(CellHeadPayloadErrorV1::IdentityMismatch));
    }
    for field in 0..2 {
        let mut wrong = expected.clone();
        if field == 0 { wrong.input_width = 3; } else { wrong.action_width = 3; }
        assert_eq!(load_pinned_cell_head_payload_v1(&bytes, &wrong),
            Err(CellHeadPayloadErrorV1::ShapeMismatch));
    }
    for field in 0..5 {
        let mut invalid = expected.clone();
        match field {
            0 => invalid.payload_digest = Digest32::ZERO,
            1 => invalid.encoder_digest = Digest32::ZERO,
            2 => invalid.head_digest = Digest32::ZERO,
            3 => invalid.input_width = 0,
            _ => invalid.action_width = 0,
        }
        assert_eq!(load_pinned_cell_head_payload_v1(&bytes, &invalid),
            Err(CellHeadPayloadErrorV1::InvalidPin));
    }
}

#[test]
fn version_truncation_and_trailing_bytes_have_no_alternate_decoding() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    let expected = pin(&head, &bytes);
    for length in 0..bytes.len() {
        assert_eq!(load_test_body(&bytes[..length], &expected),
            Err(CellHeadPayloadErrorV1::Truncated));
    }
    let mut changed = bytes.clone();
    changed.push(0);
    assert_eq!(load_test_body(&changed, &expected), Err(CellHeadPayloadErrorV1::TrailingBytes));
    let mut changed = bytes.clone();
    changed[8..10].copy_from_slice(&2_u16.to_be_bytes());
    assert_eq!(load_test_body(&changed, &expected), Err(CellHeadPayloadErrorV1::UnsupportedVersion(2)));
    let mut changed = bytes.clone();
    changed[0] ^= 1;
    assert_eq!(load_test_body(&changed, &expected), Err(CellHeadPayloadErrorV1::InvalidHeader));
    for id_length in [0_u16, 129] {
        let mut changed = bytes.clone();
        changed[10..12].copy_from_slice(&id_length.to_be_bytes());
        assert_eq!(load_test_body(&changed, &expected), Err(CellHeadPayloadErrorV1::InvalidHeader));
    }
}

#[test]
fn semantic_digest_and_original_parameter_domain_reject_changed_bodies() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    let expected = pin(&head, &bytes);
    // Header ends at byte 112 for the fixed twelve-byte cell identifier.
    let mut changed = bytes.clone();
    changed[112..120].copy_from_slice(&(Q + 1).to_be_bytes());
    assert_eq!(load_pinned_cell_head_payload_v1(&changed, &expected),
        Err(CellHeadPayloadErrorV1::PayloadDigestMismatch));
    assert_eq!(load_test_body(&changed, &expected),
        Err(CellHeadPayloadErrorV1::Head(CellHeadError::ParameterDigestMismatch)));
    let mut weights = head.weights_q24().to_vec();
    weights[0] += 1;
    let other = make_head(head.cell_id().clone(), [2, 2], weights, head.bias_q24().to_vec(), Q / 2);
    let other_bytes = checked(encode_cell_head_payload_v1(&other));
    // Even a self-consistent replacement semantic digest cannot replace the pin.
    assert_eq!(load_test_body(&other_bytes, &expected), Err(CellHeadPayloadErrorV1::IdentityMismatch));
    for offset in [112, 176] {
        let mut changed = bytes.clone();
        changed[offset..offset + 8].copy_from_slice(&(MAX_CELL_HEAD_Q24_V1 + 1).to_be_bytes());
        assert_eq!(load_test_body(&changed, &expected),
            Err(CellHeadPayloadErrorV1::Head(CellHeadError::ParameterRangeViolation)));
    }
    for threshold in [-1, MAX_CELL_HEAD_Q24_V1 + 1] {
        let mut changed = bytes.clone();
        changed[104..112].copy_from_slice(&threshold.to_be_bytes());
        assert_eq!(load_test_body(&changed, &expected),
            Err(CellHeadPayloadErrorV1::Head(CellHeadError::ThresholdRangeViolation)));
    }
}

#[test]
fn bounded_shape_is_checked_before_parameters_and_maximum_head_roundtrips() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    let expected = pin(&head, &bytes);
    for (offset, width) in [(96, 0_u32), (96, u32::MAX), (100, 0_u32), (100, u32::MAX)] {
        let mut changed = bytes.clone();
        changed[offset..offset + 4].copy_from_slice(&width.to_be_bytes());
        assert_eq!(load_test_body(&changed, &expected), Err(CellHeadPayloadErrorV1::InvalidShape));
    }
    let rows = MAX_CELL_HEAD_ACTION_WIDTH_V1 + 2;
    let maximum = make_head(
        id(&"a".repeat(/*n*/ 128)),
        [MAX_CELL_HEAD_INPUT_WIDTH_V1, MAX_CELL_HEAD_ACTION_WIDTH_V1],
        vec![0; rows * MAX_CELL_HEAD_INPUT_WIDTH_V1], vec![0; rows], /*threshold*/ 0,
    );
    let mut bytes = checked(encode_cell_head_payload_v1(&maximum));
    assert_eq!(bytes.len(), MAX_CELL_HEAD_PAYLOAD_BYTES_V1);
    assert_eq!(bytes.len(), 590_196);
    let expected = pin(&maximum, &bytes);
    assert_eq!(checked(load_pinned_cell_head_payload_v1(&bytes, &expected)), maximum);
    bytes.push(0);
    assert_eq!(load_pinned_cell_head_payload_v1(&bytes, &expected),
        Err(CellHeadPayloadErrorV1::CapacityExceeded));
}

#[test]
fn loaded_head_keeps_actual_feature_binding_and_output_domain_checks() {
    let head = fixture();
    let bytes = checked(encode_cell_head_payload_v1(&head));
    let loaded = checked(load_pinned_cell_head_payload_v1(&bytes, &pin(&head, &bytes)));
    let cell = head.cell_id().clone();
    let encoder = head.encoder_digest();
    let generation = head.generation();
    let cases = [
        (batch(vec![Q / 2, Q], cell.clone(), encoder, checked(generation.next())), CellHeadError::GenerationMismatch),
        (batch(vec![Q / 2, Q], cell.clone(), Digest32::of_bytes(b"other encoder"), generation), CellHeadError::EncoderBindingMismatch),
        (batch(vec![Q / 2, Q], id("cell:other"), encoder, generation), CellHeadError::CellNotInBatch),
        (batch(vec![Q], cell.clone(), encoder, generation), CellHeadError::FeatureWidthMismatch),
        // Legal feature words can produce negative uncertainty or a score > 8.
        (batch(vec![0, -2 * Q], cell.clone(), encoder, generation), CellHeadError::OutputRangeViolation),
        (batch(vec![8 * Q, 0], cell, encoder, generation), CellHeadError::OutputRangeViolation),
    ];
    for (features, error) in cases {
        assert_eq!(loaded.evaluate(&features), Err(error));
        assert_eq!(loaded.evaluate(&features), head.evaluate(&features));
    }
}
