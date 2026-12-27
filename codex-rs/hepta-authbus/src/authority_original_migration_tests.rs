use super::*;
use crate::AuthBusAuthorityStore;
use pretty_assertions::assert_eq;

async fn original_pool(path: &std::path::Path) -> SqlitePool {
    let pool = crate::sqlite::open_durable_pool(path).await.unwrap();
    ORIGINAL_MIGRATOR.run_to(/*target*/ 5, &pool).await.unwrap();
    pool
}

async fn migration_rows(pool: &SqlitePool) -> Vec<MigrationRow> {
    sqlx::query_as(MIGRATION_ROWS)
        .fetch_all(pool)
        .await
        .unwrap()
}

#[tokio::test]
async fn original_tombstone_history_preserves_all_six_columns_data_and_cold_reopen() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("original-five.sqlite");
    let pool = original_pool(&path).await;
    let old_rows = migration_rows(&pool).await;
    assert_eq!(
        old_rows.iter().map(|row| row.0).collect::<Vec<_>>(),
        [1, 2, 3, 4, 5]
    );
    let key = ed25519_dalek::SigningKey::from_bytes(&[98; 32]);
    let epoch = 1_u64.to_be_bytes();
    let revision = 7_u64.to_be_bytes();
    sqlx::query(
        "INSERT INTO authbus_issuer_registry
         (issuer_id, purpose, key_epoch, public_key, state, revision)
         VALUES ('issuer:original', 'settlement', ?, ?, 'revoked', ?)",
    )
    .bind(epoch.as_slice())
    .bind(key.verifying_key().to_bytes().as_slice())
    .bind(revision.as_slice())
    .execute(&pool)
    .await
    .unwrap();
    let issuer_query = "SELECT issuer_id, purpose, key_epoch, public_key, state, revision
                        FROM authbus_issuer_registry ORDER BY issuer_id, purpose, key_epoch";
    type IssuerRow = (String, String, Vec<u8>, Vec<u8>, String, Vec<u8>);
    let old_issuers: Vec<IssuerRow> = sqlx::query_as(issuer_query).fetch_all(&pool).await.unwrap();
    sqlx::query(
        "INSERT INTO authbus_policy
         (policy_id, principal, action, scope_digest, effect, revision,
          not_before_ms, expires_at_ms, revoked)
         VALUES ('policy:original', 'principal:original', 'action:original',
                 ?, 'allow', ?, ?, ?, 0)",
    )
    .bind([81_u8; 32].as_slice())
    .bind(1_u64.to_be_bytes().as_slice())
    .bind(1_000_u64.to_be_bytes().as_slice())
    .bind(10_000_u64.to_be_bytes().as_slice())
    .execute(&pool)
    .await
    .unwrap();
    sqlx::query(
        "INSERT INTO authbus_policy_history
         SELECT policy_id, principal, action, scope_digest, effect, revision,
                not_before_ms, expires_at_ms, revoked FROM authbus_policy",
    )
    .execute(&pool)
    .await
    .unwrap();
    let history_query = "SELECT policy_id, principal, action, scope_digest, effect, revision,
                                not_before_ms, expires_at_ms, revoked
                         FROM authbus_policy_history ORDER BY policy_id, revision";
    type PolicyRow = (
        String,
        String,
        String,
        Vec<u8>,
        String,
        Vec<u8>,
        Vec<u8>,
        Vec<u8>,
        i64,
    );
    let old_history: Vec<PolicyRow> = sqlx::query_as(history_query)
        .fetch_all(&pool)
        .await
        .unwrap();
    let time = (1_200_u64.to_be_bytes(), 9_u64.to_be_bytes(), [82_u8; 32]);
    sqlx::query(
        "INSERT INTO authbus_trusted_time
         (singleton, wall_time_ms, source_revision, source_digest) VALUES (1, ?, ?, ?)",
    )
    .bind(time.0.as_slice())
    .bind(time.1.as_slice())
    .bind(time.2.as_slice())
    .execute(&pool)
    .await
    .unwrap();
    pool.close().await;

    let mut upgraded_rows = None;
    for _ in 0..2 {
        let store = AuthBusAuthorityStore::open(&path).await.unwrap();
        let rows = migration_rows(&store.pool).await;
        assert_eq!(rows.get(..old_rows.len()), Some(old_rows.as_slice()));
        assert_eq!(
            rows.iter().map(|row| row.0).collect::<Vec<_>>(),
            (1..=11).collect::<Vec<_>>()
        );
        if let Some(expected) = &upgraded_rows {
            assert_eq!(&rows, expected);
        } else {
            upgraded_rows = Some(rows);
        }
        let issuers: Vec<IssuerRow> = sqlx::query_as(issuer_query)
            .fetch_all(&store.pool)
            .await
            .unwrap();
        assert_eq!(issuers, old_issuers);
        let history: Vec<PolicyRow> = sqlx::query_as(history_query)
            .fetch_all(&store.pool)
            .await
            .unwrap();
        assert_eq!(history, old_history);
        let actual_time: (Vec<u8>, Vec<u8>, Vec<u8>, Option<Vec<u8>>) = sqlx::query_as(
            "SELECT wall_time_ms, source_revision, source_digest, valid_until_ms
             FROM authbus_trusted_time WHERE singleton = 1",
        )
        .fetch_one(&store.pool)
        .await
        .unwrap();
        assert_eq!(
            actual_time,
            (time.0.to_vec(), time.1.to_vec(), time.2.to_vec(), None)
        );
        let algorithm: i64 = sqlx::query_scalar(
            "SELECT auth_version FROM authbus_crypto_profile WHERE singleton = 1",
        )
        .fetch_one(&store.pool)
        .await
        .unwrap();
        assert_eq!(algorithm, 1);
        for statement in [
            "UPDATE authbus_policy_history SET principal = 'principal:changed'",
            "DELETE FROM authbus_policy_history",
            "DELETE FROM authbus_issuer_registry",
            "DELETE FROM authbus_trusted_time",
        ] {
            assert!(sqlx::query(statement).execute(&store.pool).await.is_err());
        }
        assert_eq!(
            migration_rows(&store.pool).await,
            upgraded_rows.clone().unwrap()
        );
        store.pool.close().await;
    }
}

#[tokio::test]
async fn original_history_rejects_physical_schema_drift_before_any_upgrade() {
    for statement in [
        "DROP TRIGGER authbus_issuer_delete_forbidden",
        "CREATE TABLE competing_authority (id INTEGER PRIMARY KEY)",
    ] {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("wrong-schema.sqlite");
        let pool = original_pool(&path).await;
        sqlx::query(statement).execute(&pool).await.unwrap();
        let before = migration_rows(&pool).await;
        pool.close().await;
        assert!(matches!(
            AuthBusAuthorityStore::open(&path).await,
            Err(AuthBusAuthorityError::CorruptState(_))
        ));
        let pool = crate::sqlite::open_durable_pool(&path).await.unwrap();
        assert_eq!(migration_rows(&pool).await, before);
        let has_crypto_profile: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM sqlite_schema WHERE name = 'authbus_crypto_profile')",
        )
        .fetch_one(&pool)
        .await
        .unwrap();
        assert!(!has_crypto_profile);
        pool.close().await;
    }
}

#[tokio::test]
async fn original_history_rejects_partial_foreign_dirty_and_changed_prefixes() {
    for case in [
        "partial-six",
        "foreign-version",
        "dirty",
        "checksum",
        "description",
    ] {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("wrong-history.sqlite");
        let pool = original_pool(&path).await;
        match case {
            "partial-six" => {
                // This is an actual SQLx-applied intermediate history, not a
                // fabricated successful migration row.
                ORIGINAL_MIGRATOR.run_to(/*target*/ 6, &pool).await.unwrap();
            }
            "foreign-version" => {
                let mut foreign: Vec<_> = ORIGINAL_MIGRATOR
                    .iter()
                    .filter(|migration| migration.version <= 5)
                    .cloned()
                    .collect();
                foreign.push(Migration::new(
                    /*version*/ 12,
                    Cow::Borrowed("foreign authority"),
                    MigrationType::Simple,
                    "CREATE TABLE foreign_authority (id INTEGER PRIMARY KEY);".into_sql_str(),
                    /*no_tx*/ false,
                ));
                Migrator::with_migrations(foreign).run(&pool).await.unwrap();
            }
            "dirty" => {
                sqlx::query("UPDATE _sqlx_migrations SET success = 0 WHERE version = 4")
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            "checksum" => {
                sqlx::query(
                    "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 3",
                )
                .execute(&pool)
                .await
                .unwrap();
            }
            "description" => {
                sqlx::query(
                    "UPDATE _sqlx_migrations SET description = 'foreign issuer' WHERE version = 3",
                )
                .execute(&pool)
                .await
                .unwrap();
            }
            _ => unreachable!(),
        }
        let before = migration_rows(&pool).await;
        pool.close().await;
        assert!(
            matches!(
                AuthBusAuthorityStore::open(&path).await,
                Err(AuthBusAuthorityError::CorruptState(_))
            ),
            "{case}"
        );
        let pool = crate::sqlite::open_durable_pool(&path).await.unwrap();
        assert_eq!(migration_rows(&pool).await, before, "{case}");
        pool.close().await;
    }
}

#[tokio::test]
async fn upgraded_original_history_rechecks_current_schema_and_retains_its_ledger() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("upgraded-drift.sqlite");
    original_pool(&path).await.close().await;
    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    let before = migration_rows(&store.pool).await;
    sqlx::query("DROP TRIGGER authbus_policy_history_immutable_update")
        .execute(&store.pool)
        .await
        .unwrap();
    store.pool.close().await;
    assert!(matches!(
        AuthBusAuthorityStore::open(&path).await,
        Err(AuthBusAuthorityError::CorruptState(_))
    ));
    let pool = crate::sqlite::open_durable_pool(&path).await.unwrap();
    assert_eq!(migration_rows(&pool).await, before);
    pool.close().await;
}
