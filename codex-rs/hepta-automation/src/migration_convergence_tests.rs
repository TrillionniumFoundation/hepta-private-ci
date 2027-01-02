use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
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
    let (canonical, canonical_home) = historical_pool(/*displaced*/ false).await;
    let (displaced, displaced_home) = historical_pool(/*displaced*/ true).await;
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
        let (pool, _history_home) = historical_pool(/*displaced*/ true).await;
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
    reopen_persisted_history(/*displaced*/ false, /*after_rebind*/ false).await;
}

#[tokio::test]
async fn canonical_cut_after_rebind_reopens() {
    reopen_persisted_history(/*displaced*/ false, /*after_rebind*/ true).await;
}

#[tokio::test]
async fn displaced_cut_before_rebind_reopens() {
    reopen_persisted_history(/*displaced*/ true, /*after_rebind*/ false).await;
}

#[tokio::test]
async fn displaced_cut_after_rebind_reopens() {
    reopen_persisted_history(/*displaced*/ true, /*after_rebind*/ true).await;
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
    let (pool, _history_home) = historical_pool(/*displaced*/ false).await;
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
async fn historical_owner_migration_only_persists_on_success() {
    let (pool, _home) = historical_pool(/*displaced*/ true).await;
    let read_journal = || {
        sqlx::query_as::<_, (i64, Vec<u8>)>(
            "SELECT version, checksum FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
    };
    let before = read_journal().await.expect("original migration identities");
    let other = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("another layout");
    assert!(matches!(
        migrate_for_owner(&pool, &other).await,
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
        migrate_for_owner(&pool, &owner).await,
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

    migrate_for_owner(&pool, &owner)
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
        validate_owner_metadata_before_migration(&mut transaction, &owner)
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

async fn historical_listing_pool(original_v20: bool) -> (SqlitePool, TempDir) {
    let (pool, home) = historical_pool(/*displaced*/ false).await;
    let mut connection = pool.acquire().await.expect("original listing connection");
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=19).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("common original listing migration");
    }
    if original_v20 {
        let mut listing = MIGRATOR
            .iter()
            .find(|migration| migration.version == 24)
            .expect("unchanged original listing SQL")
            .clone();
        listing.version = 20;
        connection
            .apply("_sqlx_migrations", &listing)
            .await
            .expect("original listing version 20");
    } else {
        for migration in MIGRATOR
            .iter()
            .filter(|migration| (20..=23).contains(&migration.version))
        {
            connection
                .apply("_sqlx_migrations", migration)
                .await
                .expect("current canonical version 23");
        }
    }
    sqlx::query("INSERT INTO automation_tasks(task_id, owner_agent_id, thread_id, prompt, schedule_kind, state, next_occurrence, created_at_ms, updated_at_ms) VALUES ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30', '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12', 'retained-listing-thread', 'retained listing task', 'once', 'cancelled', 1, 10, 20)")
        .execute(&mut *connection)
        .await
        .expect("original listing task");
    sqlx::query("UPDATE automation_timer_lifecycle SET phase = 'draining' WHERE singleton = 1")
        .execute(&mut *connection)
        .await
        .expect("original draining owner");
    drop(connection);
    (pool, home)
}

#[tokio::test]
async fn listing_v20_owner_reopens_with_exact_original_history_and_tasks() {
    assert_listing_history_reopens(/*original_v20*/ true).await;
}

#[tokio::test]
async fn canonical_v23_owner_reopens_with_retained_history_and_tasks() {
    assert_listing_history_reopens(/*original_v20*/ false).await;
}

async fn assert_listing_history_reopens(original_v20: bool) {
    let (pool, _history_home) = historical_listing_pool(original_v20).await;
    let before: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("original listing checksums");
    let root = tempfile::tempdir().expect("listing destination root");
    let destination = root.path().canonicalize().expect("canonical listing path");
    sqlx::query("VACUUM INTO ?")
        .bind(
            destination
                .join(AUTOMATION_DB_FILENAME)
                .to_str()
                .expect("path"),
        )
        .execute(&pool)
        .await
        .expect("persist original listing history");
    pool.close().await;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
    let provider = MIGRATOR
        .iter()
        .find(|migration| migration.version == 20)
        .expect("provider SQL");
    let listing = MIGRATOR
        .iter()
        .find(|migration| migration.version == 24)
        .expect("listing SQL");
    for _ in 0..2 {
        let store = AutomationStore::open_root(destination.clone(), owner.clone())
            .await
            .expect("matching original listing owner reopens");
        let adopted: Vec<(i64, Vec<u8>)> = sqlx::query_as(
            "SELECT version, checksum FROM _sqlx_migrations WHERE version IN (20, 24) ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await
        .expect("distinct provider and original listing identities");
        assert_eq!(
            adopted,
            [
                (20, provider.checksum.to_vec()),
                (24, listing.checksum.to_vec())
            ]
        );
        let checksums: Vec<Vec<u8>> =
            sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
                .fetch_all(&store.pool)
                .await
                .expect("complete canonical history");
        assert!(before.iter().all(|checksum| checksums.contains(checksum)));
        assert_eq!(checksums.len(), MIGRATOR.iter().count());
        let task: (String, String, String, i64, i64) = sqlx::query_as(
            "SELECT thread_id,prompt,state,created_at_ms,updated_at_ms FROM automation_tasks",
        )
        .fetch_one(&store.pool)
        .await
        .expect("retained original listing task");
        assert_eq!(
            task,
            (
                "retained-listing-thread".to_owned(),
                "retained listing task".to_owned(),
                "cancelled".to_owned(),
                10,
                20,
            )
        );
        let timer: (i64, String) = sqlx::query_as(
            "SELECT writer_epoch,phase FROM automation_timer_lifecycle WHERE singleton = 1",
        )
        .fetch_one(&store.pool)
        .await
        .expect("retained original timer lifecycle");
        assert_eq!(timer, (1, "draining".to_owned()));
        let schema: i64 =
            sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
                .fetch_one(&store.pool)
                .await
                .expect("final owner schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        store.close().await;
    }
}

#[tokio::test]
async fn unknown_dirty_or_occupied_listing_history_is_not_relabelled() {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 20",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 20",
        "INSERT INTO _sqlx_migrations(version,description,installed_on,success,checksum,execution_time) SELECT 24,description,installed_on,success,checksum,execution_time FROM _sqlx_migrations WHERE version = 20",
    ] {
        let (pool, _history_home) = historical_listing_pool(/*original_v20*/ true).await;
        sqlx::query(mutation)
            .execute(&pool)
            .await
            .expect("invalid original listing history");
        let before: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
            "SELECT version,checksum,success FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
        .await
        .expect("before rejected listing remap");
        assert!(matches!(
            reconcile_legacy_migration_ids(&pool).await,
            Err(AutomationError::Corrupt)
        ));
        let after: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
            "SELECT version,checksum,success FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
        .await
        .expect("after rejected listing remap");
        assert_eq!(after, before);
        let schema: i64 =
            sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
                .fetch_one(&pool)
                .await
                .expect("unmodified listing metadata");
        assert_eq!(schema, 20);
        pool.close().await;
    }
}

#[tokio::test]
async fn matching_metadata_does_not_migrate_foreign_task_owner() {
    use pretty_assertions::assert_eq;

    for displaced in [false, true] {
        let (pool, _history_home) = historical_pool(displaced).await;
        sqlx::query(
            "INSERT INTO automation_tasks
             (task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
              next_occurrence, created_at_ms, updated_at_ms)
             VALUES
             ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30',
              '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13',
              'retained-thread', 'retained foreign task', 'once', 'cancelled', 1, 10, 20)",
        )
        .execute(&pool)
        .await
        .expect("foreign task in an otherwise matching historical owner");
        let read_history = || {
            sqlx::query_as::<_, (i64, String, String, Vec<u8>, bool, i64)>(
                "SELECT version, description, CAST(installed_on AS TEXT), checksum,
                        success, execution_time
                 FROM _sqlx_migrations ORDER BY version",
            )
            .fetch_all(&pool)
        };
        let before = read_history().await.expect("original migration history");
        let metadata_before: (i64, i64, String) =
            sqlx::query_as("SELECT singleton, schema_version, owner_agent_id FROM automation_meta")
                .fetch_one(&pool)
                .await
                .expect("original metadata");
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("metadata owner");
        assert!(matches!(
            open::migrate_owner(&pool, &owner).await,
            Err(AutomationError::AccessDenied)
        ));
        assert_eq!(
            read_history().await.expect("unchanged migration history"),
            before
        );
        let metadata: (i64, i64, String) =
            sqlx::query_as("SELECT singleton, schema_version, owner_agent_id FROM automation_meta")
                .fetch_one(&pool)
                .await
                .expect("unchanged metadata");
        assert_eq!(metadata, metadata_before);
        let tasks: Vec<(String, String)> =
            sqlx::query_as("SELECT owner_agent_id, prompt FROM automation_tasks")
                .fetch_all(&pool)
                .await
                .expect("unchanged task records");
        assert_eq!(
            tasks,
            vec![(
                "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13".to_owned(),
                "retained foreign task".to_owned()
            )]
        );
        pool.close().await;
    }
}

#[tokio::test]
async fn unsupported_effect_schema_requires_its_complete_original_committed_prefix() {
    for (cut, expected_schema) in [(26, 26), (27, 21)] {
        for mutation in [
            "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 5",
            "UPDATE _sqlx_migrations SET success = 0 WHERE version = 5",
            "DELETE FROM _sqlx_migrations WHERE version = 5",
            "DELETE FROM _sqlx_migrations WHERE version = 26",
            "INSERT INTO _sqlx_migrations(version, description, installed_on, success, checksum, execution_time)
             SELECT 1000, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 5",
        ] {
            let (pool, _history_home) = historical_pool(/*displaced*/ false).await;
            MIGRATOR
                .run_to(cut, &pool)
                .await
                .expect("actual current committed migration prefix");
            let actual_schema: i64 = sqlx::query_scalar(
                "SELECT schema_version FROM automation_meta WHERE singleton = 1",
            )
            .fetch_one(&pool)
            .await
            .expect("schema emitted by original SQL");
            assert_eq!(actual_schema, expected_schema);
            sqlx::query(
                "INSERT INTO automation_tasks
                 (task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
                  next_occurrence, created_at_ms, updated_at_ms)
                 VALUES ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30',
                         '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12',
                         'retained-prefix-thread', 'retained prefix task',
                         'once', 'cancelled', 1, 10, 20)",
            )
            .execute(&pool)
            .await
            .expect("retained original task");
            sqlx::query(mutation)
                .execute(&pool)
                .await
                .expect("controlled incomplete or substituted journal");
            let before: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
                "SELECT version, description, CAST(installed_on AS TEXT), success, checksum,
                        execution_time FROM _sqlx_migrations ORDER BY version",
            )
            .fetch_all(&pool)
            .await
            .expect("all six journal fields before refusal");
            let metadata_before: (i64, i64, String) = sqlx::query_as(
                "SELECT singleton, schema_version, owner_agent_id FROM automation_meta",
            )
            .fetch_one(&pool)
            .await
            .expect("original owner metadata");
            let schema_before: Vec<(String, String, String, String)> = sqlx::query_as(
                "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
                 WHERE sql IS NOT NULL ORDER BY type, name",
            )
            .fetch_all(&pool)
            .await
            .expect("original logical schema");
            let owner =
                AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
            assert!(matches!(
                open::migrate_owner(&pool, &owner).await,
                Err(AutomationError::Corrupt)
            ));
            let after: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
                "SELECT version, description, CAST(installed_on AS TEXT), success, checksum,
                        execution_time FROM _sqlx_migrations ORDER BY version",
            )
            .fetch_all(&pool)
            .await
            .expect("unchanged complete journal");
            assert_eq!(after, before, "cut {cut}: {mutation}");
            let metadata_after: (i64, i64, String) = sqlx::query_as(
                "SELECT singleton, schema_version, owner_agent_id FROM automation_meta",
            )
            .fetch_one(&pool)
            .await
            .expect("unchanged metadata");
            assert_eq!(metadata_after, metadata_before);
            let schema_after: Vec<(String, String, String, String)> = sqlx::query_as(
                "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
                 WHERE sql IS NOT NULL ORDER BY type, name",
            )
            .fetch_all(&pool)
            .await
            .expect("unchanged logical schema");
            assert_eq!(schema_after, schema_before);
            let tasks: Vec<(String, String, String, String, String, String, i64, i64, i64)> =
                sqlx::query_as(
                    "SELECT task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
                            next_occurrence, created_at_ms, updated_at_ms
                     FROM automation_tasks ORDER BY task_id",
                )
                .fetch_all(&pool)
                .await
                .expect("unchanged task history");
            assert_eq!(
                tasks,
                vec![(
                    "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30".to_owned(),
                    owner.to_string(),
                    "retained-prefix-thread".to_owned(),
                    "retained prefix task".to_owned(),
                    "once".to_owned(),
                    "cancelled".to_owned(),
                    1,
                    10,
                    20,
                )]
            );
            pool.close().await;
        }
    }
}
