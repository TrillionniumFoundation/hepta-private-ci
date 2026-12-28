use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::sqlite::open_durable_pool;

#[tokio::test]
async fn missing_and_replaced_authority_triggers_fail_closed_on_reopen() {
    let root = tempfile::tempdir().unwrap();
    let fixture_path = root.path().join("fixture.sqlite");
    let fixture = AuthBusAuthorityStore::open(&fixture_path).await.unwrap();
    let triggers = sqlx::query_as::<_, (String, String)>(
        "SELECT name, tbl_name FROM sqlite_schema WHERE type = 'trigger' ORDER BY name",
    )
    .fetch_all(&fixture.pool)
    .await
    .unwrap();
    assert!(!triggers.is_empty());
    let (busy, _, _): (i64, i64, i64) = sqlx::query_as("PRAGMA wal_checkpoint(TRUNCATE)")
        .fetch_one(&fixture.pool)
        .await
        .unwrap();
    assert_eq!(busy, 0);
    fixture.pool.close().await;
    for (name, table) in triggers {
        for replace in [false, true] {
            let path = root.path().join(format!("{name}-{replace}.sqlite"));
            // Copy only the verified, checkpointed reference after every pool
            // handle closes. Each mutation and owner reopen remains real and
            // isolated, without repeating all migration DDL for every trigger.
            std::fs::copy(&fixture_path, &path).unwrap();
            std::fs::File::options()
                .write(true)
                .open(&path)
                .unwrap()
                .sync_all()
                .unwrap();
            let store = AuthBusAuthorityStore::open(&path).await.unwrap();
            // These identifiers come from the freshly migrated reference.
            // Quote and escape them before forming identifier-only DDL; no
            // data or untrusted SQL fragments are interpolated.
            let quoted_name = format!("\"{}\"", name.replace('"', "\"\""));
            let quoted_table = format!("\"{}\"", table.replace('"', "\"\""));
            let mut mutation = store.pool.begin().await.unwrap();
            sqlx::query(sqlx::AssertSqlSafe(format!("DROP TRIGGER {quoted_name}")))
                .execute(&mut *mutation)
                .await
                .unwrap();
            let remaining: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'trigger' AND name = ?",
            )
            .bind(&name)
            .fetch_one(&mut *mutation)
            .await
            .unwrap();
            assert_eq!(remaining, 0, "trigger {name} remained after DROP");
            if replace {
                sqlx::query(sqlx::AssertSqlSafe(format!(
                    "CREATE TRIGGER {quoted_name} AFTER UPDATE ON {quoted_table} BEGIN SELECT 1; END"
                )))
                .execute(&mut *mutation)
                .await
                .unwrap();
            }
            let remaining: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'trigger' AND name = ?",
            )
            .bind(&name)
            .fetch_one(&mut *mutation)
            .await
            .unwrap();
            assert_eq!(remaining, i64::from(replace));
            mutation.commit().await.unwrap();
            let check: String = sqlx::query_scalar("PRAGMA quick_check")
                .fetch_one(&store.pool)
                .await
                .unwrap();
            assert_eq!(check, "ok");
            store.pool.close().await;
            assert!(
                matches!(
                    AuthBusAuthorityStore::open(&path).await,
                    Err(AuthBusAuthorityError::CorruptState(_))
                ),
                "trigger {name}, replacement {replace}"
            );
        }
    }
}

#[tokio::test]
async fn missing_tables_and_unrecognized_schema_objects_fail_closed() {
    for statement in [
        "DROP TABLE authbus_recovery_state",
        "CREATE TABLE competing_authority (id INTEGER PRIMARY KEY)",
        "CREATE INDEX unreviewed_policy_index ON authbus_policy (principal)",
    ] {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("authbus.sqlite");
        let store = AuthBusAuthorityStore::open(&path).await.unwrap();
        sqlx::query(statement).execute(&store.pool).await.unwrap();
        store.pool.close().await;
        assert!(
            matches!(
                AuthBusAuthorityStore::open(&path).await,
                Err(AuthBusAuthorityError::CorruptState(_))
            ),
            "schema mutation {statement}"
        );
    }
}

#[tokio::test]
async fn main_v4_issuer_history_and_migration_checksums_survive_upgrade() {
    let root = tempfile::tempdir().expect("fixture directory");
    let path = root.path().join("legacy.sqlite");
    let old = open_durable_pool(&path).await.expect("v4 store");
    let mut v4 = sqlx::migrate!("./migrations");
    v4.migrations
        .to_mut()
        .retain(|migration| migration.version <= 4);
    v4.run(&old).await.expect("apply only authoritative v4");
    sqlx::query(
        "INSERT INTO authbus_issuer_registry
         VALUES ('issuer:legacy', 'message', x'0000000000000001', zeroblob(32),
                 'revoked', x'0000000000000002')",
    )
    .execute(&old)
    .await
    .expect("v4 tombstone");
    let checksum_query = "SELECT version, checksum FROM _sqlx_migrations
                          WHERE version <= 4 ORDER BY version";
    let before = sqlx::query_as::<_, (i64, Vec<u8>)>(checksum_query)
        .fetch_all(&old)
        .await
        .expect("v4 checksums");
    assert_eq!(before.len(), 4);
    old.close().await;

    let upgraded = AuthBusAuthorityStore::open(&path)
        .await
        .expect("normal v5 owner");
    upgraded.pool.close().await;
    let checked = open_durable_pool(&path).await.expect("v5 store");
    let after = sqlx::query_as::<_, (i64, Vec<u8>)>(checksum_query)
        .fetch_all(&checked)
        .await
        .expect("retained checksums");
    assert_eq!(before, after);
    let (state,): (String,) = sqlx::query_as(
        "SELECT state FROM authbus_issuer_registry WHERE issuer_id = 'issuer:legacy'",
    )
    .fetch_one(&checked)
    .await
    .expect("retained issuer tombstone");
    assert_eq!(state, "revoked");
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM _sqlx_migrations WHERE version <= 5")
        .fetch_one(&checked)
        .await
        .expect("v5 applied");
    assert_eq!(count, 5);
    let all_versions: Vec<i64> =
        sqlx::query_scalar("SELECT version FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&checked)
            .await
            .expect("full current migration ledger");
    assert_eq!(all_versions, vec![1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
}
