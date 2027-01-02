use pretty_assertions::assert_eq;

use super::GaussianPriorMigrationErrorV1 as Error;
use super::GaussianPriorMigrationRequestV1;
use crate::GaussianPairwiseFrameV1;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const T1: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");
const T64: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t64.bin");

fn changed_prior() -> Vec<u8> {
    let mut model = MODEL.to_vec();
    model[32] ^= 0x80;
    model[1448..1456].copy_from_slice(&0x3fe0_0000_0000_0000_u64.to_le_bytes());
    model
}

// A deliberately shape-only reply. It does not recompute prior_sum or masses
// and is never presented as a native fixture or a valid arithmetic migration.
fn shape_only_reply(request: &GaussianPriorMigrationRequestV1) -> Vec<u8> {
    let identity = request.identity();
    let mut bytes = vec![0; 17_648];
    bytes[..8].copy_from_slice(b"GPEOUT01");
    for (offset, word) in [
        (8, 1),
        (16, identity.observation_clock_micros),
        (24, identity.old_generation),
        (32, identity.target_generation),
        (40, identity.cursor),
        (48, 1),
        (56, 1),
    ] {
        bytes[offset..offset + 8].copy_from_slice(&word.to_le_bytes());
    }
    bytes[64..].copy_from_slice(&request.as_bytes()[3488..]);
    bytes[64 + 32..64 + 64].copy_from_slice(&request.as_bytes()[1776 + 32..1776 + 64]);
    bytes[64 + 72..64 + 80].copy_from_slice(&identity.target_generation.to_le_bytes());
    bytes
}

#[test]
fn transport_keeps_full_models_state_and_independent_clock_generation() {
    let new_model = changed_prior();
    for raw in [SEED, T1, T64] {
        let previous = GaussianPairwiseFrameV1::decode_numeric(raw).unwrap();
        let request = GaussianPriorMigrationRequestV1::capture_numeric(
            MODEL,
            &new_model,
            &previous,
            41,
            previous.generation() + 9,
        )
        .unwrap();
        assert_eq!(request.as_bytes().len(), 21_072);
        assert_eq!(&request.as_bytes()[64..1776], MODEL);
        assert_eq!(&request.as_bytes()[1776..3488], new_model.as_slice());
        assert_eq!(&request.as_bytes()[3488..], raw);
        assert_eq!(request.identity().cursor, previous.cursor());
        assert_eq!(
            request.identity().target_generation,
            previous.generation() + 9
        );
        assert_eq!(request.identity().observation_clock_micros, 41);
        assert_eq!(
            GaussianPriorMigrationRequestV1::decode_transport(request.as_bytes()),
            Ok(request)
        );
        assert_eq!(previous.as_bytes(), raw);
    }
}

#[test]
fn source_headers_dynamics_tags_and_numeric_sequence_keep_separate_checks() {
    let previous = GaussianPairwiseFrameV1::decode_numeric(T1).unwrap();
    let new_model = changed_prior();
    let capture = |old: &[u8], new: &[u8], frame: &GaussianPairwiseFrameV1, generation| {
        GaussianPriorMigrationRequestV1::capture_numeric(old, new, frame, 0, generation)
    };
    let next = previous.generation() + 1;
    assert_eq!(
        capture(&MODEL[..1711], &new_model, &previous, next),
        Err(Error::Length)
    );
    assert_eq!(
        capture(MODEL, &new_model, &previous, previous.generation()),
        Err(Error::Generation)
    );
    let mut zero_tag = new_model.clone();
    zero_tag[32..64].fill(0);
    assert_eq!(
        capture(MODEL, &zero_tag, &previous, next),
        Err(Error::Header)
    );
    let mut reused_tag = new_model.clone();
    reused_tag[32..64].copy_from_slice(&MODEL[32..64]);
    assert_eq!(
        capture(MODEL, &reused_tag, &previous, next),
        Err(Error::ModelBinding)
    );
    let mut dynamics = new_model.clone();
    dynamics[128] ^= 1;
    assert_eq!(
        capture(MODEL, &dynamics, &previous, next),
        Err(Error::DynamicsChanged)
    );
    let mut bad_sequence = T1.to_vec();
    bad_sequence[80..88].copy_from_slice(&99_u64.to_le_bytes());
    let bad_sequence = GaussianPairwiseFrameV1::decode_numeric(&bad_sequence).unwrap();
    assert!(matches!(
        capture(MODEL, &new_model, &bad_sequence, next),
        Err(Error::Frame(_))
    ));
    let request = capture(MODEL, &new_model, &previous, next).unwrap();
    // Zero is retained as a numeric echo, not asserted to be a real owner clock.
    assert_eq!(request.identity().observation_clock_micros, 0);
    let mut reserved = request.as_bytes().to_vec();
    reserved[56] = 1;
    assert_eq!(
        GaussianPriorMigrationRequestV1::decode_transport(&reserved),
        Err(Error::Header)
    );
}

#[test]
fn reply_checks_envelope_and_every_unchanged_frame_region() {
    let previous = GaussianPairwiseFrameV1::decode_numeric(T1).unwrap();
    let request = GaussianPriorMigrationRequestV1::capture_numeric(
        MODEL,
        &changed_prior(),
        &previous,
        97,
        previous.generation() + 1,
    )
    .unwrap();
    let output = shape_only_reply(&request);
    assert_eq!(
        request.decode_output(&output).unwrap().as_bytes(),
        output.as_slice()
    );
    assert_eq!(request.decode_output(&output[64..]), Err(Error::Length));
    for offset in [0, 8, 16, 24, 32, 40, 48, 56] {
        let mut changed = output.clone();
        changed[offset] ^= 1;
        assert!(
            request.decode_output(&changed).is_err(),
            "envelope offset {offset}"
        );
    }
    for offset in [0, 8, 16, 24, 32, 63, 64, 72, 80, 88, 119, 120, 152] {
        let mut changed = output.clone();
        changed[64 + offset] ^= 1;
        assert!(
            request.decode_output(&changed).is_err(),
            "frame offset {offset}"
        );
    }
}

#[test]
fn shape_parser_retains_all_metadata_and_mass_bytes_without_attesting_arithmetic() {
    let previous = GaussianPairwiseFrameV1::decode_numeric(T1).unwrap();
    let new_model = changed_prior();
    let request = GaussianPriorMigrationRequestV1::capture_numeric(
        MODEL,
        &new_model,
        &previous,
        101,
        previous.generation() + 2,
    )
    .unwrap();
    let original = shape_only_reply(&request);
    let reply = request.decode_output(&original).unwrap();
    assert_eq!(reply.verify_request(&request), Ok(()));
    for offset in [128, 136, 144, 160, 17_576] {
        let mut changed = original.clone();
        changed[64 + offset] ^= 1;
        let decoded = request.decode_output(&changed).unwrap();
        assert_eq!(decoded.as_bytes(), changed.as_slice());
        assert_ne!(decoded.reply_digest(), reply.reply_digest());
    }
    let different_clock = GaussianPriorMigrationRequestV1::capture_numeric(
        MODEL,
        &new_model,
        &previous,
        102,
        previous.generation() + 2,
    )
    .unwrap();
    assert_ne!(different_clock.identity(), request.identity());
    assert_eq!(
        reply.verify_request(&different_clock),
        Err(Error::ReplyBinding)
    );
    assert_eq!(previous.as_bytes(), T1);
}
