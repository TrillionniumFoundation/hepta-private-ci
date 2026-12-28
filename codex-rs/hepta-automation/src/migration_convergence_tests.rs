use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::migrate::Migrate;
use tempfile::TempDir;

use super::*;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

async fn historical_pool(displaced: bool) -> FixtureResult<(SqlitePool, TempDir)> {
    // Keep an isolated SQLite home alive for the entire historical replay.
    // Use the same audited connection shim as the durable automation owner;
    // in-memory PoolOptions::connect bypasses its connection policy.
    let home = tempfile::tempdir()?;
    let canonical_home = home.path().canonicalize()?;
    let sqlite_home = AbsolutePathBuf::try_from(canonical_home.clone())?;
    let pool = SqliteConfig::new_for_testing(sqlite_home)
        .open_durable_evidence_pool(&canonical_home.join("historical.sqlite3"))
        .await?;
    let mut connection = pool.acquire().await?;
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await?;
    for version in 1..=3 {
        let migration = MIGRATOR
            .iter()
            .find(|migration| migration.version == version)
            .ok_or("base migration")?;
        connection.apply("_sqlx_migrations", migration).await?;
    }
    sqlx::query(
        "INSERT INTO automation_meta VALUES (1, 3, '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12')",
    )
    .execute(&mut *connection)
    .await?;
    for (version, source) in [
        (4, if displaced { 17 } else { 4 }),
        (5, if displaced { 18 } else { 5 }),
    ] {
        let mut migration = MIGRATOR
            .iter()
            .find(|migration| migration.version == source)
            .ok_or("original SQL")?
            .clone();
        migration.version = version;
        connection.apply("_sqlx_migrations", &migration).await?;
    }
    drop(connection);
    Ok((pool, home))
}

#[tokio::test]
async fn historical_sqlite_shim_keeps_parallel_owner_fixtures_isolated() {
    let (canonical, canonical_home) = historical_pool(/*displaced*/ false)
        .await
        .expect("historical SQLite fixture");
    let (displaced, displaced_home) = historical_pool(/*displaced*/ true)
        .await
        .expect("historical SQLite fixture");
    assert_ne!(canonical_home.path(), displaced_home.path());
    assert!(canonical_home.path().join("historical.sqlite3").is_file());
    assert!(displaced_home.path().join("historical.sqlite3").is_file());

    let original_displaced: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&displaced)
            .await
            .expect("independent displaced migration history");
    let mutation = sqlx::query("UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 4")
        .execute(&canonical)
        .await
        .expect("corrupt only the canonical test fixture");
    assert_eq!(mutation.rows_affected(), 1);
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
        let (pool, _history_home) = historical_pool(displaced)
            .await
            .expect("historical SQLite fixture");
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
        let (pool, _history_home) = historical_pool(true)
            .await
            .expect("historical SQLite fixture");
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

async fn reopen_persisted_history(displaced: bool, after_rebind: bool) -> FixtureResult<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().join("owner");
    std::fs::create_dir(&root)?;
    let root = root.canonicalize()?;
    let (pool, _history_home) = historical_pool(displaced).await?;
    let before: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    if after_rebind {
        reconcile_legacy_migration_ids(&pool).await?;
    }
    // Reopen exactly the persisted cut before or after the repair transaction,
    // before later migrations: no live connection supplies hidden state.
    sqlx::query("VACUUM INTO ?")
        .bind(root.join(AUTOMATION_DB_FILENAME).to_str().ok_or("path")?)
        .execute(&pool)
        .await?;
    pool.close().await;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let store = AutomationStore::open_root(root.clone(), owner.clone()).await?;
    let after: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&store.pool)
            .await?;
    assert!(before.iter().all(|checksum| after.contains(checksum)));
    assert_eq!(after.len(), MIGRATOR.iter().count());
    store.close().await;
    let reopened = AutomationStore::open_root(root, owner).await?;
    assert!(reopened.timer_epoch() > 0);
    reopened.close().await;
    Ok(())
}

// Independent on-disk histories retain the default per-test watchdog and all
// checksum/restart assertions; one case cannot consume another case's budget.
#[tokio::test]
async fn canonical_cut_before_rebind_reopens() {
    reopen_persisted_history(false, false)
        .await
        .expect("historical reopen fixture");
}

#[tokio::test]
async fn canonical_cut_after_rebind_reopens() {
    reopen_persisted_history(false, true)
        .await
        .expect("historical reopen fixture");
}

#[tokio::test]
async fn displaced_cut_before_rebind_reopens() {
    reopen_persisted_history(true, false)
        .await
        .expect("historical reopen fixture");
}

#[tokio::test]
async fn displaced_cut_after_rebind_reopens() {
    reopen_persisted_history(true, true)
        .await
        .expect("historical reopen fixture");
}

#[tokio::test]
async fn occupied_relocation_rolls_back_all_history_rebinding() {
    let (pool, _history_home) = historical_pool(/*displaced*/ true)
        .await
        .expect("historical SQLite fixture");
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
    let (pool, _history_home) = historical_pool(false)
        .await
        .expect("historical SQLite fixture");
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

#[path = "migration_cursor_convergence_tests.rs"]
mod native_cursor_convergence_tests;

#[cfg(windows)]
#[test]
fn ordinary_windows_owner_root_accepts_os_verbatim_canonical_spelling() {
    let temp = tempfile::tempdir().expect("private test parent");
    let root = temp.path().join("automation-owner");
    create_private_directory(&root).expect("ordinary Windows owner root");
    assert!(root.is_dir());
}

#[cfg(unix)]
#[test]
fn symlinked_owner_root_is_rejected_before_sqlite_open() {
    let temp = tempfile::tempdir().expect("private test parent");
    let actual = temp.path().join("actual");
    std::fs::create_dir(&actual).expect("actual root");
    let redirected = temp.path().join("redirected");
    std::os::unix::fs::symlink(&actual, &redirected).expect("symlink fixture");
    assert!(matches!(
        create_private_directory(&redirected.join("owner")),
        Err(AutomationError::Invalid)
    ));
}

#[path = "migration_listing_convergence_tests.rs"]
mod listing;

#[path = "migration_bounded_lineage_tests.rs"]
mod bounded_lineage;

#[path = "migration_delivery_lineage_tests.rs"]
mod delivery;
#[tokio::test]
async fn historical_owner_migration_only_persists_on_success() {
    let (pool, _home) = historical_pool(/*displaced*/ true)
        .await
        .expect("historical SQLite fixture");
    let read_journal = || {
        sqlx::query_as::<_, (i64, Vec<u8>)>(
            "SELECT version, checksum FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
    };
    let before = read_journal().await.expect("original migration identities");
    let other = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("another layout");
    assert!(matches!(
        open::migrate_owner(&pool, &other).await,
        Err(AutomationError::AccessDenied)
    ));
    assert_eq!(
        read_journal()
            .await
            .expect("unchanged migration identities"),
        before
    );
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("fixture owner");
    // Block a later migration after the legacy IDs would have been remapped.
    sqlx::query("CREATE INDEX circuit_v2_run_state_idx ON automation_tasks(task_id)")
        .execute(&pool)
        .await
        .expect("set up the migration conflict");
    assert!(matches!(
        open::migrate_owner(&pool, &owner).await,
        Err(AutomationError::Unavailable)
    ));
    assert_eq!(
        read_journal()
            .await
            .expect("rolled back migration identities"),
        before
    );
    sqlx::query("DROP INDEX circuit_v2_run_state_idx")
        .execute(&pool)
        .await
        .expect("remove the migration conflict");

    open::migrate_owner(&pool, &owner)
        .await
        .expect("original owner can still migrate");
    verify_store(&pool, &owner)
        .await
        .expect("current owner store");
}

#[tokio::test]
async fn fresh_and_empty_owner_metadata_preflight_initializes_and_reopens() {
    use pretty_assertions::assert_eq;

    for existing_empty in [false, true] {
        let directory = tempfile::tempdir().expect("new root");
        let root = directory
            .path()
            .canonicalize()
            .expect("canonical fixture root");
        let database = root.join(AUTOMATION_DB_FILENAME);
        if existing_empty {
            std::fs::File::create(&database).expect("empty database");
        }
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
        // Keep the database under public open_root untouched by the timing probe.
        let probe_directory = tempfile::tempdir().expect("new preflight probe root");
        let probe_root = probe_directory
            .path()
            .canonicalize()
            .expect("canonical preflight probe root");
        let probe_database = probe_root.join(AUTOMATION_DB_FILENAME);
        if existing_empty {
            std::fs::File::create(&probe_database).expect("empty probe database");
        }
        let sqlite_home =
            AbsolutePathBuf::try_from(probe_root).expect("absolute SQLite probe home");
        let pool = SqliteConfig::from_sqlite_home(sqlite_home)
            .open_durable_evidence_pool(&probe_database)
            .await
            .expect("production evidence pool");
        let mut transaction = pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("owner transaction");
        let objects: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM main.sqlite_schema")
            .fetch_one(&mut *transaction)
            .await
            .expect("schema before owner migration");
        assert_eq!(objects, 0);
        open::validate_owner_metadata_before_migration(&mut transaction, &owner)
            .await
            .expect("fresh owner metadata preflight");
        transaction
            .rollback()
            .await
            .expect("finish read-only preflight");
        pool.close().await;

        if existing_empty {
            assert_eq!(
                std::fs::metadata(&database)
                    .expect("untouched empty database")
                    .len(),
                0
            );
        } else {
            assert!(!database.exists());
        }

        // Exercise public first creation and same-owner reopen independently.
        // Retain the exact current schema, owner, and normal epoch checks.
        for _ in 0..2 {
            let store = AutomationStore::open_root(root.clone(), owner.clone())
                .await
                .expect("initialize or reopen the same owner");
            assert_eq!(store.owner_agent_id(), &owner);
            let metadata: Vec<(i64, i64, String)> = sqlx::query_as(
                "SELECT singleton, schema_version, owner_agent_id FROM automation_meta",
            )
            .fetch_all(&store.pool)
            .await
            .expect("current owner metadata");
            assert_eq!(
                metadata,
                vec![(
                    1,
                    i64::from(AUTOMATION_SCHEMA_VERSION),
                    owner.as_str().to_owned()
                )]
            );
            assert!(store.timer_epoch() > 0);
            store.close().await;
        }
    }
}
