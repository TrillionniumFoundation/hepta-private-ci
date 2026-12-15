//! Real old-schema upgrade with an actual atomic mutation and its retained proof.
use super::*;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn old_schema_upgrade_keeps_atomic_marker_edges_and_original_readback()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let fleet_path = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let layout = fleet.layout().agent(&owner());
    // Acquire the private directory with the original production constructor.
    // Install original 0001..0017 bytes without claiming to run an old binary.
    let fresh = CognitiveStore::open(&layout).await?;
    let path = fresh.path().to_path_buf();
    fresh.close().await;
    std::fs::remove_file(&path)?;
    let home = AbsolutePathBuf::try_from(layout.cognitive_root().to_path_buf())?;
    let config = SqliteConfig::from_sqlite_home(home);
    #[cfg(unix)]
    config.prepare_private_bootstrap_database(&path)?;
    let pool = config.open_durable_evidence_pool(&path).await?;
    let migration_directory = TempDir::new()?;
    let old_migrations = [
        (
            "0001_cognitive_plane.sql",
            include_str!("../migrations/0001_cognitive_plane.sql"),
        ),
        (
            "0002_memory_federation.sql",
            include_str!("../migrations/0002_memory_federation.sql"),
        ),
        (
            "0003_cognitive_kg_revision_facts.sql",
            include_str!("../migrations/0003_cognitive_kg_revision_facts.sql"),
        ),
        (
            "0004_local_compact_events.sql",
            include_str!("../migrations/0004_local_compact_events.sql"),
        ),
        (
            "0005_local_lease_outbox.sql",
            include_str!("../migrations/0005_local_lease_outbox.sql"),
        ),
        (
            "0006_compact_fence_epochs.sql",
            include_str!("../migrations/0006_compact_fence_epochs.sql"),
        ),
        (
            "0007_local_lease_compact_binding.sql",
            include_str!("../migrations/0007_local_lease_compact_binding.sql"),
        ),
        (
            "0008_h7_trajectory_events.sql",
            include_str!("../migrations/0008_h7_trajectory_events.sql"),
        ),
        (
            "0009_h7_trajectory_observation_guard.sql",
            include_str!("../migrations/0009_h7_trajectory_observation_guard.sql"),
        ),
        (
            "0010_logical_turn_registry.sql",
            include_str!("../migrations/0010_logical_turn_registry.sql"),
        ),
        (
            "0011_kernel_operations.sql",
            include_str!("../migrations/0011_kernel_operations.sql"),
        ),
        (
            "0012_kernel_operation_dispatch_claims.sql",
            include_str!("../migrations/0012_kernel_operation_dispatch_claims.sql"),
        ),
        (
            "0013_kg_generation_semantics.sql",
            include_str!("../migrations/0013_kg_generation_semantics.sql"),
        ),
        (
            "0014_kg_incremental_generation_storage.sql",
            include_str!("../migrations/0014_kg_incremental_generation_storage.sql"),
        ),
        (
            "0015_shared_experience_use.sql",
            include_str!("../migrations/0015_shared_experience_use.sql"),
        ),
        (
            "0016_atomic_semantic_commits.sql",
            include_str!("../migrations/0016_atomic_semantic_commits.sql"),
        ),
        (
            "0017_kernel_operation_destination_terminal.sql",
            include_str!("../migrations/0017_kernel_operation_destination_terminal.sql"),
        ),
    ];
    for (name, source) in old_migrations {
        std::fs::write(migration_directory.path().join(name), source)?;
    }
    let old_migrator = sqlx::migrate::Migrator::new(migration_directory.path()).await?;
    old_migrator.run(&pool).await?;
    sqlx::query(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
    )
    .bind(owner().as_str())
    .execute(&pool)
    .await?;
    let before_ledger: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    assert_eq!(before_ledger.len(), 17);
    let store = CognitiveStore::from_read_only_pool(pool.clone(), owner(), path);
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let auth = authority(/*generation*/ 1);
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            auth.clone(),
            Arc::clone(&verifier),
            "old-schema-atomic-migration",
            /*generation*/ 1,
        )
        .await?,
    );
    let capability = writer.cognitive_mutation_capability()?;
    let (access, source, draft, facts) = drafts();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await?;
    let receipt = capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await?;
    let expected = acknowledged(query.clone(), &receipt);
    const MARKERS: &str =
        "SELECT json_array(operation_digest, owner_agent_id, lease_id, generation,
            provenance_event_id, provenance_outbox_id, provenance_commit_event_id,
            memory_id, memory_revision, source_id, source_revision,
            projection_scope, projection_generation, write_digest, receipt_sha256)
         FROM cognitive_atomic_semantic_commits ORDER BY operation_digest";
    const EVENTS: &str = "SELECT json_array(lease_id, event_sequence, event_id, occurrence_key,
            owner_agent_id, generation, fencing_token, event_kind, payload_json,
            payload_sha256, previous_sha256, event_sha256, recorded_at_unix_seconds)
         FROM cognitive_local_events ORDER BY lease_id, event_sequence";
    let markers: Vec<String> = sqlx::query_scalar(MARKERS).fetch_all(&pool).await?;
    assert_eq!(markers.len(), 1);
    let events: Vec<String> = sqlx::query_scalar(EVENTS).fetch_all(&pool).await?;
    drop(capability);
    drop(writer);
    pool.close().await;

    // Reopening applies 0018..0022 with foreign keys enabled, then validates
    // the entire new schema and every retained owner event.
    let reopened = open(
        &temp,
        auth,
        verifier,
        "old-schema-atomic-migration",
        /*generation*/ 1,
    )
    .await;
    let pool = &reopened.store().pool;
    let retained_markers: Vec<String> = sqlx::query_scalar(MARKERS).fetch_all(pool).await?;
    assert_eq!(retained_markers, markers);
    let retained_events: Vec<String> = sqlx::query_scalar(EVENTS).fetch_all(pool).await?;
    assert_eq!(retained_events, events);
    let retained_ledger: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 17 ORDER BY version",
    )
    .fetch_all(pool)
    .await?;
    assert_eq!(retained_ledger, before_ledger);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM _sqlx_migrations")
            .fetch_one(pool)
            .await?,
        22
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("PRAGMA foreign_keys")
            .fetch_one(pool)
            .await?,
        1
    );
    assert!(
        sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(pool)
            .await?
            .is_empty()
    );
    assert!(
        sqlx::query("DELETE FROM cognitive_local_events")
            .execute(pool)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM cognitive_atomic_semantic_commits")
            .execute(pool)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("UPDATE cognitive_atomic_semantic_commits SET receipt_sha256 = ?")
            .bind(Sha256Digest::for_bytes(b"replacement").as_str())
            .execute(pool)
            .await
            .is_err()
    );
    let capability = reopened.cognitive_mutation_capability()?;
    assert_eq!(
        capability.read_remember_commit(&access, &query).await?,
        Some(expected)
    );
    assert_eq!(
        reopened
            .store()
            .latest_memory(&access, &receipt.write.memory.id.memory_id)
            .await?,
        receipt.write.memory
    );
    let store = reopened.store().clone();
    drop(capability);
    drop(reopened);
    store.close().await;
    Ok(())
}
