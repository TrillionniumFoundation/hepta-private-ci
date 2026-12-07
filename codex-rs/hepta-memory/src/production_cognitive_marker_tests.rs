//! The original public generic journal API must not manufacture atomic history.
//! Raw SQL below is confined to fault/legacy fixtures, never a production caller.

use super::*;
use std::assert_eq;

async fn domain_counts(writer: &ProductionDurableWriter) -> Vec<i64> {
    let mut counts = Vec::new();
    for query in [
        "SELECT COUNT(*) FROM source_ledger",
        "SELECT COUNT(*) FROM memory_revisions",
        "SELECT COUNT(*) FROM memory_citations",
        "SELECT COUNT(*) FROM kg_revision_fact_sets",
        "SELECT COUNT(*) FROM kg_projection_generation_receipts",
        "SELECT COUNT(*) FROM cognitive_local_events",
        "SELECT COUNT(*) FROM cognitive_local_outbox",
        "SELECT COUNT(*) FROM cognitive_atomic_semantic_commits",
    ] {
        counts.push(
            sqlx::query_scalar(query)
                .fetch_one(&writer.store().pool)
                .await
                .unwrap(),
        );
    }
    counts
}

#[tokio::test]
async fn matching_domain_generic_terminal_and_legacy_upgrade_remain_unproven() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let auth = authority(/*generation*/ 1);
    let (access, source, draft, facts) = drafts();
    let fleet_path = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet_path).unwrap();
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize().unwrap()).unwrap();
    let store = CognitiveStore::open(&fleet.layout().agent(&owner()))
        .await
        .unwrap();
    // A real public domain commit, followed by a separate generic journal commit.
    let write = store
        .remember_with_kg(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            auth.clone(),
            Arc::clone(&verifier),
            "marker-generic",
            /*generation*/ 1,
        )
        .await
        .unwrap(),
    );
    let capability = writer.cognitive_mutation_capability().unwrap();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let prepared = capability
        .prepare_semantic_mutation(
            "remember",
            &source,
            /*expected_predecessor_revision*/ None,
            &(&draft, &facts),
        )
        .unwrap();
    writer
        .admit(
            &prepared.occurrence_key,
            PRODUCTION_COGNITIVE_MUTATION_TOPIC,
            prepared.intent_json,
        )
        .await
        .unwrap();
    let write_digest = production_cognitive_write_digest(&write).unwrap();
    let commit_json = serde_json::to_string(&ProductionCognitiveMutationCommitJournalV1 {
        schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
        namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
        operation_digest: &query.operation_digest,
        write_digest: &write_digest,
        source_content_sha256: &query.source_content_sha256,
        source_observed_at_unix_seconds: query.source_observed_at_unix_seconds,
        memory_id: write.memory.id.memory_id.as_str(),
        memory_revision: write.memory.id.revision,
        source_id: write.source.source_id.as_str(),
        source_revision: write.source.revision,
        projection_output_sha256: &write.projection.output_sha256,
    })
    .unwrap();
    writer
        .apply(&prepared.occurrence_key, commit_json)
        .await
        .unwrap();
    let terminal = writer.recovery_anchor().await.unwrap();
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::UnprovenHistoricalCommit)
    ));
    assert_eq!(
        writer
            .store()
            .latest_memory(&access, &write.memory.id.memory_id)
            .await
            .unwrap(),
        write.memory
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), terminal);
    let counts = domain_counts(&writer).await;
    assert_eq!(counts.last(), Some(&0));

    // Construct the exact old schema/ledger cut from unchanged migrations 1..15.
    // The rows are authored historical fixtures, not a claim to run an old binary.
    sqlx::query("DROP TABLE cognitive_atomic_semantic_commits")
        .execute(&writer.store().pool)
        .await
        .unwrap();
    assert_eq!(
        sqlx::query("DELETE FROM _sqlx_migrations WHERE version = 16")
            .execute(&writer.store().pool)
            .await
            .unwrap()
            .rows_affected(),
        1
    );
    drop(capability);
    drop(writer);
    let writer = open(
        &temp,
        auth,
        verifier,
        "marker-generic",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    assert_eq!(domain_counts(&writer).await, counts);
    assert_eq!(
        writer
            .store()
            .latest_memory(&access, &write.memory.id.memory_id)
            .await
            .unwrap(),
        write.memory
    );
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::UnprovenHistoricalCommit)
    ));

    let source = SourceDraft {
        event_key: "after-migration-source".into(),
        ..source
    };
    let draft = MemoryDraft {
        stable_key: "after-migration-memory".into(),
        ..draft
    };
    let current = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let receipt = capability
        .remember_prepared(&current, &access, &source, &draft, &facts)
        .await
        .unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &current)
            .await
            .unwrap(),
        Some(acknowledged(current, &receipt))
    );
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::UnprovenHistoricalCommit)
    ));
}

#[tokio::test]
async fn marker_insert_failure_rolls_back_domain_journal_and_allows_explicit_retry() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let writer = open(
        &temp,
        authority(/*generation*/ 1),
        verifier,
        "marker-rollback",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (access, source, draft, facts) = drafts();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let before = writer.recovery_anchor().await.unwrap();
    let counts = domain_counts(&writer).await;
    sqlx::query(
        "CREATE TRIGGER fail_atomic_marker BEFORE INSERT ON cognitive_atomic_semantic_commits
        BEGIN SELECT RAISE(ABORT, 'injected marker persistence failure'); END",
    )
    .execute(&writer.store().pool)
    .await
    .unwrap();
    assert!(matches!(
        capability
            .remember_prepared(&query, &access, &source, &draft, &facts)
            .await,
        Err(ProductionCognitiveMutationError::Store(
            CognitiveStoreError::Unavailable(_)
        ))
    ));
    assert_eq!(domain_counts(&writer).await, counts);
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        None
    );
    sqlx::query("DROP TRIGGER fail_atomic_marker")
        .execute(&writer.store().pool)
        .await
        .unwrap();
    // The full recovery anchor also covers schema, including the injected trigger.
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
    // This is an explicit test retry after a confirmed local rollback. The API
    // never interprets an unknown external outcome or an absent read as permission.
    let receipt = capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await
        .unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        Some(acknowledged(query, &receipt))
    );
}

#[tokio::test]
async fn immutable_marker_rejects_changes_and_corrupt_binding_is_not_repaired() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let auth = authority(/*generation*/ 1);
    let writer = open(
        &temp,
        auth.clone(),
        Arc::clone(&verifier),
        "marker-tamper",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (access, source, draft, facts) = drafts();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let receipt = capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await
        .unwrap();
    let expected = acknowledged(query.clone(), &receipt);
    assert!(
        sqlx::query("UPDATE cognitive_atomic_semantic_commits SET write_digest = ?")
            .bind(Sha256Digest::for_bytes(b"changed write").as_str())
            .execute(&writer.store().pool)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM cognitive_atomic_semantic_commits")
            .execute(&writer.store().pool)
            .await
            .is_err()
    );
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        Some(expected)
    );

    // Deliberate raw-file privilege is outside the API's authority boundary.
    // Restore the exact original trigger after corruption, so only the stored
    // binding differs and the reader cannot pass merely on valid schema/hash-chain.
    const NO_UPDATE_TRIGGER_SQL: &str = "CREATE TRIGGER cognitive_atomic_semantic_commits_no_update
BEFORE UPDATE ON cognitive_atomic_semantic_commits BEGIN
    SELECT RAISE(ABORT, 'atomic semantic commit history is immutable');
END";
    let trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
        WHERE name = 'cognitive_atomic_semantic_commits_no_update'",
    )
    .fetch_one(&writer.store().pool)
    .await
    .unwrap();
    assert_eq!(trigger, NO_UPDATE_TRIGGER_SQL);
    // Keep the fault's drop, corruption, and exact trigger restoration on one
    // connection and in one transaction. Pool checkout between schema changes
    // must not turn this fixture into a stale-schema statement-cache test.
    let mut fault = writer.store().pool.begin().await.unwrap();
    sqlx::query("DROP TRIGGER cognitive_atomic_semantic_commits_no_update")
        .execute(&mut *fault)
        .await
        .unwrap();
    let changed = Sha256Digest::for_bytes(b"different original receipt");
    sqlx::query("UPDATE cognitive_atomic_semantic_commits SET receipt_sha256 = ?")
        .bind(changed.as_str())
        .execute(&mut *fault)
        .await
        .unwrap();
    sqlx::query(NO_UPDATE_TRIGGER_SQL)
        .execute(&mut *fault)
        .await
        .unwrap();
    let restored: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
        WHERE name = 'cognitive_atomic_semantic_commits_no_update'",
    )
    .fetch_one(&mut *fault)
    .await
    .unwrap();
    assert_eq!(restored, trigger);
    fault.commit().await.unwrap();
    drop(capability);
    drop(writer);
    let writer = open(
        &temp,
        auth,
        verifier,
        "marker-tamper",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let before = writer.recovery_anchor().await.unwrap();
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::Store(
            CognitiveStoreError::Corrupt(_)
        ))
    ));
    let stored: String = sqlx::query_scalar(
        "SELECT receipt_sha256 FROM cognitive_atomic_semantic_commits
        WHERE operation_digest = ?",
    )
    .bind(query.operation_digest.as_str())
    .fetch_one(&writer.store().pool)
    .await
    .unwrap();
    assert_eq!(stored, changed.as_str());
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
}
