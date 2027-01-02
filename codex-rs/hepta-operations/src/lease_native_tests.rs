use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

fn snapshots() -> (OutboxStatusV1, DispatchClaim) {
    let intent = StandaloneSqliteOperationIntentV1 {
        scope_id: StableId::new("scope").unwrap(),
        operation_id: StableId::new("operation").unwrap(),
        expected_predecessor: None,
        destination: StableId::new("destination").unwrap(),
        payload_digest: Digest32::from_array([0xA5; 32]),
        owner_generation: Generation::new(u64::MAX).unwrap(),
    };
    let worker = StableId::new("worker").unwrap();
    let status = OutboxStatusV1 {
        intent: intent.clone(),
        state: DurableOutboxState::Leased,
        fence: u64::MAX,
        attempts: u32::MAX,
        worker_id: Some(worker.clone()),
        lease_until_unix_ms: Some(u64::MAX),
        next_eligible_unix_ms: 0,
        acknowledgement_digest: None,
        created_at_unix_ms: 0,
        updated_at_unix_ms: i64::MAX as u64,
        terminal_at_unix_ms: None,
    };
    let claim = DispatchClaim {
        intent,
        worker_id: worker,
        owner_generation: Generation::new(u64::MAX).unwrap(),
        fence: u64::MAX,
        attempts: u32::MAX,
        expires_at_unix_ms: u64::MAX,
    };
    (status, claim)
}

fn reply(words: [u64; 4]) -> [u8; REPLY_BYTES] {
    let mut output = [0_u8; REPLY_BYTES];
    for (target, word) in output.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    output
}

#[test]
fn serialization_keeps_full_width_values_and_raw_framed_identities() {
    let (status, claim) = snapshots();
    let raw = encode(&status, &claim, -1).unwrap();
    let expected_words: [u64; 20] = [
        1,
        1,
        u64::MAX,
        i64::MAX as u64,
        1,
        u64::MAX,
        u64::MAX,
        u32::MAX.into(),
        u32::MAX.into(),
        1,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        1,
        6,
        6,
        66,
        66,
    ];
    let expected_header: Vec<u8> = expected_words
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect();
    assert_eq!(&raw[..HEADER_BYTES], expected_header);
    let mut expected_body = b"\x05\0scope\x09\0operation\0\0\0\x0b\0destination".to_vec();
    expected_body.extend_from_slice(&[0xA5; 32]);
    let expected_payload = [b"workerworker".as_slice(), &expected_body, &expected_body].concat();
    assert_eq!(&raw[HEADER_BYTES..], expected_payload);
}

#[test]
fn absent_worker_and_predecessor_have_distinct_canonical_extents() {
    let (mut status, mut claim) = snapshots();
    status.worker_id = None;
    status.intent.expected_predecessor = Some(StableId::new("x").unwrap());
    claim.intent.expected_predecessor = Some(StableId::new("xy").unwrap());
    let raw = encode(&status, &claim, 0).unwrap();
    assert_eq!(u64::from_le_bytes(raw[120..128].try_into().unwrap()), 0);
    assert_eq!(u64::from_le_bytes(raw[128..136].try_into().unwrap()), 0);
    assert_eq!(u64::from_le_bytes(raw[144..152].try_into().unwrap()), 67);
    assert_eq!(u64::from_le_bytes(raw[152..160].try_into().unwrap()), 68);
    assert_eq!(raw.len(), HEADER_BYTES + 6 + 67 + 68);
}

#[test]
fn replies_keep_original_domain_error_classes() {
    assert!(decode_reply(&reply([1, 0, 10, 304]), 32, 10, 304).is_ok());
    assert!(matches!(
        decode_reply(&reply([1, 1, 10, 304]), 32, 10, 304),
        Err(DurableOperationError::ClockRollback)
    ));
    assert!(matches!(
        decode_reply(&reply([1, 2, 10, 304]), 32, 10, 304),
        Err(DurableOperationError::StaleLease)
    ));
    assert!(matches!(
        decode_reply(&reply([1, 3, u64::MAX, 304]), 32, -1, 304),
        Err(DurableOperationError::Corrupt(message)) if message == "negative integer"
    ));
}

#[test]
fn malformed_reply_width_schema_decision_or_binding_fails_at_native_boundary() {
    let valid = reply([1, 0, 10, 304]);
    for written in [0, 1, 31, 33, u32::MAX] {
        assert!(matches!(
            decode_reply(&valid, written, 10, 304),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
    for words in [
        [0, 0, 10, 304],
        [2, 0, 10, 304],
        [1, 4, 10, 304],
        [1, u64::MAX, 10, 304],
        [1, 0, 11, 304],
        [1, 0, 10, 303],
        [1, 0, 10, 305],
    ] {
        assert!(matches!(
            decode_reply(&reply(words), 32, 10, 304),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
}

#[test]
fn negative_clock_tag_cannot_be_rebound_to_a_nonnegative_request() {
    assert!(matches!(
        decode_reply(&reply([1, 3, 0, 304]), 32, 0, 304),
        Err(DurableOperationError::NativeBoundary)
    ));
    for tag in [0, 1, 2] {
        assert!(matches!(
            decode_reply(&reply([1, tag, u64::MAX, 304]), 32, -1, 304),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_owner_predicate_preserves_clock_priority_and_exact_snapshot_fencing() {
    let (mut status, claim) = snapshots();
    assert!(validate(&status, &claim, i64::MAX).is_ok());
    status.fence -= 1;
    assert!(matches!(
        validate(&status, &claim, i64::MAX),
        Err(DurableOperationError::StaleLease)
    ));
    status.updated_at_unix_ms = u64::MAX;
    assert!(matches!(
        validate(&status, &claim, i64::MAX),
        Err(DurableOperationError::ClockRollback)
    ));
    assert!(matches!(
        validate(&status, &claim, -1),
        Err(DurableOperationError::Corrupt(message)) if message == "negative integer"
    ));
}
