use super::super::WireEnvelopeV2;
use super::super::reference_frame_header;
use super::*;
use codex_hepta_types::StableId;

fn valid_frame() -> Vec<u8> {
    WireEnvelopeV2::new(
        StableId::new("schema").unwrap(),
        StableId::new("producer").unwrap(),
        Generation::new(/*value*/ 1).unwrap(),
        b"payload".to_vec(),
    )
    .unwrap()
    .encode()
}

fn with_reply(encoded: &[u8], written: u32, words: [u64; 8]) -> Result<FrameHeader, WireV2Error> {
    frame_header_with(encoded, |_, output, _| {
        for (bytes, word) in output.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            bytes.copy_from_slice(&word.to_le_bytes());
        }
        Ok::<_, ()>(written)
    })
}

#[test]
fn abi_failure_never_falls_back_to_rust_frame_admission() {
    assert_eq!(
        frame_header_with(&valid_frame(), |_, _, _| Err::<u32, ()>(())),
        Err(WireV2Error::NativeBoundary)
    );
}

#[test]
fn malformed_replies_reject_before_typed_fields_or_slices_are_used() {
    let encoded = valid_frame();
    let valid = [1, 0, 60, 68, 75, 1, 0, 0];
    for written in [0, 32, 63, 65, u32::MAX] {
        assert_eq!(
            with_reply(&encoded, written, valid),
            Err(WireV2Error::NativeBoundary)
        );
    }
    for (index, value) in [
        (0, 0),
        (0, 2),
        (1, 8),
        (1, u64::MAX),
        (2, 0),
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
            with_reply(&encoded, /*written*/ 64, words),
            Err(WireV2Error::NativeBoundary),
            "{index} {value}"
        );
    }
    for words in [
        [1, 1, 0, 0, 0, 0, 0, 0],
        [1, 2, 1, 0, 0, 0, 0, 0],
        [1, 3, 2, 0, 0, 0, 0, 0],
        [1, 3, 3, 0, 0, 0, 0, 0],
        [1, 3, 65536, 0, 0, 0, 0, 0],
        [1, 4, 0, 1, 0, 0, 0, 0],
        [1, 5, 0, 0, 1, 0, 0, 0],
        [1, 6, 0, 0, 0, 1, 0, 0],
    ] {
        assert_eq!(
            with_reply(&encoded, /*written*/ 64, words),
            Err(WireV2Error::NativeBoundary)
        );
    }
    assert_eq!(
        with_reply(
            &encoded[..10],
            /*written*/ 64,
            [1, 2, 0, 0, 0, 0, 0, 0]
        ),
        Err(WireV2Error::NativeBoundary)
    );
}

#[test]
fn only_bounded_prefix_and_full_length_cross_the_native_boundary() {
    let encoded = WireEnvelopeV2::new(
        StableId::new("s".repeat(MAX_ID_BYTES)).unwrap(),
        StableId::new("p".repeat(MAX_ID_BYTES)).unwrap(),
        Generation::new(u64::MAX).unwrap(),
        vec![b'x'; MAX_WIRE_PAYLOAD_BYTES],
    )
    .unwrap()
    .encode();
    let expected = reference_frame_header(&encoded).unwrap();
    let actual = frame_header_with(&encoded, |source, output, workspace| {
        assert_eq!(source.len(), 70);
        assert_eq!(
            u64::from_le_bytes(source[8..16].try_into().unwrap()),
            encoded.len() as u64
        );
        assert_eq!(&source[16..], &encoded[..HEADER_FIXED_BYTES]);
        assert!(workspace.is_empty());
        let words = [
            1,
            0,
            expected.schema_end as u64,
            expected.producer_end as u64,
            expected.payload_end as u64,
            expected.generation.get(),
            0,
            0,
        ];
        for (bytes, word) in output.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            bytes.copy_from_slice(&word.to_le_bytes());
        }
        Ok::<_, ()>(64)
    });
    assert_eq!(actual, Ok(expected));
}

#[test]
fn native_consumer_matches_original_header_for_every_byte_mutation() {
    let encoded = valid_frame();
    for index in 0..HEADER_FIXED_BYTES {
        for value in 0..=u8::MAX {
            let mut changed = encoded.clone();
            changed[index] = value;
            assert_eq!(
                frame_header(&changed),
                reference_frame_header(&changed),
                "{index} {value}"
            );
        }
    }
    for length in 0..encoded.len() {
        assert_eq!(
            frame_header(&encoded[..length]),
            reference_frame_header(&encoded[..length]),
            "{length}"
        );
    }
}
