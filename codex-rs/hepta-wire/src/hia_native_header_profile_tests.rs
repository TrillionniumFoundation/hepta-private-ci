use super::*;
use crate::WireEnvelope;
use crate::WireEnvelopeV2;
use crate::envelope::reference_frame_header as reference_v1;
use crate::stream::reference_inspect_header;

fn v1_frame() -> Vec<u8> {
    WireEnvelope::new(
        codex_hepta_types::StableId::new("schema").unwrap(),
        codex_hepta_types::StableId::new("producer").unwrap(),
        Generation::new(/*value*/ 1).unwrap(),
        b"payload".to_vec(),
    )
    .unwrap()
    .encode()
}

fn reply(
    encoded: &[u8],
    profile: FrameProfile,
    words: [u64; 8],
) -> Result<FrameHeader, HeaderError> {
    header_with(encoded, profile, |source, output, workspace| {
        assert_eq!(
            u64::from_le_bytes(source[..8].try_into().unwrap()),
            profile as u64
        );
        assert_eq!(
            u64::from_le_bytes(source[8..16].try_into().unwrap()),
            encoded.len() as u64
        );
        assert_eq!(
            &source[16..],
            &encoded[..encoded.len().min(HEADER_FIXED_BYTES)]
        );
        assert!(workspace.is_empty());
        for (bytes, word) in output.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            bytes.copy_from_slice(&word.to_le_bytes());
        }
        Ok::<_, ()>(64)
    })
}

#[test]
fn v1_native_header_matches_original_for_every_header_byte_and_truncation() {
    let encoded = v1_frame();
    for index in 0..HEADER_FIXED_BYTES {
        for value in 0..=u8::MAX {
            let mut changed = encoded.clone();
            changed[index] = value;
            assert_eq!(
                v1_frame_header(&changed),
                reference_v1(&changed),
                "{index} {value}"
            );
        }
    }
    for length in 0..encoded.len() {
        assert_eq!(
            v1_frame_header(&encoded[..length]),
            reference_v1(&encoded[..length]),
            "{length}"
        );
    }
}

#[test]
fn stream_native_header_matches_original_for_both_versions_and_partial_headers() {
    let v1 = v1_frame();
    let v2 = WireEnvelopeV2::new(
        codex_hepta_types::StableId::new("schema").unwrap(),
        codex_hepta_types::StableId::new("producer").unwrap(),
        Generation::new(/*value*/ 1).unwrap(),
        b"payload".to_vec(),
    )
    .unwrap()
    .encode();
    for encoded in [v1, v2] {
        for index in 0..HEADER_FIXED_BYTES {
            for value in 0..=u8::MAX {
                let mut changed = encoded[..HEADER_FIXED_BYTES].to_vec();
                changed[index] = value;
                assert_eq!(
                    stream_frame_length(&changed),
                    reference_inspect_header(&changed).map(|header| header.frame_length),
                    "{index} {value}",
                );
            }
        }
        for length in 0..=HEADER_FIXED_BYTES {
            assert_eq!(
                stream_frame_length(&encoded[..length]),
                reference_inspect_header(&encoded[..length]).map(|header| header.frame_length),
                "{length}",
            );
        }
    }
}

#[test]
fn streaming_profile_admits_required_length_before_the_body_arrives() {
    let encoded = v1_frame();
    let expected = reference_v1(&encoded).unwrap();
    let words = [1, 0, 60, 68, 75, 1, 0, 0];
    assert_eq!(
        reply(&encoded, FrameProfile::EnvelopeV1, words),
        Ok(expected)
    );
    assert_eq!(
        reply(&encoded[..HEADER_FIXED_BYTES], FrameProfile::Stream, words),
        Ok(expected)
    );
    assert_eq!(
        reply(
            &encoded[..HEADER_FIXED_BYTES],
            FrameProfile::EnvelopeV1,
            words
        ),
        Err(HeaderError::NativeBoundary),
    );
}

#[test]
fn untrusted_success_cannot_change_magic_version_lengths_or_generation() {
    let encoded = v1_frame();
    let valid = [1, 0, 60, 68, 75, 1, 0, 0];
    for profile in [FrameProfile::EnvelopeV1, FrameProfile::Stream] {
        for (index, value) in [(0, 0), (4, 0), (5, 3)] {
            let mut changed = encoded.clone();
            changed[index] = value;
            if index == 4 && value == 0 {
                changed[5] = 0;
            }
            assert_eq!(
                reply(&changed, profile, valid),
                Err(HeaderError::NativeBoundary)
            );
        }
        for (index, value) in [
            (0, 0),
            (2, 61),
            (3, 69),
            (4, 76),
            (5, 0),
            (5, 2),
            (6, 1),
            (7, 1),
        ] {
            let mut words = valid;
            words[index] = value;
            assert_eq!(
                reply(&encoded, profile, words),
                Err(HeaderError::NativeBoundary)
            );
        }
        assert_eq!(
            header_with(&encoded, profile, |_, _, _| Err::<u32, ()>(())),
            Err(HeaderError::NativeBoundary),
        );
    }
    assert_eq!(
        reply(&encoded, FrameProfile::EnvelopeV2, valid),
        Err(HeaderError::NativeBoundary)
    );
    assert_eq!(
        reply(
            &encoded[..HEADER_FIXED_BYTES],
            FrameProfile::Stream,
            [1, 7, 0, 0, 0, 0, 0, 0]
        ),
        Err(HeaderError::NativeBoundary),
    );
}
