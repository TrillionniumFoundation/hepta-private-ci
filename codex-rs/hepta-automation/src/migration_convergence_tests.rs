use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrate;
use tempfile::TempDir;

use super::*;

async fn historical_pool(displaced: bool) -> (SqlitePool, TempDir) {
    // Keep an isolated SQLite home alive for the entire historical replay.
    // Use the same audited connection shim as the durable automation owner;
    // in-memory PoolOptions::connect bypasses its connection policy.
    let home = tempfile::tempdir().expect("isolated historical SQLite home");
    let canonical_home = home
        .path()
        .canonicalize()
        .expect("canonical historical SQLite home");
    let sqlite_home =
        AbsolutePathBuf::try_from(canonical_home.clone()).expect("absolute historical SQLite home");
    let pool = SqliteConfig::new_for_testing(sqlite_home)
        .open_durable_evidence_pool(&canonical_home.join("historical.sqlite3"))
        .await
        .expect("SQLite owner");
    let mut connection = pool.acquire().await.expect("owner connection");
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await
        .expect("migration journal");
    for version in 1..=3 {
        let migration = MIGRATOR
            .iter()
            .find(|migration| migration.version == version)
            .expect("base migration");
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("base schema");
    }
    sqlx::query(
        "INSERT INTO automation_meta VALUES (1, 3, '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12')",
    )
    .execute(&mut *connection)
    .await
    .expect("historical owner");
    for (version, source) in [
        (4, if displaced { 17 } else { 4 }),
        (5, if displaced { 18 } else { 5 }),
    ] {
        let mut migration = MIGRATOR
            .iter()
            .find(|migration| migration.version == source)
            .expect("original SQL")
            .clone();
        migration.version = version;
        connection
            .apply("_sqlx_migrations", &migration)
            .await
            .expect("historical branch migration");
    }
    drop(connection);
    (pool, home)
}

#[tokio::test]
async fn historical_sqlite_shim_keeps_parallel_owner_fixtures_isolated() {
    let (canonical, canonical_root) = historical_pool(/*displaced*/ false).await;
    let (displaced, displaced_root) = historical_pool(/*displaced*/ true).await;
    assert_ne!(canonical_root.path(), displaced_root.path());
    assert!(canonical_root.path().join("historical.sqlite3").is_file());
    assert!(displaced_root.path().join("historical.sqlite3").is_file());

    let original_displaced: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&displaced)
            .await
            .expect("independent displaced migration history");
    let changed = sqlx::query("UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 4")
        .execute(&canonical)
        .await
        .expect("corrupt only the canonical test fixture");
    assert_eq!(changed.rows_affected(), 1);
    let still_displaced: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&displaced)
            .await
            .expect("unchanged independent migration history");
    assert_eq!(still_displaced, original_displaced);

    canonical.close().await;
    displaced.close().await;
}

#[tokio::test]
async fn both_historical_branches_converge_without_rewriting_checksums() {
    for displaced in [false, true] {
        let (pool, _history_home) = historical_pool(displaced).await;
        let before: Vec<Vec<u8>> =
            sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
                .fetch_all(&pool)
                .await
                .expect("original identities");
        reconcile_legacy_migration_ids(&pool)
            .await
            .expect("explicit remapping");
        // A crash at this cut leaves a complete, re-runnable identity transaction.
        reconcile_legacy_migration_ids(&pool)
            .await
            .expect("idempotent reopen");
        MIGRATOR
            .run(&pool)
            .await
            .expect("complete canonical schema");
        let after: Vec<Vec<u8>> =
            sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
                .fetch_all(&pool)
                .await
                .expect("retained checksums");
        assert!(before.iter().all(|checksum| after.contains(checksum)));
        assert_eq!(after.len(), MIGRATOR.iter().count());
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&pool)
            .await
            .expect("schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        for table in [
            "automation_schedule_metadata",
            "automation_occurrence_lifecycle",
            "destination_operation_dedupe",
            "automation_timer_lifecycle",
        ] {
            let count: i64 = sqlx::query_scalar(
                "SELECT count(*) FROM sqlite_master WHERE type='table' AND name=?",
            )
            .bind(table)
            .fetch_one(&pool)
            .await
            .expect("schema inventory");
            assert_eq!(count, 1, "missing {table}");
        }
        pool.close().await;
    }
}

#[tokio::test]
async fn unknown_or_dirty_history_is_not_relabelled() {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version=4",
        "UPDATE _sqlx_migrations SET success=0 WHERE version=5",
    ] {
        let (pool, _history_home) = historical_pool(true).await;
        sqlx::query(mutation)
            .execute(&pool)
            .await
            .expect("fault injection");
        assert!(matches!(
            reconcile_legacy_migration_ids(&pool).await,
            Err(AutomationError::Corrupt)
        ));
        let versions: Vec<i64> =
            sqlx::query_scalar("SELECT version FROM _sqlx_migrations ORDER BY version")
                .fetch_all(&pool)
                .await
                .expect("unchanged identities");
        assert_eq!(versions, vec![1, 2, 3, 4, 5]);
        pool.close().await;
    }
}

async fn reopen_persisted_history(displaced: bool, after_rebind: bool) {
    let temp = tempfile::tempdir().expect("private owner root");
    let root = temp.path().join("owner");
    std::fs::create_dir(&root).expect("owner directory");
    let root = root.canonicalize().expect("canonical owner directory");
    let (pool, _history_home) = historical_pool(displaced).await;
    let before: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("original history");
    if after_rebind {
        reconcile_legacy_migration_ids(&pool)
            .await
            .expect("bounded repair");
    }
    // Reopen exactly the persisted cut before or after the repair transaction,
    // before later migrations: no live connection supplies hidden state.
    sqlx::query("VACUUM INTO ?")
        .bind(root.join(AUTOMATION_DB_FILENAME).to_str().expect("path"))
        .execute(&pool)
        .await
        .expect("persist historical cut");
    pool.close().await;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner ID");
    let store = AutomationStore::open_root(root.clone(), owner.clone())
        .await
        .expect("real open");
    let after: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&store.pool)
            .await
            .expect("retained history");
    assert!(before.iter().all(|checksum| after.contains(checksum)));
    assert_eq!(after.len(), MIGRATOR.iter().count());
    store.close().await;
    let reopened = AutomationStore::open_root(root, owner)
        .await
        .expect("idempotent restart");
    assert!(reopened.timer_epoch() > 0);
    reopened.close().await;
}

// Independent on-disk histories retain the default per-test watchdog and all
// checksum/restart assertions; one case cannot consume another case's budget.
#[tokio::test]
async fn canonical_cut_before_rebind_reopens() {
    reopen_persisted_history(false, false).await;
}

#[tokio::test]
async fn canonical_cut_after_rebind_reopens() {
    reopen_persisted_history(false, true).await;
}

#[tokio::test]
async fn displaced_cut_before_rebind_reopens() {
    reopen_persisted_history(true, false).await;
}

#[tokio::test]
async fn displaced_cut_after_rebind_reopens() {
    reopen_persisted_history(true, true).await;
}

#[tokio::test]
async fn occupied_relocation_rolls_back_all_history_rebinding() {
    let (pool, _history_home) = historical_pool(/*displaced*/ true).await;
    sqlx::query("INSERT INTO _sqlx_migrations(version,description,installed_on,success,checksum,execution_time) SELECT 17,description,installed_on,success,checksum,execution_time FROM _sqlx_migrations WHERE version=4")
        .execute(&pool).await.expect("inject conflicting target identity");
    let before: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version,checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("before repair");
    assert!(reconcile_legacy_migration_ids(&pool).await.is_err());
    let after: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version,checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("after rollback");
    assert_eq!(before, after);
    pool.close().await;
}

#[tokio::test]
async fn circuit_v20_owner_reopens_without_rewriting_either_checksum() {
    let (pool, _history_home) = historical_pool(false).await;
    let mut connection = pool.acquire().await.expect("legacy connection");
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=19).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("common legacy migration");
    }
    let mut circuit = MIGRATOR
        .iter()
        .find(|migration| migration.version == 21)
        .expect("exact Circuit V2 migration")
        .clone();
    circuit.version = 20;
    connection
        .apply("_sqlx_migrations", &circuit)
        .await
        .expect("original Circuit V2 v20");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner ID");
    sqlx::query(
        "INSERT INTO circuit_v2_definitions VALUES (?, 'retained', 1, 'digest', '{}', NULL, 0)",
    )
    .bind(owner.as_str())
    .execute(&mut *connection)
    .await
    .expect("legacy owner record");
    drop(connection);

    let root = tempfile::tempdir().expect("isolated destination root");
    let destination = root.path().canonicalize().expect("canonical path");
    sqlx::query("VACUUM INTO ?")
        .bind(
            destination
                .join(AUTOMATION_DB_FILENAME)
                .to_str()
                .expect("path"),
        )
        .execute(&pool)
        .await
        .expect("durable legacy snapshot");
    pool.close().await;

    let provider = MIGRATOR
        .iter()
        .find(|migration| migration.version == 20)
        .expect("canonical provider identity migration");
    for _ in 0..2 {
        let store = AutomationStore::open_root(destination.clone(), owner.clone())
            .await
            .expect("public owner reopen");
        let adopted: Vec<(i64, Vec<u8>)> = sqlx::query_as(
            "SELECT version, checksum FROM _sqlx_migrations WHERE version IN (20, 21) ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await
        .expect("both exact migration identities");
        assert_eq!(
            adopted,
            [
                (20, provider.checksum.to_vec()),
                (21, circuit.checksum.to_vec())
            ]
        );
        let stored: String = sqlx::query_scalar(
            "SELECT definition_json FROM circuit_v2_definitions WHERE owner_agent_id = ? AND circuit_id = 'retained'",
        )
        .bind(owner.as_str())
        .fetch_one(&store.pool)
        .await
        .expect("original Circuit V2 row");
        assert_eq!(stored, "{}");
        let provider_columns: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM pragma_table_info('taskflow_effect_dispatch_attempts') WHERE name = 'provider_effect_key'",
        )
        .fetch_one(&store.pool)
        .await
        .expect("canonical provider identity column");
        assert_eq!(provider_columns, 1);
        store.close().await;
    }
}

#[tokio::test]
async fn v22_provider_identity_only_attempt_upgrades_without_rewriting_history_or_payload() {
    use crate::TaskFlowDefinition;
    use crate::TaskFlowEdgeSpec;
    use crate::TaskFlowFence;
    use crate::TaskFlowNodeKind;
    use crate::TaskFlowNodeSpec;
    use codex_hepta_contracts::ProviderEffectKey;

    // Build the actual prior schema from its unchanged migration bytes.
    let (pool, history_home) = historical_pool(false).await;
    let mut connection = pool.acquire().await.expect("v22 connection");
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=22).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("v22 migration");
    }
    drop(connection);
    let before: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("exact v22 checksums");
    assert_eq!(before.len(), 22);
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
    let legacy = AutomationStore {
        pool: pool.clone(),
        owner_agent_id: owner.clone(),
        path: history_home.path().join("historical.sqlite3"),
        timer_epoch: sqlx::query_scalar(
            "SELECT writer_epoch FROM automation_timer_lifecycle WHERE singleton = 1",
        )
        .fetch_one(&pool)
        .await
        .expect("legacy timer"),
    };
    let fence =
        TaskFlowFence::new(owner.clone(), "effect-owner", 1, 1, "effect-fence").expect("fence");
    let definition = TaskFlowDefinition::new(
        "effect-recovery",
        1,
        "work",
        vec![
            TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
            TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
        ],
        vec![
            TaskFlowEdgeSpec::new("work", "success"),
            TaskFlowEdgeSpec::new("work", "failure"),
        ],
        Vec::new(),
        Sha256Digest::for_bytes(b"effect-policy"),
    )
    .expect("definition");
    legacy
        .register_taskflow_definition(&definition, &fence, 10)
        .await
        .expect("legacy definition");
    legacy
        .create_taskflow_run(
            "retained-effect",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "effect-thread",
            10,
        )
        .await
        .expect("legacy run");
    let key =
        ProviderEffectKey::for_operation("provider:test", "retained-effect", "work").expect("key");
    let digest = Sha256Digest::for_bytes(b"legacy wire is not recoverable");
    sqlx::query("INSERT INTO taskflow_effect_dispatch_attempts (
        owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
        binding_digest, destination_id, authority_epoch, grant_id, grant_nonce_digest,
        record_command_id, started_at_ms, provider_effect_key
    ) VALUES (?, 'retained-effect', 'work', 1, ?, ?, ?, 'provider:test', 7, 'legacy-grant', ?, 'legacy-command', 30, ?)")
        .bind(owner.as_str()).bind(digest.as_str()).bind(digest.as_str()).bind(digest.as_str())
        .bind(Sha256Digest::for_bytes(b"legacy-nonce").as_str()).bind(key.as_str())
        .execute(&pool).await.expect("exact old key-only row");

    let root = tempfile::tempdir().expect("reopen destination");
    let destination = root.path().canonicalize().expect("canonical destination");
    sqlx::query("VACUUM INTO ?")
        .bind(
            destination
                .join(AUTOMATION_DB_FILENAME)
                .to_str()
                .expect("path"),
        )
        .execute(&pool)
        .await
        .expect("persist exact old schema");
    legacy.close().await;

    for _ in 0..2 {
        let store = AutomationStore::open_root(destination.clone(), owner.clone())
            .await
            .expect("public upgrade/reopen");
        let pending = store
            .authorized_taskflow_effect_attempt("retained-effect", "work", 1)
            .await
            .expect("compatible key-only row")
            .expect("retained");
        assert_eq!(pending.provider_effect_key.as_ref(), Some(&key));
        assert_eq!(pending.payload_digest, digest);
        assert_eq!(pending.wire_payload, None);
        let after: Vec<(i64, Vec<u8>)> = sqlx::query_as(
            "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 22 ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await
        .expect("unchanged checksums");
        assert_eq!(after, before);
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&store.pool)
            .await
            .expect("current schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        assert!(
            sqlx::query("UPDATE taskflow_effect_dispatch_attempts SET wire_payload = ?")
                .bind(b"manufactured recovery bytes".as_slice())
                .execute(&store.pool)
                .await
                .is_err()
        );
        store.close().await;
    }
}
