use super::*;
use pretty_assertions::assert_eq;
use sqlx::Row;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::CognitiveWriteReceipt;
use crate::KgEntityFactDraft;
use crate::KgFactSetDraft;
use crate::KgRelationFactDraft;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::cognitive_intelligence_writer::verify_revision_fact_digests;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;

fn revision(scope: CognitiveScope, content: &str) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope,
        content: content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 100,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    }
}

fn facts() -> KgFactSetDraft {
    KgFactSetDraft {
        entities: ["left", "right", "spare"]
            .into_iter()
            .map(|key| KgEntityFactDraft {
                key: key.to_string(),
                entity_type: "fact".to_string(),
                label: key.to_string(),
            })
            .collect(),
        relations: vec![KgRelationFactDraft {
            key: "relation".to_string(),
            from_entity_key: "left".to_string(),
            to_entity_key: "right".to_string(),
            relation: "supports".to_string(),
        }],
    }
}

async fn append_agent_history(
    store: &CognitiveStore,
    access: &CognitiveAccess,
    previous: Option<&CognitiveWriteReceipt>,
    index: usize,
    facts: &KgFactSetDraft,
) -> CognitiveWriteReceipt {
    let content = format!("identity history {index}");
    let input = source(
        CognitiveScope::AgentPrivate,
        &format!("identity-source-{index}"),
        &content,
    );
    let revision = revision(CognitiveScope::AgentPrivate, &content);
    if let Some(previous) = previous {
        store
            .correct_with_kg(
                access,
                &previous.memory.id.memory_id,
                previous.memory.id.revision,
                &input,
                &revision,
                facts,
            )
            .await
            .expect("actual correction")
    } else {
        store
            .remember_with_kg(
                access,
                &input,
                &MemoryDraft {
                    stable_key: "identity-history".to_string(),
                    revision,
                },
                facts,
            )
            .await
            .expect("actual initial memory")
    }
}

// Only test fault injection bypasses the immutable trigger. Every test reads
// and restores the original exact DDL; production schema and writes are intact.
async fn tamper_stored_id(
    store: &CognitiveStore,
    memory: &str,
    revision: i64,
    key: &str,
    entity: bool,
) {
    const ENTITY_TRIGGER: &str = "CREATE TRIGGER kg_revision_entities_no_update\nBEFORE UPDATE ON kg_revision_entities BEGIN\n    SELECT RAISE(ABORT, 'KG revision entities are immutable');\nEND";
    const RELATION_TRIGGER: &str = "CREATE TRIGGER kg_revision_relations_no_update\nBEFORE UPDATE ON kg_revision_relations BEGIN\n    SELECT RAISE(ABORT, 'KG revision relations are immutable');\nEND";
    let (read, drop_trigger, update, restore) = if entity {
        (
            "SELECT sql FROM sqlite_schema WHERE name = 'kg_revision_entities_no_update'",
            "DROP TRIGGER kg_revision_entities_no_update",
            "UPDATE kg_revision_entities SET canonical_entity_id = 'wrong-stored-identity' WHERE memory_id = ? AND memory_revision = ? AND entity_key = ?",
            ENTITY_TRIGGER,
        )
    } else {
        (
            "SELECT sql FROM sqlite_schema WHERE name = 'kg_revision_relations_no_update'",
            "DROP TRIGGER kg_revision_relations_no_update",
            "UPDATE kg_revision_relations SET canonical_relation_id = 'wrong-stored-identity' WHERE memory_id = ? AND memory_revision = ? AND relation_key = ?",
            RELATION_TRIGGER,
        )
    };
    // Keep SQLite's schema cache and the entire temporary fault window on
    // one connection; concurrent pool checkout must not observe missing DDL.
    let mut tx = store.pool.begin().await.expect("test fault transaction");
    let actual: String = sqlx::query_scalar(read)
        .fetch_one(&mut *tx)
        .await
        .expect("original guard");
    assert_eq!(actual, restore);
    sqlx::query(drop_trigger)
        .execute(&mut *tx)
        .await
        .expect("test fault window");
    let result = sqlx::query(update)
        .bind(memory)
        .bind(revision)
        .bind(key)
        .execute(&mut *tx)
        .await
        .expect("one real stored ID changes");
    assert_eq!(result.rows_affected(), 1);
    sqlx::query(restore)
        .execute(&mut *tx)
        .await
        .expect("restore original exact guard");
    let restored: String = sqlx::query_scalar(read)
        .fetch_one(&mut *tx)
        .await
        .expect("read restored guard");
    assert_eq!(restored, actual);
    tx.commit()
        .await
        .expect("commit test fault with guard restored");
}

#[tokio::test]
async fn warmed_expected_ids_still_reject_changed_noncurrent_stored_ids() {
    for entity in [true, false] {
        let temp = TempDir::new().expect("memo directory");
        let owner = agent_id(/*suffix*/ 195);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await.expect("store");
        let access = CognitiveAccess::agent_private(owner.clone());
        let facts = facts();
        let mut receipt = append_agent_history(
            &store, &access, /*previous*/ None, /*index*/ 0, &facts,
        )
        .await;
        for index in 1..=2 {
            receipt = append_agent_history(&store, &access, Some(&receipt), index, &facts).await;
        }
        verify_revision_fact_digests(&store.pool, &owner)
            .await
            .expect("valid repeated identities");
        // Revision 1 warms the exact key; revision 2 is no longer current.
        // 'spare' has no relation FK references, so all FK checks remain active.
        tamper_stored_id(
            &store,
            receipt.memory.id.memory_id.as_str(),
            /*revision*/ 2,
            if entity { "spare" } else { "relation" },
            entity,
        )
        .await;
        let expected_error = if entity {
            "stored KG entity identity failed canonical recomputation"
        } else {
            "stored KG relation identity failed canonical recomputation"
        };
        assert!(
            matches!(verify_revision_fact_digests(&store.pool, &owner).await,
            Err(CognitiveStoreError::Corrupt(message)) if message == expected_error)
        );
        store.pool.close().await;
        drop(store);
        assert!(matches!(CognitiveStore::open(&owner_layout).await,
            Err(CognitiveStoreError::Corrupt(message)) if message == expected_error));
    }
}

#[tokio::test]
async fn actual_rows_keep_owner_scope_and_all_ordered_relation_inputs_distinct() {
    let temp = TempDir::new().expect("memo contexts");
    let mut memo = ExpectedIdentities::default();
    for owner_suffix in [196, 197] {
        let owner = agent_id(owner_suffix);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout)
            .await
            .expect("owner store");
        let scopes = [
            CognitiveScope::AgentPrivate,
            CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace("one"),
            },
            CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace("two"),
            },
        ];
        for (index, scope) in scopes.into_iter().enumerate() {
            let access = match &scope {
                CognitiveScope::AgentPrivate => CognitiveAccess::agent_private(owner.clone()),
                CognitiveScope::WorkspacePrivate { workspace_sha256 } => {
                    CognitiveAccess::workspace_private(owner.clone(), workspace_sha256.clone())
                }
            };
            let mut facts = facts();
            for (key, from, relation, to) in [
                ("from-changes", "spare", "supports", "right"),
                ("predicate-changes", "left", "opposes", "right"),
                ("to-changes", "left", "supports", "spare"),
            ] {
                facts.relations.push(KgRelationFactDraft {
                    key: key.to_string(),
                    from_entity_key: from.to_string(),
                    to_entity_key: to.to_string(),
                    relation: relation.to_string(),
                });
            }
            let content = format!("scope facts {index}");
            let receipt = store
                .remember_with_kg(
                    &access,
                    &source(scope.clone(), &format!("scope-source-{index}"), &content),
                    &MemoryDraft {
                        stable_key: format!("scope-memory-{index}"),
                        revision: revision(scope.clone(), &content),
                    },
                    &facts,
                )
                .await
                .expect("actual scoped facts");
            let entities = sqlx::query(
                "SELECT entity_key, canonical_entity_id FROM kg_revision_entities WHERE memory_id = ? AND memory_revision = 1 ORDER BY entity_key",
            ).bind(receipt.memory.id.memory_id.as_str()).fetch_all(&store.pool).await.expect("actual entities");
            for row in &entities {
                let key: String = row.get("entity_key");
                let stored: String = row.get("canonical_entity_id");
                assert!(memo.entity_matches(&owner, &scope, &key, &stored));
                assert!(memo.entity_matches(&owner, &scope, &key, &stored));
                assert!(!memo.entity_matches(&agent_id(/*suffix*/ 198), &scope, &key, &stored));
                let other_scope = CognitiveScope::WorkspacePrivate {
                    workspace_sha256: workspace("not-this-scope"),
                };
                assert!(!memo.entity_matches(&owner, &other_scope, &key, &stored));
            }
            let relations = sqlx::query(
                "SELECT from_canonical_entity_id, relation, to_canonical_entity_id, canonical_relation_id FROM kg_revision_relations WHERE memory_id = ? AND memory_revision = 1 ORDER BY relation_key",
            ).bind(receipt.memory.id.memory_id.as_str()).fetch_all(&store.pool).await.expect("actual relations");
            let mut distinct = std::collections::BTreeSet::new();
            for row in &relations {
                let from: String = row.get("from_canonical_entity_id");
                let relation: String = row.get("relation");
                let to: String = row.get("to_canonical_entity_id");
                let stored: String = row.get("canonical_relation_id");
                assert!(distinct.insert(stored.clone()));
                assert!(memo.relation_matches(&owner, &scope, (&from, &relation, &to), &stored));
                assert!(memo.relation_matches(&owner, &scope, (&from, &relation, &to), &stored));
                assert!(!memo.relation_matches(
                    &agent_id(/*suffix*/ 198),
                    &scope,
                    (&from, &relation, &to),
                    &stored
                ));
                let other_scope = CognitiveScope::WorkspacePrivate {
                    workspace_sha256: workspace("not-this-scope"),
                };
                assert!(!memo.relation_matches(
                    &owner,
                    &other_scope,
                    (&from, &relation, &to),
                    &stored
                ));
            }
            assert_eq!(distinct.len(), 4);
        }
        verify_revision_fact_digests(&store.pool, &owner)
            .await
            .expect("all real scopes verify");
        store.pool.close().await;
        drop(store);
        let cold = CognitiveStore::open(&owner_layout)
            .await
            .expect("fresh per-owner cold verifier");
        cold.pool.close().await;
    }
    assert!(memo.timings.reused > 0);
}

#[tokio::test]
async fn valid_history_exceeding_memo_capacity_still_verifies_and_checks_uncached_ids() {
    let temp = TempDir::new().expect("memo budget directory");
    let owner = agent_id(/*suffix*/ 199);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await.expect("store");
    let access = CognitiveAccess::agent_private(owner.clone());
    let mut receipt = None;
    // Actual writer limits stay unchanged: 64 facts per revision. Seventeen
    // revisions create 1088 distinct expected identities in the real history.
    for revision in 0..17 {
        let facts = KgFactSetDraft {
            entities: (0..64)
                .map(|index| {
                    let key = format!("key-{revision:02}-{index:02}");
                    KgEntityFactDraft {
                        label: key.clone(),
                        key,
                        entity_type: "fact".to_string(),
                    }
                })
                .collect(),
            relations: Vec::new(),
        };
        receipt =
            Some(append_agent_history(&store, &access, receipt.as_ref(), revision, &facts).await);
    }
    let receipt = receipt.expect("actual final revision");
    store.pool.close().await;
    drop(store);
    let cold = CognitiveStore::open(&owner_layout)
        .await
        .expect("budget miss falls back during full cold verification");
    let rows = sqlx::query(
        "SELECT entity_key, canonical_entity_id FROM kg_revision_entities WHERE memory_id = ? ORDER BY memory_revision, entity_key",
    ).bind(receipt.memory.id.memory_id.as_str()).fetch_all(&cold.pool).await.expect("actual full history");
    assert_eq!(rows.len(), 1088);
    let mut memo = ExpectedIdentities::default();
    for row in rows {
        let key: String = row.get("entity_key");
        let stored: String = row.get("canonical_entity_id");
        assert!(memo.entity_matches(&owner, &CognitiveScope::AgentPrivate, &key, &stored));
    }
    assert_eq!(memo.entries, MAX_ENTRIES);
    assert!(memo.retained_payload_bytes <= MAX_RETAINED_PAYLOAD_BYTES);
    assert_eq!(memo.timings.uncached, 64);
    // A real stored row beyond the cache capacity must still fail the actual
    // verifier; capacity exhaustion is not permission to skip identity checks.
    tamper_stored_id(
        &cold,
        receipt.memory.id.memory_id.as_str(),
        /*revision*/ 17,
        "key-16-63",
        /*entity*/ true,
    )
    .await;
    assert!(
        matches!(verify_revision_fact_digests(&cold.pool, &owner).await,
        Err(CognitiveStoreError::Corrupt(message)) if message == "stored KG entity identity failed canonical recomputation")
    );
    cold.pool.close().await;
}

#[tokio::test]
async fn projection_reuse_rechecks_each_current_stored_identity_and_rolls_back() {
    for entity in [true, false] {
        let temp = TempDir::new().expect("projection memo directory");
        let owner = agent_id(200);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await.expect("store");
        let access = CognitiveAccess::agent_private(owner);
        let scope = CognitiveScope::AgentPrivate;
        let facts = facts();
        let mut receipts = Vec::new();
        for index in 0..2 {
            let content = format!("projection memo {index}");
            receipts.push(
                store
                    .remember_with_kg(
                        &access,
                        &source(
                            scope.clone(),
                            &format!("projection-source-{index}"),
                            &content,
                        ),
                        &MemoryDraft {
                            stable_key: format!("projection-memory-{index}"),
                            revision: revision(scope.clone(), &content),
                        },
                        &facts,
                    )
                    .await
                    .expect("actual repeated current scoped identities"),
            );
        }
        receipts.sort_by(|left, right| {
            left.memory
                .id
                .memory_id
                .as_str()
                .cmp(right.memory.id.memory_id.as_str())
        });
        let later = receipts.last().expect("second current memory");
        // The query visits the other valid memory first and warms the same
        // expected key. The later stored row must still be compared exactly.
        tamper_stored_id(
            &store,
            later.memory.id.memory_id.as_str(),
            1,
            if entity { "spare" } else { "relation" },
            entity,
        )
        .await;
        let before: (i64, i64) = sqlx::query_as(
            "SELECT (SELECT COUNT(*) FROM memory_heads), (SELECT COUNT(*) FROM kg_projection_generation_receipts)",
        )
        .fetch_one(&store.pool)
        .await
        .expect("before failed projection");
        let result = store
            .remember_with_kg(
                &access,
                &source(scope.clone(), "projection-trigger-source", "trigger"),
                &MemoryDraft {
                    stable_key: "projection-trigger-memory".to_string(),
                    revision: revision(scope, "trigger"),
                },
                &facts,
            )
            .await;
        let expected = if entity {
            "KG entity identity does not match its canonical scoped key"
        } else {
            "KG relation identity does not match its canonical endpoints"
        };
        assert!(
            matches!(result, Err(CognitiveStoreError::Corrupt(message)) if message == expected)
        );
        let after: (i64, i64) = sqlx::query_as(
            "SELECT (SELECT COUNT(*) FROM memory_heads), (SELECT COUNT(*) FROM kg_projection_generation_receipts)",
        )
        .fetch_one(&store.pool)
        .await
        .expect("after failed projection");
        assert_eq!(after, before);
        store.pool.close().await;
    }
}

#[tokio::test]
async fn warmed_generation_calculation_rechecks_mutable_receipt_and_restores_graph() {
    let temp = TempDir::new().expect("generation calculation directory");
    let owner = agent_id(/*suffix*/ 201);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await.expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let facts = facts();
    let _receipt = append_agent_history(
        &store, &access, /*previous*/ None, /*index*/ 0, &facts,
    )
    .await;
    let mut transaction = store.pool.begin().await.expect("fault transaction");
    let (scope, generation, original_digest): (String, i64, String) = sqlx::query_as(
        "SELECT projection_scope, generation, generation_sha256
         FROM kg_projection_generation_semantics ORDER BY generation DESC LIMIT 1",
    )
    .fetch_one(&mut *transaction)
    .await
    .expect("actual persisted generation receipt");
    let expected = crate::cognitive_kg_store::load_canonical_generation_tx(
        &mut transaction,
        &scope,
        generation,
    )
    .await
    .expect("warm complete generation calculation from all actual rows");
    let ddl: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
         WHERE type = 'trigger' AND name = 'kg_projection_generation_semantics_no_update'",
    )
    .fetch_one(&mut *transaction)
    .await
    .expect("exact immutable trigger");
    sqlx::query("DROP TRIGGER kg_projection_generation_semantics_no_update")
        .execute(&mut *transaction)
        .await
        .expect("only test fault injection disables trigger");
    let mut wrong_digest = original_digest.clone();
    wrong_digest.replace_range(
        ..1,
        if original_digest.starts_with('0') {
            "1"
        } else {
            "0"
        },
    );
    sqlx::query(
        "UPDATE kg_projection_generation_semantics SET generation_sha256 = ?
         WHERE projection_scope = ? AND generation = ?",
    )
    .bind(&wrong_digest)
    .bind(&scope)
    .bind(generation)
    .execute(&mut *transaction)
    .await
    .expect("changed current stored claim with identical complete graph inputs");
    let rejected = crate::cognitive_kg_store::load_canonical_generation_tx(
        &mut transaction,
        &scope,
        generation,
    )
    .await;
    assert!(
        matches!(rejected, Err(CognitiveStoreError::Corrupt(message))
        if message == "persisted KG generation digest does not match canonical hepta-kg reconstruction")
    );
    sqlx::query(
        "UPDATE kg_projection_generation_semantics SET generation_sha256 = ?
         WHERE projection_scope = ? AND generation = ?",
    )
    .bind(&original_digest)
    .bind(&scope)
    .bind(generation)
    .execute(&mut *transaction)
    .await
    .expect("repair exact current claim");
    let repaired = crate::cognitive_kg_store::load_canonical_generation_tx(
        &mut transaction,
        &scope,
        generation,
    )
    .await
    .expect("repaired complete graph");
    assert_eq!(repaired, expected);
    transaction
        .rollback()
        .await
        .expect("restore original schema and data");
    let restored_ddl: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
         WHERE type = 'trigger' AND name = 'kg_projection_generation_semantics_no_update'",
    )
    .fetch_one(&store.pool)
    .await
    .expect("trigger restored by rollback");
    assert_eq!(restored_ddl, ddl);
    store.pool.close().await;
    drop(store);
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("full original reopen checks");
    let mut transaction = reopened.pool.begin().await.expect("reopened transaction");
    let actual = crate::cognitive_kg_store::load_canonical_generation_tx(
        &mut transaction,
        &scope,
        generation,
    )
    .await
    .expect("all original rows reloaded after repair");
    assert_eq!(actual, expected);
    transaction.rollback().await.expect("read-only transaction");
    reopened.pool.close().await;
}
