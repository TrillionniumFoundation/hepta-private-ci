use super::ExpectedOccurrenceNodeIds;
use super::MAX_KEY_PAYLOAD_BYTES;

use pretty_assertions::assert_eq;

use crate::cognitive_intelligence_writer::framed_digest;

// Exact original occurrence_node_id body, with only the test-local name changed.
// It does not call the new context or inspect its retained entries.
fn original_occurrence_node_id(memory: &str, revision: i64, entity_key: &str) -> String {
    format!(
        "kg-node:v1:{}",
        framed_digest(
            b"hepta:cognitive:kg-node-occurrence:v1",
            &[
                memory.as_bytes(),
                &revision.to_be_bytes(),
                entity_key.as_bytes()
            ],
        )
        .as_str()
    )
}

#[test]
fn complete_tuple_reuse_preserves_original_occurrence_identity() {
    let mut context = ExpectedOccurrenceNodeIds::default();
    let cases = [
        ("memory:a", 1, "entity:a"),
        ("memory:a", 2, "entity:a"),
        ("memory:b", 1, "entity:a"),
        ("memory:a", 1, "entity:b"),
        ("ab", 1, "c"),
        ("a", 1, "bc"),
        ("a\0b", i64::MIN, "c"),
        ("a", i64::MIN, "b\0c"),
        ("", 0, ""),
        ("完整记忆", i64::MAX, "实体"),
    ];
    for _ in 0..4 {
        for (memory, revision, key) in cases {
            assert_eq!(
                context.node_id(memory, revision, key),
                original_occurrence_node_id(memory, revision, key),
            );
        }
    }
    assert_eq!(context.entries, cases.len());

    // Reusing the allocation is not reusing its old contents or old revision.
    let mut memory = "memory:a".to_string();
    for revision in [1_i64, 2_i64, -1_i64] {
        memory.push('x');
        assert_eq!(
            context.node_id(&memory, revision, "entity:a"),
            original_occurrence_node_id(&memory, revision, "entity:a"),
        );
    }
}

#[test]
fn missing_and_over_limit_tuples_keep_complete_original_calculation() {
    let mut context = ExpectedOccurrenceNodeIds {
        max_entries: 1,
        ..ExpectedOccurrenceNodeIds::default()
    };
    assert_eq!(
        context.node_id("first", /*revision*/ 1, "entity"),
        original_occurrence_node_id("first", /*revision*/ 1, "entity"),
    );
    let retained = context.retained_payload_bytes;
    for _ in 0..3 {
        for (memory, revision, entity) in [
            ("missing-node-memory", 1, "missing-node-key"),
            ("first", 2, "entity"),
            ("first", 1, "different-entity"),
        ] {
            assert_eq!(
                context.node_id(memory, revision, entity),
                original_occurrence_node_id(memory, revision, entity),
            );
        }
    }
    assert_eq!(
        (context.entries, context.retained_payload_bytes),
        (1, retained)
    );

    let mut no_payload = ExpectedOccurrenceNodeIds {
        max_retained_payload_bytes: 0,
        ..ExpectedOccurrenceNodeIds::default()
    };
    assert_eq!(
        no_payload.node_id("memory", /*revision*/ i64::MIN, "entity"),
        original_occurrence_node_id("memory", /*revision*/ i64::MIN, "entity"),
    );
    assert_eq!(
        (no_payload.entries, no_payload.retained_payload_bytes),
        (0, 0)
    );

    let mut oversized = ExpectedOccurrenceNodeIds::default();
    let long = "x".repeat(/*n*/ MAX_KEY_PAYLOAD_BYTES + 1);
    for _ in 0..2 {
        assert_eq!(
            oversized.node_id(&long, /*revision*/ i64::MAX, "entity"),
            original_occurrence_node_id(&long, /*revision*/ i64::MAX, "entity"),
        );
    }
    assert_eq!(
        (oversized.entries, oversized.retained_payload_bytes),
        (0, 0)
    );
}
