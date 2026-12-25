//! Coexistence of the complete execution envelope with Current AuthBus migrations.

use sqlx::SqlitePool;
use tempfile::TempDir;

use crate::EvidenceError;
use crate::ExecutionEffectEntryDeniedV1;
use crate::HeptaEvidenceStore;

use super::PAYLOAD;
use super::config;
use super::intent;

type MigrationLedgerEntry = (i64, String, bool, Vec<u8>);
type TimeFloorSchemaEntry = (String, String, String, Option<String>);

async fn migration_ledger(pool: &SqlitePool) -> Vec<MigrationLedgerEntry> {
    sqlx::query_as(
        "SELECT version, description, success, checksum
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("complete migration ledger")
}

async fn time_floor(pool: &SqlitePool) -> (i64, i64) {
    sqlx::query_as("SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1")
        .fetch_one(pool)
        .await
        .expect("Current owner time floor")
}

async fn time_floor_schema(pool: &SqlitePool) -> Vec<TimeFloorSchemaEntry> {
    sqlx::query_as(
        "SELECT name, type, tbl_name, sql FROM sqlite_schema
         WHERE tbl_name = 'authbus_time_floor' ORDER BY name",
    )
    .fetch_all(pool)
    .await
    .expect("Current time-floor schema")
}

#[tokio::test]
async fn current_time_floor_lineage_requires_explicit_execution_upgrade_without_rewriting_history()
{
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let database_path = sqlite
        .home()
        .join(crate::recovery_frontier::EVIDENCE_DATABASE_LINEAGE);
    let old_pool = sqlite
        .open_durable_evidence_pool(&database_path)
        .await
        .expect("create Current evidence lineage");
    let mut current = sqlx::migrate!("./migrations");
    let mut migrations = current.migrations.into_owned();
    migrations.retain(|migration| migration.version != 16);
    assert_eq!(
        migrations
            .iter()
            .map(|migration| migration.version)
            .collect::<Vec<_>>(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 19],
        "the fixture is exactly the original Current migration lineage"
    );
    current.migrations = migrations.into();
    current
        .run(&old_pool)
        .await
        .expect("install Current migrations");
    sqlx::query(
        "UPDATE authbus_time_floor
         SET observed_at_ms = 1234, revision = revision + 1 WHERE singleton = 1",
    )
    .execute(&old_pool)
    .await
    .expect("retain a genuine monotonic owner observation");
    let before_ledger = migration_ledger(&old_pool).await;
    let before_floor = time_floor(&old_pool).await;
    let before_schema = time_floor_schema(&old_pool).await;
    assert_eq!(before_floor, (1234, 2));

    assert!(matches!(
        HeptaEvidenceStore::open_existing_read_only(&sqlite).await,
        Err(EvidenceError::Corrupt(_))
    ));
    assert_eq!(migration_ledger(&old_pool).await, before_ledger);
    assert_eq!(time_floor(&old_pool).await, before_floor);
    assert_eq!(time_floor_schema(&old_pool).await, before_schema);
    let envelope_tables: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema
         WHERE type = 'table' AND name = 'execution_prepared_envelopes'",
    )
    .fetch_one(&old_pool)
    .await
    .expect("inspect the denied read-only open");
    assert_eq!(
        envelope_tables, 0,
        "read-only open must not apply migration 16"
    );
    old_pool.close().await;

    let upgraded = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("original writer adds the missing execution migration");
    let after_ledger = migration_ledger(&upgraded.pool).await;
    assert_eq!(after_ledger.len(), before_ledger.len() + 1);
    assert_eq!(
        after_ledger
            .iter()
            .filter(|entry| entry.0 != 16)
            .cloned()
            .collect::<Vec<_>>(),
        before_ledger,
        "all Current descriptions, success bits and checksums remain exact"
    );
    let full = sqlx::migrate!("./migrations");
    let execution = full
        .iter()
        .find(|migration| migration.version == 16)
        .expect("original execution migration");
    let added = after_ledger
        .iter()
        .find(|entry| entry.0 == 16)
        .expect("the added migration is recorded");
    assert_eq!(added.1.as_str(), execution.description.as_ref());
    assert!(added.2);
    assert_eq!(added.3.as_slice(), execution.checksum.as_ref());
    assert_eq!(time_floor(&upgraded.pool).await, before_floor);
    assert_eq!(time_floor_schema(&upgraded.pool).await, before_schema);
    assert!(
        sqlx::query(
            "UPDATE authbus_time_floor
         SET observed_at_ms = 1233, revision = revision + 1 WHERE singleton = 1",
        )
        .execute(&upgraded.pool)
        .await
        .is_err(),
        "the existing monotonicity trigger remains enforced"
    );
    assert!(
        sqlx::query("DELETE FROM authbus_time_floor")
            .execute(&upgraded.pool)
            .await
            .is_err(),
        "the existing owner floor cannot be deleted"
    );

    let source = intent();
    let prepared = upgraded
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("prepare the complete original in the existing owner");
    assert_eq!(
        upgraded
            .audit_execution_effect_entry_denied_v1(&source, PAYLOAD)
            .await
            .expect("preparation is not a grant")
            .denied,
        ExecutionEffectEntryDeniedV1::IndependentFinalUseAndPhysicalOwnerUnavailable
    );
    upgraded.close().await;
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("fully migrated read-only recovery");
    let recovered = reader
        .recover_execution_preparation_by_key_v1(&prepared.readback.provider_effect_key)
        .await
        .expect("recover original")
        .expect("complete original exists");
    assert_eq!(recovered.intent, source);
    assert_eq!(recovered.readback, prepared.readback);
    assert_eq!(time_floor(&reader.pool).await, before_floor);
    assert_eq!(time_floor_schema(&reader.pool).await, before_schema);
    reader.close().await;
}
