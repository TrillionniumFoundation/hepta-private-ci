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
    OriginalWire23,
}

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
    let target = match schema {
        HistoricalSchema::Canonical25 => 25,
        HistoricalSchema::Canonical22 | HistoricalSchema::OriginalWire23 => 22,
    };
    MIGRATOR
        .run_to(target, &pool)
        .await
        .expect("real original canonical migrations");
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id) VALUES (1, ?, ?)",
    )
    .bind(target)
    .bind(OWNER)
    .execute(&pool)
    .await
    .expect("original logical owner");
    if matches!(schema, HistoricalSchema::OriginalWire23) {
        let mut original_wire = MIGRATOR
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
    for schema in [
        HistoricalSchema::Canonical22,
        HistoricalSchema::Canonical25,
        HistoricalSchema::OriginalWire23,
    ] {
        let (home, pool) = original_history(schema).await;
        let mut expected_original = migration_records(&pool).await;
        let tasks = task_records(&pool).await;
        assert_eq!(tasks.len(), 1);
        if matches!(schema, HistoricalSchema::OriginalWire23) {
            expected_original
                .iter_mut()
                .find(|row| row.0 == 23)
                .expect("real original wire-v23 row")
                .0 = 26;
        }
        pool.close().await;
        let owner = AgentId::parse(OWNER).expect("owner ID");
        for _ in 0..2 {
            let store = AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
                .await
                .expect("real owner upgrades and reopens");
            let actual = migration_records(&store.pool).await;
            assert_eq!(actual.len(), MIGRATOR.iter().count());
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
    let (home, pool) = original_history(HistoricalSchema::OriginalWire23).await;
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
