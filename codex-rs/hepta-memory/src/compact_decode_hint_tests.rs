//! Exact-position hints are only a faster lookup into the original pure memo.

use pretty_assertions::assert_eq;

use super::super::*;
use super::MAX_ENTRIES_PER_MAP;
use super::MAX_INPUT_PAYLOAD_BYTES;
use super::MAX_RETAINED_PAYLOAD_BYTES;
use super::Memo;

fn fixture() -> CompactPersistenceEvent {
    CompactPersistenceEvent {
        schema_version: COMPACT_PERSISTENCE_SCHEMA_VERSION,
        namespace: COMPACT_PERSISTENCE_NAMESPACE.to_string(),
        sequence: 1,
        operation_id: "hint:original".to_string(),
        authority_epoch: 7,
        owner_epoch: 11,
        generation: 13,
        fencing_token: "hint:fence".to_string(),
        kind: CompactPersistenceEventKind::Reconciled {
            outcome: CompactReconcileOutcome::StillIndeterminate,
        },
        previous_sha256: Sha256Digest::for_bytes(b"previous"),
        event_sha256: Sha256Digest::for_bytes(b"claimed-digest-is-not-authority"),
    }
}

#[test]
fn position_hints_require_complete_json_and_keep_parse_errors_and_limits() {
    let original = fixture();
    let text = serde_json::to_string(&original).expect("complete original JSON");
    let mut memo = Memo::default();
    let first = memo
        .decode_at(&text, /*position*/ 0)
        .expect("initial decode");
    assert_eq!(
        first,
        serde_json::from_str::<CompactPersistenceEvent>(&text).expect("original")
    );
    let retained = memo.retained_bytes;
    let pointer =
        std::sync::Arc::as_ptr(memo.position_hints[0].as_ref().expect("hint is populated"));
    assert_eq!(
        memo.decode_at(&text, /*position*/ 0).expect("exact hint"),
        original
    );
    assert_eq!(memo.retained_bytes, retained);
    assert_eq!(
        std::sync::Arc::as_ptr(memo.position_hints[0].as_ref().expect("same hint")),
        pointer,
    );

    let mut changed = original.clone();
    changed
        .operation_id
        .push_str(":same-position-different-complete-input");
    let changed_text = serde_json::to_string(&changed).expect("changed JSON");
    assert_eq!(
        memo.decode_at(&changed_text, /*position*/ 0)
            .expect("collision"),
        changed
    );
    assert_eq!(
        memo.decode_at(&text, /*position*/ 0)
            .expect("restored JSON"),
        original
    );
    let pretty = serde_json::to_string_pretty(&original).expect("distinct valid input");
    assert_eq!(
        memo.decode_at(&pretty, /*position*/ 0).expect("whitespace"),
        original
    );
    assert_ne!(
        memo.position_hints[0]
            .as_ref()
            .expect("new exact key")
            .text
            .as_ref(),
        text.as_str(),
    );
    assert_eq!(
        memo.decode_at(&text, /*position*/ 0)
            .expect("original again"),
        original
    );

    for invalid in ["", "{", "null", "[]", "{\"sequence\":\"wrong\"}"] {
        for _ in 0..2 {
            let expected = serde_json::from_str::<CompactPersistenceEvent>(invalid)
                .expect_err("original parser rejects");
            let actual = memo
                .decode_at(invalid, /*position*/ 0)
                .expect_err("no error cache");
            assert_eq!(
                (
                    actual.to_string(),
                    actual.line(),
                    actual.column(),
                    actual.classify()
                ),
                (
                    expected.to_string(),
                    expected.line(),
                    expected.column(),
                    expected.classify()
                ),
            );
        }
        assert_eq!(
            memo.decode_at(&text, /*position*/ 0).expect("repair"),
            original
        );
    }

    assert_eq!(
        memo.decode_at(&text, MAX_ENTRIES_PER_MAP)
            .expect("outside hint domain"),
        original
    );
    assert_eq!(
        memo.decode_at(&text, usize::MAX)
            .expect("unbounded hint is not admission"),
        original
    );
    assert_eq!(memo.position_hints.len(), 1);
    let mut exhausted = Memo {
        retained_bytes: MAX_RETAINED_PAYLOAD_BYTES,
        ..Memo::default()
    };
    assert_eq!(
        exhausted
            .decode_at(&text, /*position*/ 0)
            .expect("uncached parse"),
        original
    );
    assert!(exhausted.decoded.is_empty());
    assert!(exhausted.position_hints.is_empty());

    let mut large = original;
    large.operation_id = "x".repeat(MAX_INPUT_PAYLOAD_BYTES + 1);
    let large_text = serde_json::to_string(&large).expect("large original domain");
    let mut oversized = Memo::default();
    assert_eq!(
        oversized
            .decode_at(&large_text, /*position*/ 0)
            .expect("no new cap"),
        large
    );
    assert!(oversized.decoded.is_empty());
    assert!(oversized.position_hints.is_empty());
}
