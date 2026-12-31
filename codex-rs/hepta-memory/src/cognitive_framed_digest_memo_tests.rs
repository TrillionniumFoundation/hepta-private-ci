use super::*;

use std::cell::Cell;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::KgEntityFactDraft;
use crate::KgFactSetDraft;
use crate::KgRelationFactDraft;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::cognitive_kg_store::ProjectionEdge;
use crate::cognitive_kg_store::ProjectionNode;
use crate::cognitive_kg_store::canonical_generation_from_projection;
use crate::cognitive_kg_store::load_canonical_generation_tx;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

#[path = "cognitive_kg_calculation_reference.rs"]
mod reference;

fn original_digest(domain: &[u8], parts: &[&[u8]]) -> Sha256Output {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, domain);
    for part in parts {
        frame_part(&mut hasher, part);
    }
    hasher.finalize()
}

fn local_expected(
    memo: &mut Memo,
    domain: &[u8],
    parts: &[&[u8]],
    calls: &Cell<usize>,
) -> Sha256Output {
    let calculate = || {
        calls.set(calls.get() + 1);
        original_digest(domain, parts)
    };
    match framed_key_bytes(domain, parts) {
        Some(bytes) => memo.expected(domain, parts, bytes, calculate),
        None => calculate(),
    }
}

#[test]
fn complete_framed_inputs_reuse_only_identical_domain_parts_and_binary_values() {
    let mut memo = Memo::default();
    let calls = Cell::new(/*value*/ 0_usize);
    let cases: Vec<(&[u8], Vec<&[u8]>)> = vec![
        (b"domain", vec![]),
        (b"domain", vec![b""]),
        (b"domain", vec![b"a", b"bc"]),
        (b"domain", vec![b"ab", b"c"]),
        (b"domain", vec![b"a", b"bc", b""]),
        (b"other-domain", vec![b"a", b"bc"]),
        (b"domain\0", vec![b"a", b"bc"]),
        (b"domain", vec![b"\0\xff\x80", "完整来源".as_bytes()]),
        (b"domain", vec![b"\xff\xff\xff\xff\xff\xff\xff\xff"]),
        (b"domain", vec![b"\x80\0\0\0\0\0\0\0"]),
    ];
    for (domain, parts) in &cases {
        let expected = original_digest(domain, parts);
        assert_eq!(local_expected(&mut memo, domain, parts, &calls), expected);
    }
    assert_eq!(calls.get(), cases.len());
    for (domain, parts) in cases.iter().rev() {
        assert_eq!(
            local_expected(&mut memo, domain, parts, &calls),
            original_digest(domain, parts),
        );
    }
    assert_eq!(calls.get(), cases.len());
    assert_eq!(memo.entries.len(), cases.len());
    // Exercise both actual conversion callers, not a test-only digest wrapper.
    let node_id = crate::cognitive_intelligence_writer::occurrence_node_id(
        "memory:full",
        /*revision*/ i64::MAX,
        "entity:full",
    );
    let expected = Sha256Digest::from_sha256_output(original_digest(
        b"hepta:cognitive:kg-node-occurrence:v1",
        &[b"memory:full", &i64::MAX.to_be_bytes(), b"entity:full"],
    ));
    assert_eq!(node_id, format!("kg-node:v1:{}", expected.as_str()));
}

#[test]
fn capacity_and_oversized_inputs_keep_complete_original_calculation() {
    let calls = Cell::new(/*value*/ 0_usize);
    let mut memo = Memo {
        max_entries: 2,
        max_retained_bytes: 512,
        ..Memo::default()
    };
    for part in [b"one".as_slice(), b"two", b"three"] {
        assert_eq!(
            local_expected(&mut memo, b"budget", &[part], &calls),
            original_digest(b"budget", &[part]),
        );
    }
    assert_eq!(calls.get(), 3);
    assert_eq!(memo.entries.len(), 2);
    let retained = memo.retained_bytes;
    assert_eq!(
        local_expected(&mut memo, b"budget", &[b"one"], &calls),
        original_digest(b"budget", &[b"one"]),
    );
    assert_eq!(calls.get(), 3);
    for _ in 0..2 {
        assert_eq!(
            local_expected(&mut memo, b"budget", &[b"three"], &calls),
            original_digest(b"budget", &[b"three"]),
        );
    }
    assert_eq!(calls.get(), 5);
    assert_eq!(memo.retained_bytes, retained);
    let mut bytes_limited = Memo {
        max_retained_bytes: 1,
        ..Memo::default()
    };
    for _ in 0..2 {
        assert_eq!(
            local_expected(&mut bytes_limited, b"budget", &[b"one"], &calls),
            original_digest(b"budget", &[b"one"]),
        );
    }
    assert_eq!(calls.get(), 7);
    assert!(bytes_limited.entries.is_empty());
    let mut oversized = vec![0_u8; MAX_KEY_BYTES + 1];
    for last in [1_u8, 2_u8] {
        *oversized.last_mut().expect("large complete input") = last;
        assert!(framed_key_bytes(b"budget", &[&oversized]).is_none());
        assert_eq!(
            expected(b"budget", &[&oversized]),
            original_digest(b"budget", &[&oversized])
        );
    }
    assert_eq!(memo.retained_bytes, retained);
}

fn projection() -> (Vec<ProjectionNode>, Vec<ProjectionEdge>) {
    let first = ProjectionNode {
        node_id: "node:left".to_string(),
        canonical_entity_id: "entity:left".to_string(),
        entity_type: "test_kind".to_string(),
        label: "完整 label".to_string(),
        valid_from: 100,
        valid_to: None,
        memory_id: "memory:left".to_string(),
        memory_revision: 1,
        source_id: "source:left".to_string(),
        source_revision: 1,
    };
    let mut second = first.clone();
    second.node_id = "node:right".to_string();
    second.canonical_entity_id = "entity:right".to_string();
    second.memory_id = "memory:right".to_string();
    let edge = ProjectionEdge {
        edge_id: "edge:one".to_string(),
        canonical_relation_id: "relation:one".to_string(),
        from_node_id: first.node_id.clone(),
        to_node_id: second.node_id.clone(),
        relation: "supports full relation".to_string(),
        valid_from: 100,
        valid_to: None,
        memory_id: "memory:edge".to_string(),
        memory_revision: 1,
        source_id: "source:edge".to_string(),
        source_revision: 1,
    };
    (vec![first, second], vec![edge])
}

#[test]
fn canonical_objects_and_first_errors_match_frozen_original_after_warm_inputs_change() {
    let source = Sha256Digest::for_bytes(b"complete snapshot");
    let vector = Digest32::of_bytes(b"complete vector");
    let (base_nodes, base_edges) = projection();
    for case in 0..17 {
        let (mut nodes, mut edges) = (base_nodes.clone(), base_edges.clone());
        let generation = match case {
            0 => 1,
            1 => {
                nodes[0].label.push_str(" changed");
                1
            }
            2 => {
                nodes[0].source_id.push_str(":changed");
                1
            }
            3 => {
                nodes[0].source_revision = i64::MAX;
                1
            }
            4 => {
                nodes[0].memory_revision = -1;
                1
            }
            5 => {
                nodes[0].node_id.clear();
                0
            }
            6 => {
                nodes[0].canonical_entity_id = "invalid whitespace id".to_string();
                1
            }
            7 => {
                edges[0].relation.push_str(" changed");
                1
            }
            8 => {
                edges[0].source_id.push_str(":changed");
                1
            }
            9 => {
                edges[0].source_revision = i64::MIN;
                1
            }
            10 => {
                edges[0].valid_from += 1;
                1
            }
            11 => {
                edges[0].valid_to = Some(99);
                1
            }
            12 => {
                edges[0].from_node_id = "missing:source".to_string();
                edges[0].memory_revision = -1;
                1
            }
            13 => {
                edges[0].to_node_id = "missing:target".to_string();
                1
            }
            14 => {
                edges.push(edges[0].clone());
                1
            }
            15 => {
                nodes[1].canonical_entity_id = nodes[0].canonical_entity_id.clone();
                nodes[1].label.push_str(" conflict");
                1
            }
            16 => 0,
            _ => unreachable!("finite test case range"),
        };
        let expected = reference::canonical_generation_from_projection(
            generation, &source, vector, &nodes, &edges,
        )
        .map_err(|error| format!("{error:?}"));
        for _ in 0..2 {
            let actual =
                canonical_generation_from_projection(generation, &source, vector, &nodes, &edges)
                    .map_err(|error| format!("{error:?}"));
            assert_eq!(
                actual, expected,
                "whole generation or first error, case {case}"
            );
        }
    }
}

#[tokio::test]
async fn warmed_hashes_recheck_changed_current_support_and_restore_complete_graph() {
    let temp = TempDir::new().expect("framed calculation store");
    let owner = agent_id(/*suffix*/ 207);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout)
        .await
        .expect("actual store");
    let access = CognitiveAccess::agent_private(owner);
    let facts = KgFactSetDraft {
        entities: ["left", "right"]
            .into_iter()
            .map(|key| KgEntityFactDraft {
                key: key.to_string(),
                entity_type: "framed_fact".to_string(),
                label: key.to_string(),
            })
            .collect(),
        relations: vec![KgRelationFactDraft {
            key: "supports".to_string(),
            from_entity_key: "left".to_string(),
            to_entity_key: "right".to_string(),
            relation: "supports".to_string(),
        }],
    };
    for index in 0..2 {
        let content = format!("framed actual source {index}");
        store
            .remember_with_kg(
                &access,
                &source(
                    CognitiveScope::AgentPrivate,
                    &format!("framed-source-{index}"),
                    &content,
                ),
                &MemoryDraft {
                    stable_key: format!("framed-memory-{index}"),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: Vec::new(),
                    },
                },
                &facts,
            )
            .await
            .expect("real complete current projection");
    }
    let mut transaction = store
        .pool
        .begin()
        .await
        .expect("single connection fault window");
    let (scope, generation): (String, i64) = sqlx::query_as(
        "SELECT projection_scope, generation FROM kg_projection ORDER BY projection_scope LIMIT 1",
    )
    .fetch_one(&mut *transaction)
    .await
    .expect("current generation");
    let expected_graph = load_canonical_generation_tx(&mut transaction, &scope, generation)
        .await
        .expect("warm all original current inputs");
    let warm_graph = load_canonical_generation_tx(&mut transaction, &scope, generation)
        .await
        .expect("repeat exact full reads");
    assert_eq!(warm_graph, expected_graph);
    let (memory, revision, relation, original_from): (String, i64, String, i64) = sqlx::query_as(
        "SELECT memory_id, memory_revision, relation_key, valid_from_unix_seconds
         FROM kg_revision_relations ORDER BY memory_id DESC, memory_revision DESC, relation_key DESC LIMIT 1",
    ).fetch_one(&mut *transaction).await.expect("actual later support");
    let original_ddl: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE type = 'trigger' AND name = 'kg_revision_relations_no_update'",
    ).fetch_one(&mut *transaction).await.expect("original exact guard DDL");
    sqlx::query("DROP TRIGGER kg_revision_relations_no_update")
        .execute(&mut *transaction)
        .await
        .expect("test-only fault injection");
    let changed = sqlx::query(
        "UPDATE kg_revision_relations SET valid_from_unix_seconds = ?
         WHERE memory_id = ? AND memory_revision = ? AND relation_key = ?",
    )
    .bind(original_from + 1)
    .bind(&memory)
    .bind(revision)
    .bind(&relation)
    .execute(&mut *transaction)
    .await
    .expect("mutate full current support input");
    assert_eq!(changed.rows_affected(), 1);
    let error = load_canonical_generation_tx(&mut transaction, &scope, generation).await;
    assert!(matches!(error, Err(CognitiveStoreError::Corrupt(message))
        if message == "persisted KG generation digest does not match canonical hepta-kg reconstruction"));
    let repaired = sqlx::query(
        "UPDATE kg_revision_relations SET valid_from_unix_seconds = ?
         WHERE memory_id = ? AND memory_revision = ? AND relation_key = ?",
    )
    .bind(original_from)
    .bind(&memory)
    .bind(revision)
    .bind(&relation)
    .execute(&mut *transaction)
    .await
    .expect("restore exact original support");
    assert_eq!(repaired.rows_affected(), 1);
    let actual = load_canonical_generation_tx(&mut transaction, &scope, generation)
        .await
        .expect("restored full graph");
    assert_eq!(actual, expected_graph);
    // Rollback restores both data and the exact original DDL. No dynamic
    // schema SQL is replayed and no pooled connection sees a missing trigger.
    transaction
        .rollback()
        .await
        .expect("restore original schema atomically");
    let restored_ddl: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE type = 'trigger' AND name = 'kg_revision_relations_no_update'",
    ).fetch_one(&store.pool).await.expect("restored actual trigger");
    assert_eq!(restored_ddl, original_ddl);
    store.pool.close().await;
    drop(store);
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("complete original cold validation");
    let mut transaction = reopened.pool.begin().await.expect("cold generation read");
    let cold = load_canonical_generation_tx(&mut transaction, &scope, generation)
        .await
        .expect("all current rows rebuilt after reopen");
    assert_eq!(cold, expected_graph);
    transaction.rollback().await.expect("finish read");
    reopened.pool.close().await;
}
