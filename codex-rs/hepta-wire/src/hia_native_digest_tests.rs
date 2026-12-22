use super::super::reference_frame_digest;
use super::*;

fn ids() -> (StableId, StableId, Generation) {
    (
        StableId::new("schema").unwrap(),
        StableId::new("producer").unwrap(),
        Generation::new(u64::MAX).unwrap(),
    )
}

fn write_reply(output: &mut [u8], words: [u64; 5], digest: [u8; 32]) {
    for (bytes, word) in output[..40].chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    output[40..].copy_from_slice(&digest);
}

#[test]
fn abi_failure_is_propagated_without_a_reference_hash_fallback() {
    let (schema, producer, generation) = ids();
    assert_eq!(
        frame_digest_with(&schema, &producer, generation, b"payload", |_, _, _| {
            Err::<u32, ()>(())
        }),
        Err(WireV2Error::NativeBoundary)
    );
}

#[test]
fn malformed_digest_widths_and_request_bindings_are_rejected() {
    let (schema, producer, generation) = ids();
    let valid = [1, 7, 6, 8, u64::MAX];
    for width in [0, 32, 71, 73, u32::MAX] {
        assert_eq!(
            frame_digest_with(
                &schema,
                &producer,
                generation,
                b"payload",
                |_, output, _| {
                    write_reply(output, valid, [0x5a; 32]);
                    Ok::<_, ()>(width)
                }
            ),
            Err(WireV2Error::NativeBoundary)
        );
    }
    for index in 0..valid.len() {
        let mut changed = valid;
        changed[index] = changed[index].wrapping_add(/*rhs*/ 1);
        assert_eq!(
            frame_digest_with(
                &schema,
                &producer,
                generation,
                b"payload",
                |_, output, _| {
                    write_reply(output, changed, [0x5a; 32]);
                    Ok::<_, ()>(72)
                }
            ),
            Err(WireV2Error::NativeBoundary)
        );
    }
}

#[test]
fn the_preserved_workspace_cannot_be_rewritten_by_the_native_module() {
    let (schema, producer, generation) = ids();
    for position in [0, 8, 16, 24, 32, 37, 38, 45, 46, 319] {
        assert_eq!(
            frame_digest_with(
                &schema,
                &producer,
                generation,
                b"payload",
                |_, output, workspace| {
                    write_reply(output, [1, 7, 6, 8, u64::MAX], [0x5a; 32]);
                    workspace[position] ^= 1;
                    Ok::<_, ()>(72)
                }
            ),
            Err(WireV2Error::NativeBoundary),
            "{position}"
        );
    }
}

#[test]
fn maximum_payload_is_borrowed_with_fixed_host_buffers_and_no_preimage_copy() {
    let schema = StableId::new("s".repeat(MAX_ID_BYTES)).unwrap();
    let producer = StableId::new("p".repeat(MAX_ID_BYTES)).unwrap();
    let generation = Generation::new(u64::MAX).unwrap();
    let payload = vec![0xa7; MAX_WIRE_PAYLOAD_BYTES];
    let expected = reference_frame_digest(&schema, &producer, generation, &payload);
    let actual = frame_digest_with(
        &schema,
        &producer,
        generation,
        &payload,
        |source, output, workspace| {
            assert_eq!(source.as_ptr(), payload.as_ptr());
            assert_eq!(source.len(), MAX_WIRE_PAYLOAD_BYTES);
            assert_eq!(output.len(), 72);
            assert_eq!(workspace.len(), 608);
            assert_eq!(&workspace[32..160], schema.as_str().as_bytes());
            assert_eq!(&workspace[160..288], producer.as_str().as_bytes());
            workspace[METADATA_BYTES..].fill(/*value*/ 0xa6);
            write_reply(
                output,
                [1, MAX_WIRE_PAYLOAD_BYTES as u64, 128, 128, u64::MAX],
                expected.into_array(),
            );
            Ok::<_, ()>(72)
        },
    );
    assert_eq!(actual, Ok(expected));
}
