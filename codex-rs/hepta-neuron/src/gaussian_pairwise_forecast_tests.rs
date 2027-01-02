use pretty_assertions::assert_eq;

use super::*;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");
const LAST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t64.bin");

#[test]
fn complete_model_and_original_frames_round_trip_as_forecast_requests() {
    for raw in [SEED, FIRST, LAST] {
        let frame = GaussianPairwiseFrameV1::decode_numeric(raw).unwrap();
        let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
        assert_eq!(&request.as_bytes()[MODEL_OFFSET..STATE_OFFSET], MODEL);
        assert_eq!(&request.as_bytes()[STATE_OFFSET..], raw);
        assert_eq!(
            request.identity(),
            &GaussianPairwiseForecastIdentityV1 {
                request_digest: Digest32::of_bytes(request.as_bytes()),
                full_model_digest: Digest32::of_bytes(MODEL),
                frame_digest: Digest32::of_bytes(raw),
                cursor: frame.cursor(),
                generation: frame.generation(),
                sequence: frame.sequence(),
            }
        );
        assert_eq!(
            GaussianPairwiseForecastRequestV1::decode_transport(request.as_bytes()),
            Ok(request)
        );
        assert_eq!(frame.as_bytes(), raw);
    }
}

#[test]
fn full_model_change_with_same_tag_cannot_reuse_a_forecast_result() {
    let frame = GaussianPairwiseFrameV1::decode_numeric(FIRST).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    // Codec-only readout fixture; decoding never claims a new native execution.
    let result = request
        .decode_output(&0x3fda_aaaa_aaaa_aaac_u64.to_le_bytes())
        .unwrap();
    let mut changed_model = MODEL.to_vec();
    changed_model[1448] ^= 1;
    let changed = GaussianPairwiseForecastRequestV1::capture(&changed_model, &frame).unwrap();
    assert_eq!(&changed_model[32..64], &MODEL[32..64]);
    assert_ne!(
        changed.identity().full_model_digest,
        request.identity().full_model_digest
    );
    assert_eq!(result.verify_request(&request), Ok(()));
    assert_eq!(
        result.verify_request(&changed),
        Err(GaussianPairwiseFrameErrorV1::Binding)
    );
}

#[test]
fn full_mass_change_is_bound_even_when_small_frame_metadata_is_equal() {
    let original = GaussianPairwiseFrameV1::decode_numeric(FIRST).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &original).unwrap();
    let result = request
        .decode_output(&0x3fda_aaaa_aaaa_aaac_u64.to_le_bytes())
        .unwrap();
    let mut raw = FIRST.to_vec();
    raw[160] ^= 1;
    let frame = GaussianPairwiseFrameV1::decode_numeric(&raw).unwrap();
    assert_eq!(&frame.as_bytes()[..160], &original.as_bytes()[..160]);
    let changed = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    assert_eq!(
        result.verify_request(&changed),
        Err(GaussianPairwiseFrameErrorV1::Binding)
    );
}

#[test]
fn terminal_cursor_and_maximum_metadata_sequence_are_read_without_increment() {
    let mut raw = LAST.to_vec();
    raw[64..72].copy_from_slice(&u64::MAX.to_le_bytes());
    raw[80..88].copy_from_slice(&u64::MAX.to_le_bytes());
    let frame = GaussianPairwiseFrameV1::decode_numeric(&raw).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    let output = 0x3f9f_0ff4_d356_61c3_u64.to_le_bytes();
    let result = request.decode_output(&output).unwrap();
    assert_eq!(result.as_bytes(), output);
    assert_eq!(result.identity().cursor, 64);
    assert_eq!(result.identity().sequence, u64::MAX);
    assert_eq!(&request.as_bytes()[STATE_OFFSET..], raw);
    assert_eq!(frame.as_bytes(), raw);
}

#[test]
fn malformed_or_mismatched_input_is_rejected_before_native_dispatch() {
    let frame = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    for length in [
        0,
        request.as_bytes().len() - 1,
        request.as_bytes().len() + 1,
    ] {
        let mut bytes = request.as_bytes().to_vec();
        bytes.resize(length, 0);
        assert_eq!(
            GaussianPairwiseForecastRequestV1::decode_transport(&bytes),
            Err(GaussianPairwiseFrameErrorV1::Length)
        );
    }
    for offset in [0, 8, 16, 24, 32, 40, 48, 56, 64, STATE_OFFSET + 64] {
        let mut bytes = request.as_bytes().to_vec();
        bytes[offset] ^= 1;
        assert!(
            GaussianPairwiseForecastRequestV1::decode_transport(&bytes).is_err(),
            "offset {offset}"
        );
    }
    assert_eq!(
        GaussianPairwiseForecastRequestV1::capture(&MODEL[..MODEL.len() - 1], &frame),
        Err(GaussianPairwiseFrameErrorV1::Length)
    );
}

#[test]
fn output_is_exact_positive_normal_probability_and_keeps_request_identity() {
    let frame = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    for bits in [
        0_u64,
        1,
        (1 << 52) - 1,
        ONE + 1,
        0x7ff0_0000_0000_0000,
        0x7ff8_0000_0000_0000,
        0x8000_0000_0000_0000,
    ] {
        assert_eq!(
            request.decode_output(&bits.to_le_bytes()),
            Err(GaussianPairwiseFrameErrorV1::Numeric)
        );
    }
    assert_eq!(
        request.decode_output(&[0; 7]),
        Err(GaussianPairwiseFrameErrorV1::Length)
    );
    for bits in [1_u64 << 52, 0x3fe0_0000_0000_0000, ONE] {
        let result = request.decode_output(&bits.to_le_bytes()).unwrap();
        assert_eq!(result.positive_probability_bits(), bits);
        assert_eq!(result.identity(), request.identity());
        assert_eq!(result.verify_request(&request), Ok(()));
    }
}
