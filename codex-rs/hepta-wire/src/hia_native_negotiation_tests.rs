use super::*;

fn with_reply(
    local: &NegotiationOffer,
    remote: &NegotiationOffer,
    required: WireCapabilities,
    written: u32,
    words: [u64; 4],
) -> Result<NegotiatedWire, NegotiationError> {
    negotiate_with(local, remote, required, |_, output, _| {
        for (bytes, word) in output.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            bytes.copy_from_slice(&word.to_le_bytes());
        }
        Ok::<_, ()>(written)
    })
}

#[test]
fn source_encodes_offers_without_narrowing_future_versions() {
    let local = NegotiationOffer::new(
        vec![1, 65535],
        WireCapabilities::METADATA_BOUND_DIGEST.union(WireCapabilities::SCHEMA_ADMISSION),
    )
    .unwrap();
    let remote = NegotiationOffer::new(vec![1], WireCapabilities::CURRENT).unwrap();
    let result = negotiate_with(
        &local,
        &remote,
        WireCapabilities::SCHEMA_ADMISSION,
        |source, output, workspace| {
            let words: Vec<u64> = source
                .chunks_exact(/*chunk_size*/ 8)
                .map(|word| u64::from_le_bytes(word.try_into().unwrap()))
                .collect();
            assert_eq!(words, vec![1, 2, 1, 3, 7, 2, 1, 65535, 1]);
            assert!(workspace.is_empty());
            for (bytes, word) in output
                .chunks_exact_mut(/*chunk_size*/ 8)
                .zip([1_u64, 0, 1, 2])
            {
                bytes.copy_from_slice(&word.to_le_bytes());
            }
            Ok::<_, ()>(32)
        },
    );
    assert_eq!(
        result,
        Ok(NegotiatedWire {
            version: WireVersion::V1,
            capabilities: WireCapabilities::SCHEMA_ADMISSION,
        })
    );
}

#[test]
fn abi_failure_never_falls_back_to_successful_rust_negotiation() {
    let offer = NegotiationOffer::current();
    assert_eq!(
        negotiate_with(&offer, &offer, WireCapabilities::NONE, |_, _, _| {
            Err::<u32, ()>(())
        }),
        Err(NegotiationError::NativeBoundary)
    );
}

#[test]
fn malformed_width_header_status_and_success_are_boundary_failures() {
    let offer = NegotiationOffer::current();
    let cases = [
        (0, [1, 0, 2, 7]),
        (31, [1, 0, 2, 7]),
        (33, [1, 0, 2, 7]),
        (u32::MAX, [1, 0, 2, 7]),
        (32, [0, 0, 2, 7]),
        (32, [2, 0, 2, 7]),
        (32, [1, 4, 0, 0]),
        (32, [1, u64::MAX, 0, 0]),
        (32, [1, 0, 0, 7]),
        (32, [1, 0, 3, 7]),
        (32, [1, 0, 2, 0]),
        (32, [1, 0, 2, 8]),
        (32, [1, 0, 2, 3]),
        (32, [1, 0, 1, 7]),
        (32, [1, 0, 1, 6]),
        (32, [1, 2, 0, 7]),
        (32, [1, 1, 0, 0]),
        (32, [1, 2, 1, 7]),
        (32, [1, 2, 0, 3]),
        (32, [1, 3, 8, 0]),
    ];
    for (written, words) in cases {
        assert_eq!(
            with_reply(&offer, &offer, WireCapabilities::NONE, written, words),
            Err(NegotiationError::NativeBoundary),
            "{written} {words:?}"
        );
    }
    let old = NegotiationOffer::new(vec![1], WireCapabilities::CURRENT).unwrap();
    assert_eq!(
        with_reply(
            &old,
            &offer,
            WireCapabilities::NONE,
            /*written*/ 32,
            [1, 0, 2, 7],
        ),
        Err(NegotiationError::NativeBoundary)
    );
}

#[test]
fn malformed_domain_error_payloads_are_boundary_failures() {
    let current = NegotiationOffer::current();
    let future = NegotiationOffer::new(vec![99], WireCapabilities::CURRENT).unwrap();
    for words in [[1, 1, 1, 0], [1, 1, 0, 1], [1, 2, 0, 7]] {
        assert_eq!(
            with_reply(
                &future,
                &current,
                WireCapabilities::NONE,
                /*written*/ 32,
                words,
            ),
            Err(NegotiationError::NativeBoundary)
        );
    }
    let unknown = WireCapabilities(1 << 63);
    for words in [[1, 0, 2, 7], [1, 1, 0, 0], [1, 3, 8, 0], [1, 3, 1 << 63, 1]] {
        assert_eq!(
            with_reply(&future, &current, unknown, /*written*/ 32, words),
            Err(NegotiationError::NativeBoundary)
        );
    }
    assert_eq!(
        with_reply(
            &future,
            &current,
            unknown,
            /*written*/ 32,
            [1, 3, 1 << 63, 0],
        ),
        Err(NegotiationError::UnknownCapabilities(1 << 63))
    );
}

#[test]
fn native_consumer_matches_original_selection_across_versions_and_capabilities() {
    let patterns = [vec![1], vec![2], vec![1, 2], vec![99], vec![1, 2, 65535]];
    for local_versions in &patterns {
        for remote_versions in &patterns {
            for local_bits in 0..8 {
                for remote_bits in 0..8 {
                    let local =
                        NegotiationOffer::new(local_versions.clone(), WireCapabilities(local_bits))
                            .unwrap();
                    let remote = NegotiationOffer::new(
                        remote_versions.clone(),
                        WireCapabilities(remote_bits),
                    )
                    .unwrap();
                    for required_bits in (0..8).chain([8, 1 << 63, u64::MAX]) {
                        let required = WireCapabilities(required_bits);
                        assert_eq!(
                            crate::negotiate(&local, &remote, required),
                            super::super::negotiate_reference(&local, &remote, required),
                            "{local:?} {remote:?} {required:?}"
                        );
                    }
                }
            }
        }
    }
}
