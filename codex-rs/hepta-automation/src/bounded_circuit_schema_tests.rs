use codex_hepta_contracts::AgentId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::migrate::Migrate;
use sqlx::migrate::Migrator;

use crate::AUTOMATION_SCHEMA_VERSION;
use crate::AutomationStore;
use crate::circuit_runtime_tests::definition;
use crate::circuit_runtime_tests::fence;
use crate::circuit_runtime_tests::start;

static MIGRATOR: Migrator = sqlx::migrate!("./migrations");

#[tokio::test]
async fn current_v23_history_and_bounded_profile_coexist_after_real_owner_reopen() {
    let temp = tempfile::tempdir().expect("isolated owner");
    let root = temp.path().canonicalize().expect("canonical owner root");
    let sqlite_home = AbsolutePathBuf::try_from(root.clone()).expect("absolute SQLite home");
    let pool = SqliteConfig::new_for_testing(sqlite_home)
        .open_durable_evidence_pool(&root.join("automation_1.sqlite3"))
        .await
        .expect("audited SQLite owner");
    let mut connection = pool.acquire().await.expect("owner connection");
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await
        .expect("migration journal");
    for migration in MIGRATOR.iter().filter(|migration| migration.version <= 23) {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("unchanged current migration");
        if migration.version == 3 {
            sqlx::query(
                "INSERT INTO automation_meta VALUES (1, 3, '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12')",
            )
            .execute(&mut *connection)
            .await
            .expect("original owner identity");
        }
    }
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
    sqlx::query(
        "INSERT INTO circuit_v2_definitions VALUES (?, 'retained', 1, 'digest', '{}', NULL, 0)",
    )
    .bind(owner.as_str())
    .execute(&mut *connection)
    .await
    .expect("retained current profile record");
    drop(connection);
    let before: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("original current migration identities");
    assert_eq!(before.len(), 23);
    pool.close().await;

    let store = AutomationStore::open_root(root.clone(), owner.clone())
        .await
        .expect("real owner upgrades without changing historical checksums");
    let mut bounded = definition();
    bounded.circuit_id = "retained".to_string();
    let start = start();
    let receipt = store
        .create_bounded_circuit_run(&bounded, &start, &fence(/*generation*/ 1))
        .await
        .expect("bounded profile has independent storage for the same circuit key");
    let expected_run = receipt.run;
    store.close().await;

    let reopened = AutomationStore::open_root(root, owner.clone())
        .await
        .expect("reopen both original and bounded profiles");
    let after: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 23 ORDER BY version",
    )
    .fetch_all(reopened.taskflow_pool())
    .await
    .expect("retained migration identities");
    assert_eq!(after, before);
    let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
        .fetch_one(reopened.taskflow_pool())
        .await
        .expect("upgraded owner schema");
    assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
    let retained: String = sqlx::query_scalar(
        "SELECT definition_json FROM circuit_v2_definitions WHERE owner_agent_id = ? AND circuit_id = 'retained' AND version = 1",
    )
    .bind(owner.as_str())
    .fetch_one(reopened.taskflow_pool())
    .await
    .expect("unchanged current profile record");
    assert_eq!(retained, "{}");
    let restored = reopened
        .bounded_circuit_run(&start.run_id)
        .await
        .expect("bounded history replay")
        .expect("original bounded run");
    assert_eq!(restored, expected_run);
    let bounded_json: String = sqlx::query_scalar(
        "SELECT definition_json FROM bounded_circuit_v2_definitions WHERE owner_agent_id = ? AND circuit_id = 'retained' AND version = 1",
    )
    .bind(owner.as_str())
    .fetch_one(reopened.taskflow_pool())
    .await
    .expect("separate bounded definition");
    assert_eq!(
        serde_json::from_str::<crate::BoundedCircuitDefinitionV2>(&bounded_json)
            .expect("bounded canonical definition"),
        bounded
    );
    reopened.close().await;
}
