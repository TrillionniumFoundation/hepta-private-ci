//! Exercise the production open path without changing durability or startup budgets.
use super::*;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use pretty_assertions::assert_eq;

#[derive(Debug, PartialEq, Eq)]
struct MigrationLedgerRow {
    version: i64,
    description: String,
    installed_on: String,
    success: bool,
    checksum: Vec<u8>,
    execution_time: i64,
}

async fn migration_ledger(pool: &SqlitePool) -> Vec<MigrationLedgerRow> {
    sqlx::query(
        "SELECT version, description, installed_on, success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("read the complete migration ledger")
    .into_iter()
    .map(|row| MigrationLedgerRow {
        version: row.try_get("version").expect("migration version"),
        description: row.try_get("description").expect("migration description"),
        installed_on: row
            .try_get("installed_on")
            .expect("migration installation time"),
        success: row.try_get("success").expect("migration success"),
        checksum: row.try_get("checksum").expect("migration checksum"),
        execution_time: row
            .try_get("execution_time")
            .expect("migration execution time"),
    })
    .collect()
}

async fn schema_inventory(pool: &SqlitePool) -> Vec<(String, String, String, Option<String>)> {
    sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema
         ORDER BY type, name, tbl_name, sql",
    )
    .fetch_all(pool)
    .await
    .expect("read the exact persisted schema inventory")
}

async fn assert_complete_compiled_ledger(pool: &SqlitePool) {
    let ledger = migration_ledger(pool).await;
    assert_eq!(
        MIGRATOR.migrations.len(),
        24,
        "the reviewed canonical migration set"
    );
    assert_eq!(ledger.len(), MIGRATOR.migrations.len());
    for (row, migration) in ledger.iter().zip(MIGRATOR.iter()) {
        assert_eq!(row.version, migration.version);
        assert_eq!(row.description, migration.description.as_ref());
        assert!(row.success);
        assert_eq!(row.checksum.as_slice(), migration.checksum.as_ref());
        assert!(row.execution_time >= 0, "timing update remains present");
    }
}

async fn assert_compiled_ledger_prefix(pool: &SqlitePool, through: i64) {
    let ledger = migration_ledger(pool).await;
    let expected = MIGRATOR
        .iter()
        .take_while(|migration| migration.version <= through)
        .collect::<Vec<_>>();
    assert_eq!(ledger.len(), expected.len());
    for (row, migration) in ledger.iter().zip(expected) {
        assert_eq!(row.version, migration.version);
        assert_eq!(row.description, migration.description.as_ref());
        assert!(row.success);
        assert_eq!(row.checksum.as_slice(), migration.checksum.as_ref());
        assert!(row.execution_time >= 0, "timing update remains present");
    }
}

async fn assert_evidence_pragmas(pool: &SqlitePool) {
    let mut connection = pool
        .acquire()
        .await
        .expect("acquire the evidence connection");
    let journal: String = sqlx::query_scalar("PRAGMA journal_mode")
        .fetch_one(&mut *connection)
        .await
        .expect("journal mode");
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(&mut *connection)
        .await
        .expect("synchronous level");
    let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut *connection)
        .await
        .expect("foreign key enforcement");
    let recursive_triggers: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut *connection)
        .await
        .expect("recursive trigger enforcement");
    assert_eq!(journal, "wal");
    assert_eq!(synchronous, 2);
    assert_eq!(foreign_keys, 1);
    assert_eq!(recursive_triggers, 1);
}

#[tokio::test]
async fn atomic_migration_open_preserves_full_ledger_owner_and_reopen() {
    let temp = tempfile::tempdir().expect("isolated cognitive migration fixture");
    let owner = agent_id(/*suffix*/ 231);
    let agent_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&agent_layout)
        .await
        .expect("production cold open");
    assert_complete_compiled_ledger(&store.pool).await;
    assert_evidence_pragmas(&store.pool).await;
    let before_ledger = migration_ledger(&store.pool).await;
    let before_schema = schema_inventory(&store.pool).await;
    let path = store.path().to_path_buf();
    assert_eq!(store.owner_agent_id(), &owner);
    store.close().await;

    let reopened = CognitiveStore::open(&agent_layout)
        .await
        .expect("production reopen");
    assert_eq!(reopened.path(), path.as_path());
    assert_eq!(reopened.owner_agent_id(), &owner);
    assert_eq!(migration_ledger(&reopened.pool).await, before_ledger);
    assert_eq!(schema_inventory(&reopened.pool).await, before_schema);
    assert_evidence_pragmas(&reopened.pool).await;
    reopened.close().await;
}

#[tokio::test]
async fn failed_late_migration_preserves_committed_prefix_without_partial_schema() {
    for failure_sql in [
        "CREATE TABLE migration_atomicity_fixture (value TEXT NOT NULL);
         INSERT INTO migration_atomicity_fixture(value) VALUES ('retained owner data');
         CREATE TRIGGER migration_atomicity_fail_last
         BEFORE INSERT ON _sqlx_migrations WHEN NEW.version = 22
         BEGIN
             SELECT RAISE(ABORT, 'cognitive migration atomicity fixture');
         END;",
        "CREATE TABLE migration_atomicity_fixture (value TEXT NOT NULL);
         INSERT INTO migration_atomicity_fixture(value) VALUES ('retained owner data');
         CREATE TRIGGER migration_atomicity_fail_last
         BEFORE INSERT ON _sqlx_migrations WHEN NEW.version = 23
         BEGIN
             SELECT RAISE(ABORT, 'cognitive migration atomicity fixture');
         END;",
        "CREATE TABLE migration_atomicity_fixture (value TEXT NOT NULL);
         INSERT INTO migration_atomicity_fixture(value) VALUES ('retained owner data');
         CREATE TRIGGER migration_atomicity_fail_last
         BEFORE INSERT ON _sqlx_migrations WHEN NEW.version = 24
         BEGIN
             SELECT RAISE(ABORT, 'cognitive migration atomicity fixture');
         END;",
    ] {
        let temp = tempfile::tempdir().expect("isolated migration rollback fixture");
        let owner = agent_id(/*suffix*/ 232);
        let agent_layout = layout(&temp, &owner);
        let pool = open_v2_test_pool(&agent_layout)
            .await
            .expect("real committed version-two store");
        assert_eq!(
            MIGRATOR.iter().last().expect("compiled migrations").version,
            24
        );
        // Each selected real script executes before SQLx inserts its ledger row.
        // An actual SQLite trigger aborts that insertion, after all earlier
        // pending scripts have run. No migration SQL or checksum is substituted.
        sqlx::raw_sql(failure_sql)
            .execute(&pool)
            .await
            .expect("install the isolated late-failure fixture");
        let before_ledger = migration_ledger(&pool).await;
        assert_eq!(
            before_ledger
                .iter()
                .map(|row| row.version)
                .collect::<Vec<_>>(),
            vec![1, 2]
        );
        let before_schema = schema_inventory(&pool).await;
        let path = agent_layout.cognitive_root().join(COGNITIVE_DB_FILENAME);
        pool.close().await;

        let error = match CognitiveStore::open(&agent_layout).await {
            Ok(store) => {
                store.close().await;
                panic!("the genuine migration ledger failure must propagate");
            }
            Err(error) => error,
        };
        assert!(matches!(error, CognitiveStoreError::Unavailable(message)
                if message.contains("cognitive migration atomicity fixture")));

        let home = AbsolutePathBuf::try_from(
            agent_layout
                .cognitive_root()
                .canonicalize()
                .expect("canonical cognitive root"),
        )
        .expect("absolute cognitive root");
        let inspected = SqliteConfig::from_sqlite_home(home)
            .open_durable_evidence_pool(&path)
            .await
            .expect("independent connection after the failed production open");
        assert_eq!(migration_ledger(&inspected).await, before_ledger);
        assert_eq!(schema_inventory(&inspected).await, before_schema);
        let retained: Vec<String> =
            sqlx::query_scalar("SELECT value FROM migration_atomicity_fixture")
                .fetch_all(&inspected)
                .await
                .expect("retained preexisting data");
        assert_eq!(retained, vec!["retained owner data".to_owned()]);
        let stored_owner: String =
            sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
                .fetch_one(&inspected)
                .await
                .expect("retained owner binding");
        assert_eq!(stored_owner, owner.as_str());
        assert_evidence_pragmas(&inspected).await;

        sqlx::query("DROP TRIGGER migration_atomicity_fail_last")
            .execute(&inspected)
            .await
            .expect("remove only the owned failure trigger");
        inspected.close().await;
        let reopened = CognitiveStore::open(&agent_layout)
            .await
            .expect("production retry after removing the owned fixture failure");
        assert_complete_compiled_ledger(&reopened.pool).await;
        let retained: Vec<String> =
            sqlx::query_scalar("SELECT value FROM migration_atomicity_fixture")
                .fetch_all(&reopened.pool)
                .await
                .expect("preexisting data after completed migration");
        assert_eq!(retained, vec!["retained owner data".to_owned()]);
        reopened.close().await;
    }
}

#[path = "cognitive_retirement_ack_migration_tests.rs"]
mod retirement_ack;
