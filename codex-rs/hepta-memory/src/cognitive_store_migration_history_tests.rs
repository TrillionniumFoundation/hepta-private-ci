//! Exact historical SQL fixtures for the original parent migration assertions.
//! These values contain a pool only; they are not CognitiveStore values and do
//! not grant Current, publish a generation, or offer a production reopen path.

use super::*;
use codex_hepta_paths::HeptaAgentLayout;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::SqlSafeStr;
use sqlx::SqlitePool;
use sqlx::migrate::Migration;
use sqlx::migrate::MigrationType;
use sqlx::migrate::Migrator;

pub(super) struct HistoricalMigrationFixture {
    pub(super) pool: SqlitePool,
}

fn current_v22_migrator() -> Migrator {
    Migrator::with_migrations(
        sqlx::migrate!("./migrations")
            .iter()
            .take_while(|migration| migration.version <= 22)
            .cloned()
            .collect(),
    )
}

pub(super) fn source16d_migrator() -> Migrator {
    let mut migrations = sqlx::migrate!("./migrations")
        .iter()
        .take_while(|migration| migration.version <= 15)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            16,
            "operation pre boundary rejections",
            include_str!(
                "../legacy_migrations/source16d/0016_operation_pre_boundary_rejections.sql"
            ),
        ),
        (
            17,
            "objective sender",
            include_str!("../legacy_migrations/source16d/0017_objective_sender.sql"),
        ),
        (
            18,
            "application retirement ack",
            include_str!("../legacy_migrations/source16d/0018_application_retirement_ack.sql"),
        ),
        (
            19,
            "notes fence exclusion",
            include_str!("../legacy_migrations/source16d/0019_notes_fence_exclusion.sql"),
        ),
        (
            20,
            "pre boundary rejection insert guard",
            include_str!(
                "../legacy_migrations/source16d/0020_pre_boundary_rejection_insert_guard.sql"
            ),
        ),
    ] {
        migrations.push(Migration::new(
            version,
            description.into(),
            MigrationType::Simple,
            sql.into_sql_str(),
            false,
        ));
    }
    Migrator::with_migrations(migrations)
}

async fn open_historical_fixture(
    layout: &HeptaAgentLayout,
    migrator: Migrator,
) -> Result<HistoricalMigrationFixture, Box<dyn std::error::Error + Send + Sync>> {
    // The original test has already seeded and closed a real version-two file.
    // Match the exact existing database filename without exposing store internals.
    let path = layout.cognitive_root().join("cognitive_1.sqlite3");
    assert!(path.is_file());
    assert!(
        !layout
            .cognitive_root()
            .join(".cognitive-active-v1")
            .exists()
    );
    let config = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(
        layout.cognitive_root().to_path_buf(),
    )?);
    let pool = config.open_durable_evidence_pool(&path).await?;
    migrator.run(&pool).await?;
    let quick_check: Vec<String> = sqlx::query_scalar("PRAGMA quick_check(1)")
        .fetch_all(&pool)
        .await?;
    assert_eq!(quick_check, vec!["ok".to_owned()]);
    assert!(
        sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(&pool)
            .await?
            .is_empty()
    );
    let owner: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&pool)
            .await?;
    assert_eq!(owner, layout.agent_id().as_str());
    let ledger: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    assert_eq!(ledger.len(), migrator.migrations.len());
    for (row, migration) in ledger.iter().zip(migrator.iter()) {
        assert_eq!(row.0, migration.version);
        assert_eq!(row.1, migration.description);
        assert!(row.2);
        assert_eq!(row.3.as_slice(), migration.checksum.as_ref());
    }
    Ok(HistoricalMigrationFixture { pool })
}

pub(super) async fn open_current_v22_fixture(
    layout: &HeptaAgentLayout,
) -> Result<HistoricalMigrationFixture, Box<dyn std::error::Error + Send + Sync>> {
    open_historical_fixture(layout, current_v22_migrator()).await
}

pub(super) async fn open_source16d_v20_fixture(
    layout: &HeptaAgentLayout,
) -> Result<HistoricalMigrationFixture, Box<dyn std::error::Error + Send + Sync>> {
    open_historical_fixture(layout, source16d_migrator()).await
}

#[tokio::test]
async fn historical_lineages_remain_distinct_at_the_real_production_open_boundary() {
    for source16d in [false, true] {
        let temp = TempDir::new().unwrap();
        let owner = agent_id(88);
        let agent_layout = layout(&temp, &owner);
        let seeded = crate::cognitive_store::open_v2_test_pool(&agent_layout)
            .await
            .unwrap();
        seeded.close().await;
        let fixture = if source16d {
            open_source16d_v20_fixture(&agent_layout).await.unwrap()
        } else {
            open_current_v22_fixture(&agent_layout).await.unwrap()
        };
        let original: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
            "SELECT version, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&fixture.pool)
        .await
        .unwrap();
        assert_eq!(original.len(), if source16d { 20 } else { 22 });
        fixture.pool.close().await;
        if source16d {
            let result = CognitiveStore::open(&agent_layout).await;
            assert!(matches!(result, Err(CognitiveStoreError::Corrupt(_))));
            let config = SqliteConfig::from_sqlite_home(
                AbsolutePathBuf::try_from(agent_layout.cognitive_root().to_path_buf()).unwrap(),
            );
            let observed = config
                .open_durable_evidence_pool(
                    &agent_layout.cognitive_root().join("cognitive_1.sqlite3"),
                )
                .await
                .unwrap();
            let after: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
                "SELECT version, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations ORDER BY version",
            )
            .fetch_all(&observed)
            .await
            .unwrap();
            assert_eq!(after, original);
            observed.close().await;
        } else {
            let current = CognitiveStore::open(&agent_layout).await.unwrap();
            let after: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
                "SELECT version, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations ORDER BY version",
            )
            .fetch_all(&current.pool)
            .await
            .unwrap();
            assert_eq!(after.len(), 25);
            assert_eq!(&after[..22], original.as_slice());
            current.close().await;
        }
    }
}

// The full original Current data assertions also run through the real default opener.
#[tokio::test]
async fn current_union_v2_fixture_preserves_memory_and_revokes_legacy_projection() {
    let temp = TempDir::new().expect("migration temp dir");
    let owner = agent_id(/*suffix*/ 84);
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

    let migrated = CognitiveStore::open(&agent_layout)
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
    assert_eq!(
        sqlx::query_scalar::<_, String>(
            "SELECT group_concat(version, ',') FROM (SELECT version FROM _sqlx_migrations ORDER BY version)",
        )
        .fetch_one(&migrated.pool)
        .await
        .expect("migration ledger"),
        "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25"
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

    let replay_grant_migration =
        sqlx::query("SELECT description, success FROM _sqlx_migrations WHERE version = 24")
            .fetch_one(&migrated.pool)
            .await
            .expect("replay grant effect migration ledger entry");
    assert_eq!(
        replay_grant_migration
            .try_get::<String, _>("description")
            .expect("migration description"),
        "replay grant effect"
    );
    assert!(
        replay_grant_migration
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
    let missing_operation = sqlx::query(
        "INSERT INTO replay_grant_effect_v1 (
            operation_id, payload_sha256, policy_id, policy_revision,
            receipt_json, receipt_sha256
         ) VALUES ('migration-missing-operation', ?, ?, 1, '{}', ?)",
    )
    .bind("5".repeat(64))
    .bind(&policy_id)
    .bind("6".repeat(64))
    .execute(&migrated.pool)
    .await
    .expect_err("migrated effect must reference an existing operation");
    assert!(
        missing_operation
            .as_database_error()
            .is_some_and(sqlx::error::DatabaseError::is_foreign_key_violation),
        "the migrated operation relation must reject with a foreign-key violation: {missing_operation}"
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM replay_grant_effect_v1")
            .fetch_one(&migrated.pool)
            .await
            .expect("migrated replay effect count"),
        0
    );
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
