use super::*;

fn initial_words() -> [u64; 14] {
    frame(
        /*previous*/ None,
        Request {
            action: 0,
            attempt: 0,
            generation: 7,
            fence: "fence",
            same_digest: false,
            now: 1000,
            duration: 200,
        },
    )
}

fn encoded_reply(source: &[u8], output: &mut [u8], result: [u64; 6]) {
    for (word, destination) in result.iter().zip(output[..48].chunks_exact_mut(8)) {
        destination.copy_from_slice(&word.to_le_bytes());
    }
    output[48..].copy_from_slice(source);
}

fn assert_boundary(result: Result<Decision, LocalLeaseOutboxError>) {
    assert!(matches!(
        result,
        Err(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        ))
    ));
}

#[test]
fn invocation_failures_cannot_become_stored_corruption_or_domain_failures() {
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: codex_utils_hia_native::NativeBuffer::Source,
            actual: usize::MAX,
        },
    ] {
        assert_boundary(execute_with(initial_words(), |_, _, _| Err(error)));
    }
}

#[test]
fn malformed_replies_are_rejected_before_any_writer_append() {
    let good = [1, 0, 0, 1, 1200, 1250];
    for offset in 0..OUTPUT_BYTES {
        assert_boundary(execute_with(
            initial_words(),
            |source, output, workspace| {
                assert!(workspace.is_empty());
                encoded_reply(source, output, good);
                output[offset] ^= 0x80;
                Ok(OUTPUT_BYTES as u32)
            },
        ));
    }
    for written in [0, 1, 159, 161, u32::MAX] {
        assert_boundary(execute_with(initial_words(), |source, output, _| {
            encoded_reply(source, output, good);
            Ok(written)
        }));
    }
}

#[test]
fn unknown_error_codes_and_invalid_envelopes_never_reuse_or_fall_back() {
    for reply in [
        [1, 3, 0, 0, 0, 0],
        [1, 1, 0, 0, 0, 0],
        [1, 2, 0, 0, 0, 0],
        [1, 2, 15, 0, 0, 0],
        [1, 2, 9, 0, 0, 0],
        [1, 2, 7, 1, 0, 0],
        [1, 0, 0, 0, 1200, 1250],
        [1, 0, 0, 1, 1201, 1251],
        [1, 0, 0, 1, 1200, 1249],
        [1, 0, 0, 1, 1200, 1300],
        [1, 0, 0, u64::MAX, 1200, 1250],
    ] {
        assert_boundary(execute_with(initial_words(), |source, output, _| {
            encoded_reply(source, output, reply);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
}
