use super::*;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::ForgetMemoryDraft;
use crate::KgEntityFactDraft;
use crate::KgFactSetDraft;
use crate::KgRelationFactDraft;
use crate::LedgerSourceKind;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::SourceDraft;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

fn source(index: usize, content: &str) -> SourceDraft {
    SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: format!("fact-page-{index}"),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: 100,
    }
}

fn revision(content: &str) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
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
        entities: ["left", "right"]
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

fn values(rows: &[SqliteRow], fields: &[&str]) -> Vec<(Vec<String>, i64)> {
    rows.iter()
        .map(|row| {
            (
                fields
                    .iter()
                    .map(|field| row.get::<String, _>(*field))
                    .collect(),
                row.get("source_revision"),
            )
        })
        .collect()
}

#[tokio::test]
async fn paged_facts_match_original_queries_keep_snapshot_and_reject_old_revision_tamper() {
    let temp = TempDir::new().expect("fact batch directory");
    let owner = agent_id(/*suffix*/ 194);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await.expect("store");
    let access = CognitiveAccess::agent_private(owner.clone());
    let content = "fact revision 0";
    let mut receipt = store
        .remember_with_kg(
            &access,
            &source(/*index*/ 0, content),
            &MemoryDraft {
                stable_key: "fact-pages".to_string(),
                revision: revision(content),
            },
            &facts(),
        )
        .await
        .expect("initial facts");
    for index in 1..=32 {
        let content = format!("fact revision {index}");
        receipt = store
            .correct_with_kg(
                &access,
                &receipt.memory.id.memory_id,
                receipt.memory.id.revision,
                &source(index, &content),
                &revision(&content),
                &facts(),
            )
            .await
            .expect("append actual historical facts");
    }
    // A second real store/pool commits after the first page is observed. It
    // must not extend this verifier's read snapshot or alter its old rows.
    let writer = CognitiveStore::open(&owner_layout)
        .await
        .expect("second pool");
    let mut transaction = store.pool.begin().await.expect("read snapshot");
    let expected: Vec<(String, i64)> = sqlx::query_as(
        "SELECT s.memory_id, s.memory_revision
         FROM kg_revision_fact_sets s JOIN memory_revisions m
           ON m.memory_id = s.memory_id AND m.revision = s.memory_revision
         WHERE m.owner_agent_id = ? ORDER BY s.memory_id, s.memory_revision",
    )
    .bind(owner.as_str())
    .fetch_all(&mut *transaction)
    .await
    .expect("original header query");
    assert_eq!(expected.len(), 33);
    let mut page = read_page(&mut transaction, &owner, /*cursor*/ None)
        .await
        .expect("first page");
    assert_eq!(page.len(), 32);
    let content = "fact revision 33";
    receipt = writer
        .correct_with_kg(
            &access,
            &receipt.memory.id.memory_id,
            receipt.memory.id.revision,
            &source(/*index*/ 33, content),
            &revision(content),
            &facts(),
        )
        .await
        .expect("concurrent append commits");
    let mut observed = Vec::new();
    let mut page_count = 0;
    while !page.is_empty() {
        page_count += 1;
        let last = page.last().expect("nonempty page");
        let cursor = (
            last.get::<String, _>("memory_id"),
            last.get::<i64, _>("memory_revision"),
        );
        let mut remaining = page.as_slice();
        while !remaining.is_empty() {
            let (batch, rest) = remaining.split_at(batch_len(remaining).expect("batch budget"));
            let (entities, relations) = read_batch(&mut transaction, batch)
                .await
                .expect("batch read");
            for ((header, entity_rows), relation_rows) in batch.iter().zip(entities).zip(relations)
            {
                let memory_id: String = header.get("memory_id");
                let revision: i64 = header.get("memory_revision");
                let original_entities = sqlx::query(
                    "SELECT entity_key, canonical_entity_id, entity_type, label, source_id, source_revision
                     FROM kg_revision_entities WHERE memory_id = ? AND memory_revision = ? ORDER BY entity_key",
                ).bind(&memory_id).bind(revision).fetch_all(&mut *transaction).await.expect("original entity query");
                let original_relations = sqlx::query(
                    "SELECT relation_key, canonical_relation_id, from_entity_key, from_canonical_entity_id,
                            to_entity_key, to_canonical_entity_id, relation, source_id, source_revision
                     FROM kg_revision_relations WHERE memory_id = ? AND memory_revision = ? ORDER BY relation_key",
                ).bind(&memory_id).bind(revision).fetch_all(&mut *transaction).await.expect("original relation query");
                let entity_fields = [
                    "entity_key",
                    "canonical_entity_id",
                    "entity_type",
                    "label",
                    "source_id",
                ];
                let relation_fields = [
                    "relation_key",
                    "canonical_relation_id",
                    "from_entity_key",
                    "from_canonical_entity_id",
                    "to_entity_key",
                    "to_canonical_entity_id",
                    "relation",
                    "source_id",
                ];
                assert_eq!(
                    values(&entity_rows, &entity_fields),
                    values(&original_entities, &entity_fields)
                );
                assert_eq!(
                    values(&relation_rows, &relation_fields),
                    values(&original_relations, &relation_fields)
                );
                observed.push((memory_id, revision));
            }
            remaining = rest;
        }
        page = read_page(&mut transaction, &owner, Some(&cursor))
            .await
            .expect("next snapshot page");
    }
    assert_eq!(page_count, 2);
    assert_eq!(observed, expected);
    transaction.commit().await.expect("close read snapshot");
    let reason = "withdraw batch history";
    writer
        .forget_with_kg(
            &access,
            &receipt.memory.id.memory_id,
            receipt.memory.id.revision,
            &source(/*index*/ 34, reason),
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: reason.to_string(),
                valid_from_unix_seconds: 100,
                citations: Vec::new(),
            },
        )
        .await
        .expect("zero-fact tombstone");
    store.pool.close().await;
    writer.pool.close().await;
    drop(store);
    drop(writer);
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("all 35 revisions verify cold");
    let mut fault_transaction = reopened.pool.begin().await.expect("fault transaction");
    let trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE name = 'kg_revision_entities_no_update'",
    )
    .fetch_one(&mut *fault_transaction)
    .await
    .expect("actual original trigger");
    const ENTITY_TRIGGER: &str = "CREATE TRIGGER kg_revision_entities_no_update\nBEFORE UPDATE ON kg_revision_entities BEGIN\n    SELECT RAISE(ABORT, 'KG revision entities are immutable');\nEND";
    assert_eq!(trigger, ENTITY_TRIGGER);
    sqlx::query("DROP TRIGGER kg_revision_entities_no_update")
        .execute(&mut *fault_transaction)
        .await
        .expect("fault injection");
    sqlx::query("UPDATE kg_revision_entities SET label = label || ' historical tamper' WHERE memory_id = ? AND memory_revision = 1")
        .bind(receipt.memory.id.memory_id.as_str()).execute(&mut *fault_transaction).await.expect("tamper only old noncurrent facts");
    sqlx::query(ENTITY_TRIGGER)
        .execute(&mut *fault_transaction)
        .await
        .expect("restore exact original guard");
    fault_transaction
        .commit()
        .await
        .expect("commit tamper with original guard restored");
    reopened.pool.close().await;
    drop(reopened);
    assert!(matches!(CognitiveStore::open(&owner_layout).await,
        Err(CognitiveStoreError::Corrupt(message)) if message == "KG fact-set digest failed canonical recomputation"));
}
