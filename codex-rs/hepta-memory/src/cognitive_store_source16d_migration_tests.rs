//! Original Source migration assertions against the exact original SQL lineage.
//! Production Current open intentionally remains a separate, rejecting boundary.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn v2_fixture_migrates_forward_preserving_memory_and_revoking_legacy_projection() {
    let temp = TempDir::new().expect("migration temp dir");
    let owner = agent_id(84);
    let agent_layout = layout(&temp, &owner);
    let pool = crate::cognitive_store::open_v2_test_pool(&agent_layout)
        .await
        .expect("v2 store");
    let source_id = format!("source:v1:{}", "1".repeat(64));
    let memory_id = format!("memory:v1:{}", "2".repeat(64));
    let content = "legacy cited memory";
    let content_sha256 = Sha256Digest::for_bytes(content.as_bytes());
    sqlx::query(
        "INSERT INTO source_ledger (
            source_id, source_revision, owner_agent_id, scope_kind,
            workspace_sha256, source_kind, content, content_sha256,
            observed_at_unix_seconds, recorded_at_unix_seconds
         ) VALUES (?, 1, ?, 'agent_private', NULL,
                   'explicit_memory_directive', ?, ?, 100, 101)",
    )
    .bind(&source_id)
    .bind(owner.as_str())
    .bind(content.as_bytes())
    .bind(content_sha256.as_str())
    .execute(&pool)
    .await
    .expect("legacy source");
    sqlx::query(
        "INSERT INTO memory_revisions (
            memory_id, revision, owner_agent_id, scope_kind,
            workspace_sha256, content, content_sha256, verification,
            lifecycle, tombstone_reason, valid_from_unix_seconds,
            valid_to_unix_seconds, supersedes_revision,
            recorded_at_unix_seconds
         ) VALUES (?, 1, ?, 'agent_private', NULL, ?, ?, 'verified',
                   'active', NULL, 100, NULL, NULL, 101)",
    )
    .bind(&memory_id)
    .bind(owner.as_str())
    .bind(content)
    .bind(content_sha256.as_str())
    .execute(&pool)
    .await
    .expect("legacy memory revision");
    sqlx::query(
        "INSERT INTO memory_citations (
            memory_id, memory_revision, ordinal, source_id, source_revision
         ) VALUES (?, 1, 0, ?, 1)",
    )
    .bind(&memory_id)
    .bind(&source_id)
    .execute(&pool)
    .await
    .expect("legacy citation");
    sqlx::query("INSERT INTO memory_heads (memory_id, revision) VALUES (?, 1)")
        .bind(&memory_id)
        .execute(&pool)
        .await
        .expect("legacy head");
    sqlx::query("INSERT INTO memory_fts (memory_id, revision, content) VALUES (?, 1, ?)")
        .bind(&memory_id)
        .bind(content)
        .execute(&pool)
        .await
        .expect("legacy memory FTS");
    sqlx::query(
        "INSERT INTO kg_projection (projection_scope, generation)
         VALUES ('agent_private', 7)",
    )
    .execute(&pool)
    .await
    .expect("legacy projection pointer");
    sqlx::query(
        "INSERT INTO kg_nodes (
            projection_scope, generation, node_id, entity_type, label,
            valid_from_unix_seconds, valid_to_unix_seconds, memory_id,
            memory_revision, source_id, source_revision
         ) VALUES ('agent_private', 7, 'legacy-node', 'person', 'Legacy Ada',
                   100, NULL, ?, 1, ?, 1)",
    )
    .bind(&memory_id)
    .bind(&source_id)
    .execute(&pool)
    .await
    .expect("legacy KG node");
    sqlx::query(
        "INSERT INTO kg_entity_fts (
            projection_scope, generation, node_id, entity_type, label
         ) VALUES ('agent_private', 7, 'legacy-node', 'person', 'Legacy Ada')",
    )
    .execute(&pool)
    .await
    .expect("legacy KG FTS");
    pool.close().await;
    drop(pool);

    let migrated = migration_history::open_source16d_v20_fixture(&agent_layout)
        .await
        .expect("v2 fixture migrates through v3 and verifies");
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM memory_revisions")
            .fetch_one(&migrated.pool)
            .await
            .expect("preserved memory"),
        1
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM memory_citations")
            .fetch_one(&migrated.pool)
            .await
            .expect("preserved citation"),
        1
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM memory_heads WHERE memory_id = ? AND revision = 1",
        )
        .bind(&memory_id)
        .fetch_one(&migrated.pool)
        .await
        .expect("preserved head"),
        1
    );
    let legacy_header = sqlx::query(
        "SELECT extractor_contract, fact_set_sha256, source_id,
                source_revision, entity_count, relation_count
         FROM kg_revision_fact_sets
         WHERE memory_id = ? AND memory_revision = 1",
    )
    .bind(&memory_id)
    .fetch_one(&migrated.pool)
    .await
    .expect("legacy zero-fact header");
    assert_eq!(
        legacy_header
            .try_get::<String, _>("extractor_contract")
            .expect("extractor contract"),
        "legacy_pre_g3_empty_v1"
    );
    assert_eq!(
        legacy_header
            .try_get::<String, _>("fact_set_sha256")
            .expect("fact digest"),
        "6eb8599ab837d22123cda62453adb0c22a20fb1986308de666507188e79297af"
    );
    assert_eq!(
        legacy_header
            .try_get::<String, _>("source_id")
            .expect("source id"),
        source_id
    );
    assert_eq!(
        legacy_header
            .try_get::<i64, _>("source_revision")
            .expect("source revision"),
        1
    );
    assert_eq!(
        legacy_header
            .try_get::<i64, _>("entity_count")
            .expect("entity count"),
        0
    );
    assert_eq!(
        legacy_header
            .try_get::<i64, _>("relation_count")
            .expect("relation count"),
        0
    );
    for table in ["kg_projection", "kg_nodes", "kg_edges", "kg_entity_fts"] {
        let count: i64 =
            sqlx::query_scalar(sqlx::AssertSqlSafe(format!("SELECT COUNT(*) FROM {table}")))
                .fetch_one(&migrated.pool)
                .await
                .expect("legacy projection revoked");
        assert_eq!(count, 0, "legacy {table} rows must be revoked");
    }
    // Schema migration must not manufacture evidence that a target actually
    // acknowledged retirement. Only the original writer can append that event.
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
        )
        .fetch_one(&migrated.pool)
        .await
        .expect("migration does not fabricate retirement ACKs"),
        0
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'notes_fence_excluded'",
        )
        .fetch_one(&migrated.pool)
        .await
        .expect("migration does not fabricate Notes fence terminals"),
        0
    );
    let expected_migrations: Vec<_> = migration_history::source16d_migrator()
        .iter()
        .map(|migration| (migration.version, true))
        .collect();
    assert_eq!(
        expected_migrations,
        (1_i64..=20)
            .map(|version| (version, true))
            .collect::<Vec<_>>(),
        "the compiled migration chain must retain every historical version",
    );
    assert_eq!(
        sqlx::query_as::<_, (i64, bool)>(
            "SELECT version, success FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&migrated.pool)
        .await
        .expect("migration ledger"),
        expected_migrations,
    );

    let shared_experience_migration =
        sqlx::query("SELECT description, success FROM _sqlx_migrations WHERE version = 15")
            .fetch_one(&migrated.pool)
            .await
            .expect("shared experience migration ledger entry");
    assert_eq!(
        shared_experience_migration
            .try_get::<String, _>("description")
            .expect("migration description"),
        "shared experience use"
    );
    assert!(
        shared_experience_migration
            .try_get::<bool, _>("success")
            .expect("migration success")
    );

    let migrated_shared_use_objects: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema
         WHERE (type = 'table' AND name = 'shared_experience_use_events')
            OR (type = 'trigger' AND name IN (
                'shared_experience_use_no_update',
                'shared_experience_use_no_delete'
            ))
            OR (type = 'index' AND name = 'shared_experience_use_consumer_lookup')",
    )
    .fetch_one(&migrated.pool)
    .await
    .expect("shared experience schema objects");
    assert_eq!(migrated_shared_use_objects, 4);

    let policy_id = "3".repeat(64);
    let consumer_workspace_sha256 = "4".repeat(64);
    sqlx::query(
        "INSERT INTO shared_experience_use_events (
            policy_id, revision, revoked, memory_id, memory_revision,
            content_sha256, consumer_agent_id, consumer_workspace_sha256,
            purpose, parameter_scope, artifact_consumer_id, expires_at
         ) VALUES (?, 1, 0, ?, 1, ?, 'migration-consumer', ?,
                   'recall', '', '', 200)",
    )
    .bind(&policy_id)
    .bind(&memory_id)
    .bind(content_sha256.as_str())
    .bind(&consumer_workspace_sha256)
    .execute(&migrated.pool)
    .await
    .expect("latest migration accepts a valid owner grant");
    assert!(
        sqlx::query(
            "UPDATE shared_experience_use_events SET expires_at = 201
             WHERE policy_id = ? AND revision = 1",
        )
        .bind(&policy_id)
        .execute(&migrated.pool)
        .await
        .is_err(),
        "migrated grant history must be immutable"
    );
    assert!(
        sqlx::query(
            "INSERT INTO shared_experience_use_events (
                policy_id, revision, revoked, memory_id, memory_revision,
                content_sha256, consumer_agent_id, consumer_workspace_sha256,
                purpose, parameter_scope, artifact_consumer_id, expires_at
             ) VALUES (?, 1025, 0, ?, 1, ?, 'migration-consumer', ?,
                       'recall', '', '', 200)",
        )
        .bind(&policy_id)
        .bind(&memory_id)
        .bind(content_sha256.as_str())
        .bind(&consumer_workspace_sha256)
        .execute(&migrated.pool)
        .await
        .is_err(),
        "the reserved terminal revision cannot be reopened as an active grant"
    );
}
