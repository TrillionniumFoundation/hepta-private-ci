use pretty_assertions::assert_eq;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;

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
            if replace {
                sqlx::query(sqlx::AssertSqlSafe(format!(
                    "CREATE TRIGGER {quoted_name} AFTER UPDATE ON {quoted_table} BEGIN SELECT 1; END"
                )))
                .execute(&mut *mutation)
                .await
                .unwrap();
            }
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
async fn foreign_key_orphan_with_intact_schema_fails_closed_on_reopen() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("authbus.sqlite");
    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    let schema_query = "SELECT type, name, tbl_name, sql FROM sqlite_schema
                        WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL
                        ORDER BY type, name";
    let expected_schema = sqlx::query_as::<_, (String, String, String, String)>(schema_query)
        .fetch_all(&store.pool)
        .await
        .unwrap();
    let mut connection = store.pool.acquire().await.unwrap();
    // Model corruption written by a connection that did not enforce foreign
    // keys. Keep every compiled table, index and trigger intact.
    sqlx::query("PRAGMA foreign_keys = OFF")
        .execute(&mut *connection)
        .await
        .unwrap();
    let one = 1_u64.to_be_bytes();
    let digest = codex_hepta_types::Digest32::of_bytes(b"orphan-reservation");
    sqlx::query(
        "INSERT INTO authbus_quota_reservation
         (reservation_id, operation_id, quota_key, period_id, principal, amount,
          effect_digest, policy_id, policy_revision, policy_decision_digest,
          state, revision, expires_at_ms, created_at_ms, updated_at_ms)
         VALUES ('reservation:orphan', 'operation:orphan', 'quota:missing',
                 'period:test', 'principal:test', ?, ?, 'policy:test', ?, ?,
                 'held', ?, ?, ?, ?)",
    )
    .bind(one.as_slice())
    .bind(digest.as_array().as_slice())
    .bind(one.as_slice())
    .bind(digest.as_array().as_slice())
    .bind(one.as_slice())
    .bind(2_u64.to_be_bytes().as_slice())
    .bind(one.as_slice())
    .bind(one.as_slice())
    .execute(&mut *connection)
    .await
    .unwrap();
    sqlx::query("PRAGMA foreign_keys = ON")
        .execute(&mut *connection)
        .await
        .unwrap();
    let quick_check: String = sqlx::query_scalar("PRAGMA quick_check")
        .fetch_one(&mut *connection)
        .await
        .unwrap();
    assert_eq!(quick_check, "ok");
    let violations =
        sqlx::query_as::<_, (String, Option<i64>, String, i64)>("PRAGMA foreign_key_check")
            .fetch_all(&mut *connection)
            .await
            .unwrap();
    assert_eq!(
        violations,
        vec![(
            "authbus_quota_reservation".to_owned(),
            None,
            "authbus_quota_registry".to_owned(),
            0,
        )]
    );
    let actual_schema = sqlx::query_as::<_, (String, String, String, String)>(schema_query)
        .fetch_all(&mut *connection)
        .await
        .unwrap();
    assert_eq!(actual_schema, expected_schema);
    drop(connection);
    store.pool.close().await;

    assert!(matches!(
        AuthBusAuthorityStore::open(&path).await,
        Err(AuthBusAuthorityError::CorruptState(
            "authority foreign key check failed after migration"
        ))
    ));
}

#[tokio::test]
async fn post_migration_verifier_rejects_corrupt_data_with_intact_schema() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("authbus.sqlite");
    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    let mut connection = store.pool.acquire().await.unwrap();
    // Inject invalid data after the normal pre-migration check has succeeded.
    // No schema object or migration record is changed by this corruption.
    sqlx::query("PRAGMA ignore_check_constraints = ON")
        .execute(&mut *connection)
        .await
        .unwrap();
    let one = 1_u64.to_be_bytes();
    let zero = 0_u64.to_be_bytes();
    let scope = codex_hepta_types::Digest32::of_bytes(b"corrupt-quota");
    sqlx::query(
        "INSERT INTO authbus_quota_registry
         (quota_key, principal, scope_digest, unit, period_id, limit_amount,
          available, reserved, consumed, revision)
         VALUES ('quota:corrupt', 'principal:test', ?, 'unit:request',
                 'period:test', ?, x'01', ?, ?, ?)",
    )
    .bind(scope.as_array().as_slice())
    .bind(one.as_slice())
    .bind(zero.as_slice())
    .bind(zero.as_slice())
    .bind(one.as_slice())
    .execute(&mut *connection)
    .await
    .unwrap();
    sqlx::query("PRAGMA ignore_check_constraints = OFF")
        .execute(&mut *connection)
        .await
        .unwrap();
    drop(connection);

    let result = super::verify_schema(&store.pool, &sqlx::migrate!("./migrations")).await;
    store.pool.close().await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::CorruptState(
            "authority quick_check failed after migration"
        ))
    ));
}
