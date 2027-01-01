use pretty_assertions::assert_eq;

use super::*;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");
const LAST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t64.bin");

#[test]
fn original_full_frames_round_trip_without_projection() {
    for raw in [SEED, FIRST, LAST] {
        let frame = GaussianPairwiseFrameV1::decode_numeric(raw).unwrap();
        assert_eq!(frame.as_bytes(), raw);
        assert_eq!(frame.digest(), Digest32::of_bytes(raw));
        assert_eq!(frame.mass_bits().count(), GAUSSIAN_PAIRWISE_MASS_COUNT_V1);
        let reencoded: Vec<u8> = frame.mass_bits().flat_map(u64::to_le_bytes).collect();
        assert_eq!(reencoded, raw[160..]);
    }
}

#[test]
fn malformed_full_frame_is_rejected_before_capture() {
    assert_eq!(
        GaussianPairwiseFrameV1::decode_numeric(&SEED[..SEED.len() - 1]),
        Err(GaussianPairwiseFrameErrorV1::Length)
    );
    for (offset, value, expected) in [
        (8, 2_u64, GaussianPairwiseFrameErrorV1::Header),
        (120, 0, GaussianPairwiseFrameErrorV1::Header),
        (152, 1, GaussianPairwiseFrameErrorV1::Header),
        (16, 65, GaussianPairwiseFrameErrorV1::Cursor),
        (64, 1, GaussianPairwiseFrameErrorV1::Cursor),
        (160, 0, GaussianPairwiseFrameErrorV1::Numeric),
        (
            160,
            0x7ff8_0000_0000_0000,
            GaussianPairwiseFrameErrorV1::Numeric,
        ),
        (
            GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 - 8,
            0xbff0_0000_0000_0000,
            GaussianPairwiseFrameErrorV1::Numeric,
        ),
    ] {
        let mut bytes = SEED.to_vec();
        bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        assert_eq!(
            GaussianPairwiseFrameV1::decode_numeric(&bytes),
            Err(expected)
        );
    }
}

#[test]
fn seed_request_and_original_seed_keep_exact_model_and_controls() {
    let seed = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let request = GaussianPairwiseRequestV1::seed(MODEL, seed.generation()).unwrap();
    assert_eq!(request.as_bytes().len(), STATE_OFFSET);
    assert_eq!(&request.as_bytes()[32..1744], MODEL);
    assert_eq!(request.decode_output(SEED), Ok(seed));
    let mut wrong = SEED.to_vec();
    wrong[80..88].copy_from_slice(&1_u64.to_le_bytes());
    assert_eq!(
        request.decode_output(&wrong),
        Err(GaussianPairwiseFrameErrorV1::Binding)
    );
}

#[test]
fn step_request_binds_all_previous_bytes_and_checks_returned_identity() {
    let previous = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let request =
        GaussianPairwiseRequestV1::step(MODEL, &previous, GaussianPairwiseObservationV1::Negative)
            .unwrap();
    assert_eq!(&request.as_bytes()[STATE_OFFSET..], SEED);
    let control = HEADER_BYTES + MODEL_BYTES;
    assert_eq!(
        &request.as_bytes()[control + 80..control + 112],
        previous.digest().as_array()
    );

    // A codec fixture only: original numeric payload, with the new packed
    // profile's full-input identity. This is not a new native execution result.
    let mut output = FIRST.to_vec();
    output[88..120].copy_from_slice(previous.digest().as_array());
    let accepted = GaussianPairwiseFrameV1::decode_numeric(&output).unwrap();
    assert_eq!(request.decode_output(&output), Ok(accepted));
    for offset in [32, 64, 72, 80, 88, 144] {
        let mut wrong = output.clone();
        wrong[offset] ^= 1;
        assert!(request.decode_output(&wrong).is_err());
    }
}

#[test]
fn complete_capture_identity_changes_even_with_equal_small_metadata() {
    let first = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let mut changed = SEED.to_vec();
    changed[160] ^= 1;
    let second = GaussianPairwiseFrameV1::decode_numeric(&changed).unwrap();
    assert_eq!(first.cursor(), second.cursor());
    assert_eq!(first.sequence(), second.sequence());
    assert_ne!(first.digest(), second.digest());
    let a = GaussianPairwiseRequestV1::step(MODEL, &first, GaussianPairwiseObservationV1::Positive)
        .unwrap();
    let b =
        GaussianPairwiseRequestV1::step(MODEL, &second, GaussianPairwiseObservationV1::Positive)
            .unwrap();
    assert_ne!(a, b);
}

#[test]
fn terminal_state_does_not_create_a_next_step_or_forecast() {
    let terminal = GaussianPairwiseFrameV1::decode_numeric(LAST).unwrap();
    assert_eq!(
        GaussianPairwiseRequestV1::step(MODEL, &terminal, GaussianPairwiseObservationV1::Positive),
        Err(GaussianPairwiseFrameErrorV1::Exhausted)
    );
    let previous = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let mut other_model = MODEL.to_vec();
    other_model[32] ^= 1;
    assert_eq!(
        GaussianPairwiseRequestV1::step(
            &other_model,
            &previous,
            GaussianPairwiseObservationV1::Negative
        ),
        Err(GaussianPairwiseFrameErrorV1::Binding)
    );
}
