use super::*;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrate;

const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
type MigrationRecord = (i64, String, String, bool, Vec<u8>, i64);
type TaskRecord = (
    String,
    String,
    String,
    String,
    String,
    String,
    i64,
    i64,
    i64,
);

#[derive(Clone, Copy)]
enum HistoricalSchema {
    Canonical22,
    Canonical25,
    Canonical30,
    OriginalPq20,
    OriginalPq21,
    OriginalPq22,
    OriginalPq30,
    OriginalWire23,
    OriginalWire26,
    OriginalWire27,
}

const PUBLISHED_HISTORIES: [HistoricalSchema; 10] = [
    HistoricalSchema::Canonical22,
    HistoricalSchema::Canonical25,
    HistoricalSchema::Canonical30,
    HistoricalSchema::OriginalPq20,
    HistoricalSchema::OriginalPq21,
    HistoricalSchema::OriginalPq22,
    HistoricalSchema::OriginalPq30,
    HistoricalSchema::OriginalWire23,
    HistoricalSchema::OriginalWire26,
    HistoricalSchema::OriginalWire27,
];

async fn inspect_history(home: &tempfile::TempDir) -> SqlitePool {
    let root = home.path().canonicalize().expect("canonical owner root");
    SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(root.clone()).expect("absolute owner root"),
    )
    .open_durable_evidence_pool(&root.join(AUTOMATION_DB_FILENAME))
    .await
    .expect("persisted historical owner")
}

async fn original_history(schema: HistoricalSchema) -> (tempfile::TempDir, SqlitePool) {
    let temporary_root = std::env::temp_dir()
        .canonicalize()
        .expect("canonical temporary root");
    let home = tempfile::tempdir_in(temporary_root).expect("isolated historical owner");
    create_private_directory(home.path()).expect("private owner directory");
    let pool = inspect_history(&home).await;
    let (migrator, target, metadata_version) = match schema {
        HistoricalSchema::Canonical22 | HistoricalSchema::OriginalWire23 => (
            migration_profiles::original_effect_migrator()
                .expect("published original effect catalog"),
            22,
            22,
        ),
        HistoricalSchema::Canonical25 => (
            migration_profiles::original_effect_migrator()
                .expect("published original effect catalog"),
            25,
            25,
        ),
        HistoricalSchema::Canonical30 => (
            migration_profiles::original_effect_migrator()
                .expect("published original effect catalog"),
            30,
            30,
        ),
        HistoricalSchema::OriginalPq20
        | HistoricalSchema::OriginalPq21
        | HistoricalSchema::OriginalPq22
        | HistoricalSchema::OriginalPq30 => {
            let version = match schema {
                HistoricalSchema::OriginalPq20 => 20,
                HistoricalSchema::OriginalPq21 => 21,
                HistoricalSchema::OriginalPq22 => 22,
                HistoricalSchema::OriginalPq30 => 30,
                _ => unreachable!("matched original PQ history"),
            };
            (
                migration_profiles::original_pq_migrator().expect("published original PQ catalog"),
                version,
                version,
            )
        }
        HistoricalSchema::OriginalWire26 | HistoricalSchema::OriginalWire27 => (
            migration_profiles::original_wire_migrator().expect("published original wire catalog"),
            if matches!(schema, HistoricalSchema::OriginalWire26) {
                26
            } else {
                27
            },
            if matches!(schema, HistoricalSchema::OriginalWire26) {
                25
            } else {
                27
            },
        ),
    };
    migrator
        .run_to(1, &pool)
        .await
        .expect("original owner metadata schema");
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
    )
    .bind(OWNER)
    .execute(&pool)
    .await
    .expect("original logical owner before its published migrations");
    migrator
        .run_to(target, &pool)
        .await
        .expect("real original published migrations");
    let actual_metadata: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(&pool)
            .await
            .expect("metadata emitted by the original SQL");
    assert_eq!(actual_metadata, metadata_version);
    if matches!(schema, HistoricalSchema::OriginalWire23) {
        let mut original_wire = migration_profiles::original_wire_migrator()
            .expect("published original wire catalog")
            .iter()
            .find(|migration| migration.version == 26)
            .expect("unchanged original exact-wire SQL")
            .clone();
        original_wire.version = 23;
        let mut connection = pool.acquire().await.expect("original wire owner");
        connection
            .apply("_sqlx_migrations", &original_wire)
            .await
            .expect("real SQLx application of original branch version23");
    }
    sqlx::query(
        "INSERT INTO automation_tasks
        (task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
         next_occurrence, created_at_ms, updated_at_ms)
        VALUES ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30', ?,
        'retained-wire-lineage-thread', 'retained wire lineage task',
        'once', 'cancelled', 1, 10, 20)",
    )
    .bind(OWNER)
    .execute(&pool)
    .await
    .expect("nonempty original task history");
    sqlx::query("UPDATE automation_timer_lifecycle SET phase = 'draining' WHERE singleton = 1")
        .execute(&pool)
        .await
        .expect("retained draining owner");
    (home, pool)
}

async fn migration_records(pool: &SqlitePool) -> Vec<MigrationRecord> {
    sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
        FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("all six original SQLx journal fields")
}

async fn task_records(pool: &SqlitePool) -> Vec<TaskRecord> {
    sqlx::query_as(
        "SELECT task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
        next_occurrence, created_at_ms, updated_at_ms FROM automation_tasks ORDER BY task_id",
    )
    .fetch_all(pool)
    .await
    .expect("original task values")
}

async fn schema_records(pool: &SqlitePool) -> Vec<(String, String, String, String)> {
    sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
        WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .expect("exact logical schema")
}

#[tokio::test]
async fn canonical_and_original_wire_owners_reopen_with_exact_history_and_tasks() {
    for schema in PUBLISHED_HISTORIES {
        let (home, pool) = original_history(schema).await;
        let mut expected_original = migration_records(&pool).await;
        let tasks = task_records(&pool).await;
        assert_eq!(tasks.len(), 1);
        // The original effect v25 prefix owns the bounded/listing SQL at
        // 23/24/25. Its three exact identities move to the current catalog.
        // Wire v23 is byte-identical to current v23 and retains its version;
        // shared SQL cannot supply a distinct historical provenance bit.
        if matches!(schema, HistoricalSchema::Canonical25) {
            for row in &mut expected_original {
                row.0 = match row.0 {
                    23 => 24,
                    24 => 29,
                    25 => 30,
                    version => version,
                };
            }
        }
        let expected_count = match schema {
            HistoricalSchema::Canonical22
            | HistoricalSchema::Canonical25
            | HistoricalSchema::OriginalWire23 => 36,
            _ => 39,
        };
        pool.close().await;
        let owner = AgentId::parse(OWNER).expect("owner ID");
        for _ in 0..2 {
            let store = AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
                .await
                .expect("real owner upgrades and reopens");
            let actual = migration_records(&store.pool).await;
            assert_eq!(actual.len(), expected_count);
            for original in &expected_original {
                let persisted = actual
                    .iter()
                    .find(|row| row.0 == original.0)
                    .expect("original identity retained");
                assert_eq!(persisted, original);
            }
            assert_eq!(task_records(&store.pool).await, tasks);
            let metadata: (i64, String) = sqlx::query_as(
                "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton = 1",
            )
            .fetch_one(&store.pool)
            .await
            .expect("canonical owner metadata");
            assert_eq!(
                metadata,
                (i64::from(AUTOMATION_SCHEMA_VERSION), OWNER.to_string())
            );
            let phase: String = sqlx::query_scalar(
                "SELECT phase FROM automation_timer_lifecycle WHERE singleton = 1",
            )
            .fetch_one(&store.pool)
            .await
            .expect("retained owner phase");
            assert_eq!(phase, "draining");
            let rows: i64 =
                sqlx::query_scalar("SELECT count(*) FROM taskflow_effect_dispatch_payloads")
                    .fetch_one(&store.pool)
                    .await
                    .expect("canonical exact-wire table");
            assert_eq!(rows, 0);
            store.close().await;
        }
    }
}

#[tokio::test]
async fn final_wire_migration_failure_rolls_back_rebinding_and_schema() {
    // Retain the original shared-v23 failure cut and also exercise the
    // divergent wire catalog's actual v26 -> v27 finalization transaction.
    for history in [
        HistoricalSchema::OriginalWire23,
        HistoricalSchema::OriginalWire26,
    ] {
        let (home, pool) = original_history(history).await;
        sqlx::query(
            "CREATE TRIGGER controlled_wire_finalization_failure
            BEFORE INSERT ON _sqlx_migrations WHEN NEW.version = 27
            BEGIN SELECT RAISE(ABORT, 'controlled final migration write failure'); END",
        )
        .execute(&pool)
        .await
        .expect("last-step controlled failure");
        let before = migration_records(&pool).await;
        let tasks = task_records(&pool).await;
        let schema = schema_records(&pool).await;
        pool.close().await;
        let owner = AgentId::parse(OWNER).expect("owner ID");
        assert!(
            AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
                .await
                .is_err()
        );
        let pool = inspect_history(&home).await;
        assert_eq!(migration_records(&pool).await, before);
        assert_eq!(task_records(&pool).await, tasks);
        assert_eq!(schema_records(&pool).await, schema);
        sqlx::query("DROP TRIGGER controlled_wire_finalization_failure")
            .execute(&pool)
            .await
            .expect("remove only the private test failure");
        pool.close().await;
        let store = AutomationStore::open_root(home.path().to_path_buf(), owner)
            .await
            .expect("unchanged history can retry the complete owner transaction");
        assert_eq!(task_records(&store.pool).await, tasks);
        store.close().await;
    }
}

#[tokio::test]
async fn unknown_dirty_or_occupied_wire_history_is_not_relabelled() {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 23",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 23",
        "INSERT INTO _sqlx_migrations(version, description, installed_on, success, checksum, execution_time)
         SELECT 26, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 23",
    ] {
        let (home, pool) = original_history(HistoricalSchema::OriginalWire23).await;
        sqlx::query(mutation).execute(&pool).await.expect("controlled original history mismatch");
        let before = migration_records(&pool).await;
        let tasks = task_records(&pool).await;
        let schema = schema_records(&pool).await;
        pool.close().await;
        assert!(matches!(AutomationStore::open_root(home.path().to_path_buf(), AgentId::parse(OWNER).expect("owner ID")).await,
            Err(AutomationError::Corrupt)));
        let pool = inspect_history(&home).await;
        assert_eq!(migration_records(&pool).await, before);
        assert_eq!(task_records(&pool).await, tasks);
        assert_eq!(schema_records(&pool).await, schema);
        pool.close().await;
    }
}

#[tokio::test]
async fn final_catalog_convergence_failure_preserves_every_original_history() {
    for history in PUBLISHED_HISTORIES {
        let (home, pool) = original_history(history).await;
        sqlx::query(
            "CREATE TRIGGER controlled_catalog_convergence_failure
             BEFORE INSERT ON _sqlx_migrations WHEN NEW.version = 39
             BEGIN SELECT RAISE(ABORT, 'controlled catalog convergence failure'); END",
        )
        .execute(&pool)
        .await
        .expect("fail only the new last journal insertion");
        let before = migration_records(&pool).await;
        let tasks = task_records(&pool).await;
        let schema = schema_records(&pool).await;
        let metadata: (i64, String) = sqlx::query_as(
            "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton = 1",
        )
        .fetch_one(&pool)
        .await
        .expect("original metadata");
        pool.close().await;
        let owner = AgentId::parse(OWNER).expect("owner ID");
        assert!(
            AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
                .await
                .is_err()
        );
        let pool = inspect_history(&home).await;
        assert_eq!(migration_records(&pool).await, before);
        assert_eq!(task_records(&pool).await, tasks);
        assert_eq!(schema_records(&pool).await, schema);
        let retained_metadata: (i64, String) = sqlx::query_as(
            "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton = 1",
        )
        .fetch_one(&pool)
        .await
        .expect("metadata after complete rollback");
        assert_eq!(retained_metadata, metadata);
        sqlx::query("DROP TRIGGER controlled_catalog_convergence_failure")
            .execute(&pool)
            .await
            .expect("remove only the private test trigger");
        pool.close().await;
        for _ in 0..2 {
            let store = AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
                .await
                .expect("same history completes and cold-opens after rollback");
            assert_eq!(task_records(&store.pool).await, tasks);
            let version: i64 = sqlx::query_scalar(
                "SELECT schema_version FROM automation_meta WHERE singleton = 1",
            )
            .fetch_one(&store.pool)
            .await
            .expect("current owner version");
            assert_eq!(version, i64::from(AUTOMATION_SCHEMA_VERSION));
            store.close().await;
        }
    }
}
