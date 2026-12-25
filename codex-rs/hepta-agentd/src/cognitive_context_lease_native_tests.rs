use super::super::lease_tests::lease;
use super::super::lease_tests::snapshot;
use super::*;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[test]
fn native_cleanup_preserves_exact_nanoseconds_on_both_sides_of_origin() {
    let origin = Instant::now();
    let mut leases = BTreeMap::from([
        ("a".to_string(), lease(origin)),
        ("b".to_string(), lease(origin + Duration::from_nanos(1))),
        ("c".to_string(), lease(origin - Duration::from_nanos(1))),
    ]);
    let expected = BTreeMap::from([("b".to_string(), leases["b"].clone())]);
    cleanup(&mut leases, origin, origin).unwrap();
    assert_eq!(snapshot(&leases), snapshot(&expected));
}

#[test]
fn complete_unicode_receipts_are_interned_without_an_added_string_limit() {
    let origin = Instant::now();
    let wire = "🦀".repeat(300_000);
    let mut value = lease(origin + Duration::from_secs(3600));
    value.wire_receipt_digest = wire.clone();
    let leases = BTreeMap::from([("key".to_string(), value.clone())]);
    let operation = Operation::Validate {
        key: "key",
        wire: &wire,
        retrieval: value.retrieval_context_digest,
        ranker: value.ranker_policy_digest,
    };
    let frame = encode(&leases, origin, origin, operation).unwrap();
    assert_eq!(frame.len(), HEADER + ROW);
    validate_with(
        &leases,
        origin,
        origin,
        operation,
        codex_utils_hia_native::cognitive_context_lease,
    )
    .unwrap();
    let mut changed = wire.clone();
    changed.push('x');
    let error = validate_with(
        &leases,
        origin,
        origin,
        Operation::Validate {
            key: "key",
            wire: &changed,
            retrieval: value.retrieval_context_digest,
            ranker: value.ranker_policy_digest,
        },
        codex_utils_hia_native::cognitive_context_lease,
    )
    .unwrap_err();
    assert!(matches!(
        error,
        CognitiveContextError::Store(super::super::CognitiveStoreError::Conflict(message))
            if message == "context plan receipt changed before final use"
    ));
}

#[test]
fn native_refusal_or_corrupt_cleanup_reply_keeps_the_whole_table_and_allows_retry() {
    let origin = Instant::now();
    let original = BTreeMap::from([
        ("a".to_string(), lease(origin)),
        ("b".to_string(), lease(origin - Duration::from_nanos(1))),
        ("c".to_string(), lease(origin + Duration::from_secs(3600))),
    ]);
    for fault in 0..=10 {
        let mut leases = original.clone();
        let before = snapshot(&leases);
        let result = cleanup_with(&mut leases, origin, origin, |source, output, workspace| {
            if fault == 0 {
                output[0] = 0;
                return Err(NativeAbiError::InvalidRequest);
            }
            let written =
                codex_utils_hia_native::cognitive_context_lease(source, output, workspace)?;
            let base = REPLY_HEADER + source.len();
            match fault {
                1 => return Ok(written - 1),
                2 => put(output, 0, 0),
                3 => put(output, 24, 1),
                4 => output[REPLY_HEADER + 56] ^= 1,
                5 => put(output, 8, 1),
                6 => put(output, 16, 0),
                7 => put(output, base, 3),
                8 => put(output, base + 8, 0),
                9 => {
                    put(output, base, 1);
                    put(output, base + 8, 0);
                }
                10 => return Ok(output.len() as u32 + 1),
                _ => unreachable!(),
            }
            Ok(written)
        });
        assert!(
            matches!(result, Err(CognitiveContextError::ReadUnavailable(_))),
            "fault {fault} must be local unavailability",
        );
        assert_eq!(snapshot(&leases), before, "fault {fault} changed the owner");
        cleanup(&mut leases, origin, origin).unwrap();
        assert_eq!(
            snapshot(&leases),
            snapshot(&BTreeMap::from([("c".to_string(), original["c"].clone())])),
        );
    }
}

#[test]
fn native_validation_preserves_optional_identity_and_rejects_corrupt_echo() {
    let origin = Instant::now();
    let mut value = lease(origin + Duration::from_secs(3600));
    value.retrieval_context_digest = None;
    value.ranker_policy_digest = Some(Digest32::ZERO);
    let leases = BTreeMap::from([("key".to_string(), value)]);
    for (retrieval, ranker, expected) in [
        (
            Some(Digest32::ZERO),
            Some(Digest32::ZERO),
            Some("context retrieval profile changed before final use"),
        ),
        (
            None,
            None,
            Some("context ranker policy changed before final use"),
        ),
        (None, Some(Digest32::ZERO), None),
    ] {
        let before = snapshot(&leases);
        let operation = Operation::Validate {
            key: "key",
            wire: "wire",
            retrieval,
            ranker,
        };
        let result = validate_with(
            &leases,
            origin,
            origin,
            operation,
            codex_utils_hia_native::cognitive_context_lease,
        );
        if let Some(expected) = expected {
            assert!(matches!(
                result,
                Err(CognitiveContextError::Store(super::super::CognitiveStoreError::Conflict(message)))
                    if message == expected
            ));
        } else {
            result.unwrap();
        }
        assert_eq!(snapshot(&leases), before);
    }
    for fault in 0..3 {
        let before = snapshot(&leases);
        let result = validate_with(
            &leases,
            origin,
            origin,
            Operation::Validate {
                key: "key",
                wire: "wire",
                retrieval: None,
                ranker: Some(Digest32::ZERO),
            },
            |source, output, workspace| {
                let written =
                    codex_utils_hia_native::cognitive_context_lease(source, output, workspace)?;
                match fault {
                    0 => put(output, 8, 7),
                    1 => output[REPLY_HEADER] ^= 1,
                    2 => return Err(NativeAbiError::InsufficientBuffer),
                    _ => unreachable!(),
                }
                Ok(written)
            },
        );
        assert!(matches!(
            result,
            Err(CognitiveContextError::ReadUnavailable(_))
        ));
        assert_eq!(snapshot(&leases), before);
    }
}
