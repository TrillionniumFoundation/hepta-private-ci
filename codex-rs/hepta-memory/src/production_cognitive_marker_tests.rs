//! The original public generic journal API must not manufacture atomic history.
//! Raw SQL below is confined to fault/legacy fixtures, never a production caller.

use super::*;
use std::assert_eq;

async fn historical_prefix15_copy(source: &std::path::Path) -> TempDir {
    let temp = TempDir::new().unwrap();
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&fleet_path).unwrap();
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path).unwrap();
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize().unwrap()).unwrap();
    let pool = crate::cognitive_store::open_v2_test_pool(&fleet.layout().agent(&owner()))
        .await
        .unwrap();
    sqlx::migrate!("./migrations")
        .run_to(15, &pool)
        .await
        .unwrap();
    let mut transaction = pool.begin().await.unwrap();
    sqlx::query("ATTACH DATABASE ? AS original_fixture")
        .bind(source.to_str().unwrap())
        .execute(&mut *transaction)
        .await
        .unwrap();
    sqlx::query("PRAGMA defer_foreign_keys = ON")
        .execute(&mut *transaction)
        .await
        .unwrap();
    // Execute the actual old DDL, then copy authored domain/journal rows. The
    // authentic 1..15 SQLx ledger and its checksums are never copied or edited.
    // FTS virtual tables are copied through their public columns, not shadows.
    // The projection pointer is installed after its guarded generation rows.
    let tables: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM main.sqlite_schema
         WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
           AND name NOT IN ('_sqlx_migrations', 'cognitive_meta')
           AND name IN (SELECT name FROM pragma_table_list
                        WHERE schema = 'main' AND type IN ('table', 'virtual'))
         ORDER BY name = 'kg_projection', rowid",
    )
    .fetch_all(&mut *transaction)
    .await
    .unwrap();
    for table in tables {
        let columns: Vec<String> = sqlx::query_scalar(
            "SELECT name FROM pragma_table_xinfo(?) WHERE hidden = 0 ORDER BY cid",
        )
        .bind(&table)
        .fetch_all(&mut *transaction)
        .await
        .unwrap();
        let quoted = |name: &str| format!("\"{}\"", name.replace('"', "\"\""));
        let names = columns
            .iter()
            .map(|name| quoted(name))
            .collect::<Vec<_>>()
            .join(", ");
        let table = quoted(&table);
        let copy = format!(
            "INSERT INTO main.{table} ({names}) SELECT {names} FROM original_fixture.{table}"
        );
        // Both identifiers come only from the original compiled fixture schema.
        sqlx::query(sqlx::AssertSqlSafe(copy.as_str()))
            .execute(&mut *transaction)
            .await
            .unwrap();
    }
    let foreign_key_errors = sqlx::query("PRAGMA main.foreign_key_check")
        .fetch_all(&mut *transaction)
        .await
        .unwrap();
    assert!(foreign_key_errors.is_empty());
    let ledger_shape: (i64, i64, i64) =
        sqlx::query_as("SELECT COUNT(*), MIN(version), MAX(version) FROM main._sqlx_migrations")
            .fetch_one(&mut *transaction)
            .await
            .unwrap();
    assert_eq!(ledger_shape, (15, 1, 15));
    transaction.commit().await.unwrap();
    pool.close().await;
    temp
}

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
    let auth = authority(1);
    let (access, source, draft, facts) = drafts();
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&fleet_path).unwrap();
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path).unwrap();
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
            1,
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
        .prepare_semantic_mutation("remember", &source, None, &(&draft, &facts))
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

    // Removing one migration from a current ledger is corruption, not an old
    // prefix. Preserve this fault fixture and require its cold-open rejection.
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
    let source_path = fleet
        .layout()
        .agent(&owner())
        .cognitive_root()
        .join("cognitive_1.sqlite3");
    drop(capability);
    writer.store().pool.close().await;
    drop(writer);
    assert!(
        CognitiveStore::open(&fleet.layout().agent(&owner()))
            .await
            .is_err()
    );
    // This is authored historical data under the real unchanged 1..15 DDL;
    // it does not claim execution by an old binary or invent an atomic marker.
    let legacy_temp = historical_prefix15_copy(&source_path).await;
    let writer = open(&legacy_temp, auth, verifier, "marker-generic", 1).await;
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
    let writer = open(&temp, authority(1), verifier, "marker-rollback", 1).await;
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
    let auth = authority(1);
    let writer = open(
        &temp,
        auth.clone(),
        Arc::clone(&verifier),
        "marker-tamper",
        1,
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
    let mut guard_tx = writer.store().pool.begin().await.unwrap();
    let trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
        WHERE name = 'cognitive_atomic_semantic_commits_no_update'",
    )
    .fetch_one(&mut *guard_tx)
    .await
    .unwrap();
    assert_eq!(trigger, NO_UPDATE_TRIGGER_SQL);
    sqlx::query("DROP TRIGGER cognitive_atomic_semantic_commits_no_update")
        .execute(&mut *guard_tx)
        .await
        .unwrap();
    let changed = Sha256Digest::for_bytes(b"different original receipt");
    sqlx::query("UPDATE cognitive_atomic_semantic_commits SET receipt_sha256 = ?")
        .bind(changed.as_str())
        .execute(&mut *guard_tx)
        .await
        .unwrap();
    sqlx::query(NO_UPDATE_TRIGGER_SQL)
        .execute(&mut *guard_tx)
        .await
        .unwrap();
    let restored: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
        WHERE name = 'cognitive_atomic_semantic_commits_no_update'",
    )
    .fetch_one(&mut *guard_tx)
    .await
    .unwrap();
    assert_eq!(restored, trigger);
    guard_tx.commit().await.unwrap();
    drop(capability);
    drop(writer);
    let writer = open(&temp, auth, verifier, "marker-tamper", 1).await;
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
