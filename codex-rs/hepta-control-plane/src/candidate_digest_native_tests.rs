use super::super::PlannerAxisValueV1;
use super::*;
use codex_hepta_types::FixedQ32;

use pretty_assertions::assert_eq;

fn must<T, E: std::fmt::Debug>(result: Result<T, E>, context: &str) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("{context}: {error:?}"),
    }
}

fn identifier(text: &str) -> StableId {
    must(StableId::new(text), "valid original identifier")
}

fn candidate(text: &str, operation: &str) -> PlanCandidateV1 {
    PlanCandidateV1 {
        candidate_id: identifier(text),
        operation_id: identifier(operation),
        plan_digest: Digest32::from_array([0x31; 32]),
        required_owner_ids: Vec::new(),
        final_payload_digests: Vec::new(),
        resource_costs: Vec::new(),
    }
}

fn sample() -> (Vec<u8>, Vec<u8>, ExpectedReply) {
    let expected = ExpectedReply {
        candidates: 1,
        canonical_bytes: 222,
        workspace_bytes: 688,
    };
    let mut reply = vec![0; REPLY_BYTES];
    let mut workspace = vec![0; expected.workspace_bytes];
    for (offset, value) in [(0, 1), (8, 1), (16, 222), (24, 688)] {
        put_word(&mut reply, offset, value);
    }
    for (offset, value) in [
        (0, 1),
        (8, 2),
        (16, 222),
        (24, 0),
        (32, 3),
        (608, 1),
        (616, 222),
        (624, 688),
        (632, 3),
    ] {
        put_word(&mut workspace, offset, value);
    }
    for index in 0..4 {
        let value = 0x0123_4567_89ab_cdef_u64 ^ index as u64;
        reply[32 + index * 8..40 + index * 8].copy_from_slice(&value.to_be_bytes());
        put_word(&mut workspace, 320 + index * 8, value);
    }
    (reply, workspace, expected)
}

#[test]
fn empty_input_has_exact_dynamic_extent() {
    let request = must(candidate_request(&[]), "empty request");
    assert_eq!(request.bytes.len(), 32);
    assert_eq!(word(&request.bytes, 0), 1);
    assert_eq!(word(&request.bytes, 8), 0);
    assert_eq!(word(&request.bytes, 16), 0);
    assert_eq!(word(&request.bytes, 24), 0);
    assert_eq!(
        request.expected,
        ExpectedReply {
            candidates: 0,
            canonical_bytes: 39,
            workspace_bytes: 640,
        }
    );
}

#[test]
fn transport_keeps_candidate_ties_and_all_nested_raw_order() {
    let mut first = candidate("same", "second");
    first.required_owner_ids = vec![identifier("z"), identifier("a"), identifier("z")];
    first.final_payload_digests =
        vec![Digest32::from_array([2; 32]), Digest32::from_array([1; 32])];
    first.resource_costs = vec![
        PlannerAxisValueV1 {
            axis: identifier("x"),
            value: FixedQ32::from_raw(i64::MAX),
        },
        PlannerAxisValueV1 {
            axis: identifier("x"),
            value: FixedQ32::from_raw(i64::MIN),
        },
    ];
    let second = candidate("same", "first");
    let original = vec![first, second];
    let before = original.clone();
    let request = must(candidate_request(&original), "complete raw request");
    assert_eq!(original, before);
    assert_eq!(word(&request.bytes, 8), 2);
    assert_eq!(word(&request.bytes, 16), 3);
    let first_end = 32 + 328 + 3 * 136 + 2 * 32 + 2 * 144;
    assert_eq!(&request.bytes[32 + 144..32 + 150], b"second");
    assert_eq!(&request.bytes[first_end + 144..first_end + 149], b"first");
    assert_eq!(request.bytes[360 + 8], b'z');
    assert_eq!(request.bytes[496 + 8], b'a');
    assert_eq!(request.bytes[632 + 8], b'z');
    assert_eq!(&request.bytes[768..800], &[2; 32]);
    assert_eq!(&request.bytes[800..832], &[1; 32]);
    assert_eq!(
        &request.bytes[832 + 136..832 + 144],
        &i64::MAX.to_le_bytes()
    );
    assert_eq!(
        &request.bytes[976 + 136..976 + 144],
        &i64::MIN.to_le_bytes()
    );
    assert_eq!(request.bytes.len(), first_end + 328);
    assert_eq!(request.expected.workspace_bytes, 640 + 16 * (2 + 3));
}

#[test]
fn complete_private_vectors_can_exceed_one_mib_in_source_and_workspace() {
    let mut row = candidate("large", "payload");
    row.final_payload_digests = vec![Digest32::from_array([7; 32]); 65_536];
    let request = must(candidate_request(&[row]), "original private Vec domain");
    assert!(request.bytes.len() > 1_048_576);
    assert!(request.expected.workspace_bytes > 1_048_576);
    assert_eq!(word(&request.bytes, 16), 65_536);
    assert_eq!(word(&request.bytes, 32 + 312), 65_536);
    assert_eq!(request.bytes.len(), 32 + 328 + 65_536 * 32);
    assert_eq!(request.expected.workspace_bytes, 640 + 16 * 65_537);
    assert_eq!(
        request.expected.canonical_bytes,
        39 + 52 + 5 + 7 + 65_536 * 32
    );
}

#[test]
fn allocation_and_standard_message_arithmetic_reject_overflow() {
    assert!(matches!(
        add_extent(1, usize::MAX, 2),
        Err(RequestError::Extent)
    ));
    assert!(matches!(
        add_extent(isize::MAX as usize, 1, 1),
        Err(RequestError::Extent)
    ));
    assert_eq!(
        add_extent(0, isize::MAX as usize, 1).ok(),
        Some(isize::MAX as usize)
    );
    assert_eq!(
        add_canonical(MAX_CANONICAL_BYTES - 1, 1).ok(),
        Some(MAX_CANONICAL_BYTES)
    );
    assert!(matches!(
        add_canonical(MAX_CANONICAL_BYTES, 1),
        Err(RequestError::Extent)
    ));
    assert!(matches!(
        add_canonical(u64::MAX, 1),
        Err(RequestError::Extent)
    ));
}

#[test]
fn admission_checks_every_reply_byte_and_enforced_workspace_field() {
    let (reply, workspace, expected) = sample();
    assert!(admit(&reply, &workspace, 64, expected).is_ok());
    for offset in 0..reply.len() {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            admit(&changed, &workspace, 64, expected).is_err(),
            "reply byte {offset}"
        );
    }
    for offset in (0..64).chain(128..352).chain(608..640) {
        let mut changed = workspace.clone();
        changed[offset] ^= 1;
        assert!(
            admit(&reply, &changed, 64, expected).is_err(),
            "workspace byte {offset}"
        );
    }
}

#[test]
fn admission_rejects_all_short_frames_and_overlong_extents() {
    let (reply, workspace, expected) = sample();
    for count in 0..reply.len() {
        assert_eq!(
            admit(&reply[..count], &workspace, 64, expected),
            Err(AdmissionError::Frame)
        );
    }
    for count in 0..workspace.len() {
        assert_eq!(
            admit(&reply, &workspace[..count], 64, expected),
            Err(AdmissionError::Frame)
        );
    }
    for written in [0, 1, 63, 65, u32::MAX] {
        assert_eq!(
            admit(&reply, &workspace, written, expected),
            Err(AdmissionError::Frame)
        );
    }
    let mut long_reply = reply.clone();
    long_reply.push(0);
    let mut long_workspace = workspace.clone();
    long_workspace.push(0);
    assert_eq!(
        admit(&long_reply, &workspace, 64, expected),
        Err(AdmissionError::Frame)
    );
    assert_eq!(
        admit(&reply, &long_workspace, 64, expected),
        Err(AdmissionError::Frame)
    );
}

#[test]
fn expected_context_cannot_describe_impossible_empty_or_short_objects() {
    let (reply, workspace, expected) = sample();
    for changed in [
        ExpectedReply {
            candidates: 0,
            ..expected
        },
        ExpectedReply {
            candidates: u64::MAX,
            ..expected
        },
        ExpectedReply {
            canonical_bytes: 39,
            ..expected
        },
        ExpectedReply {
            canonical_bytes: MAX_CANONICAL_BYTES + 1,
            ..expected
        },
    ] {
        assert!(admit(&reply, &workspace, 64, changed).is_err());
    }
    let mut changed_reply = reply.clone();
    let mut changed_workspace = workspace.clone();
    put_word(&mut changed_reply, 8, 0);
    put_word(&mut changed_reply, 16, 39);
    put_word(&mut changed_workspace, 16, 39);
    put_word(&mut changed_workspace, 608, 0);
    put_word(&mut changed_workspace, 616, 39);
    assert_eq!(
        admit(
            &changed_reply,
            &changed_workspace,
            64,
            ExpectedReply {
                candidates: 0,
                canonical_bytes: 39,
                ..expected
            }
        ),
        Err(AdmissionError::Metadata),
    );
}
