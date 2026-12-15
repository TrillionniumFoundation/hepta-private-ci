//! Exact schema recognition for the supported historical bounded lineage.
//! Reference DDL is built from the same retained SQL bytes on the same engine.
//! An unrecognized schema is rejected before any import write.

use sqlx::Connection;
use sqlx::Executor;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqliteConnection;
use sqlx::Transaction;
use sqlx::migrate::Migrator;
use sqlx::sqlite::SqliteConnectOptions;

use crate::AutomationError;
use crate::bounded_legacy::HISTORICAL_SQL;
use crate::bounded_legacy::unavailable;

type SchemaRow = (String, String, String, String);

enum ImportEvidence {
    Include,
    Exclude,
}

pub(crate) async fn verify_ledger_columns(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), AutomationError> {
    let rows = sqlx::query("PRAGMA table_xinfo(_sqlx_migrations)")
        .fetch_all(&mut **tx)
        .await
        .map_err(unavailable)?;
    let expected = [
        ("version", "BIGINT", 0, 1),
        ("description", "TEXT", 1, 0),
        ("installed_on", "TIMESTAMP", 1, 0),
        ("success", "BOOLEAN", 1, 0),
        ("checksum", "BLOB", 1, 0),
        ("execution_time", "BIGINT", 1, 0),
    ];
    if rows.len() != expected.len() {
        return Err(AutomationError::Corrupt);
    }
    for (index, (row, (name, kind, required, primary))) in rows.iter().zip(expected).enumerate() {
        let actual_name: String = row.try_get("name").map_err(unavailable)?;
        let actual_type: String = row.try_get("type").map_err(unavailable)?;
        let not_null: i64 = row.try_get("notnull").map_err(unavailable)?;
        let pk: i64 = row.try_get("pk").map_err(unavailable)?;
        let hidden: i64 = row.try_get("hidden").map_err(unavailable)?;
        let cid: i64 = row.try_get("cid").map_err(unavailable)?;
        if actual_name != name
            || actual_type != kind
            || not_null != required
            || pk != primary
            || hidden != 0
            || cid != index as i64
        {
            return Err(AutomationError::Corrupt);
        }
    }
    Ok(())
}

pub(crate) async fn verify_legacy(
    tx: &mut Transaction<'_, Sqlite>,
    migrator: &Migrator,
    cut: i64,
) -> Result<(), AutomationError> {
    let actual = schema(&mut **tx, ImportEvidence::Include).await?;
    let mut reference = reference_connection().await?;
    for migration in migrator.iter().filter(|migration| migration.version <= 19) {
        reference
            .execute(migration.sql.clone())
            .await
            .map_err(unavailable)?;
    }
    for (_, sql) in HISTORICAL_SQL.iter().take((cut - 19) as usize) {
        reference.execute(*sql).await.map_err(unavailable)?;
    }
    let expected = schema(&mut reference, ImportEvidence::Include).await?;
    reference.close().await.map_err(unavailable)?;
    if actual != expected {
        return Err(AutomationError::Corrupt);
    }
    integrity(tx).await
}

pub(crate) async fn verify_canonical(
    tx: &mut Transaction<'_, Sqlite>,
    migrator: &Migrator,
) -> Result<(), AutomationError> {
    let actual = schema(&mut **tx, ImportEvidence::Exclude).await?;
    let mut reference = reference_connection().await?;
    for migration in migrator.iter() {
        reference
            .execute(migration.sql.clone())
            .await
            .map_err(unavailable)?;
    }
    let expected = schema(&mut reference, ImportEvidence::Include).await?;
    reference.close().await.map_err(unavailable)?;
    if actual != expected {
        return Err(AutomationError::Corrupt);
    }
    let rows = sqlx::query(
        "SELECT version, success, checksum FROM _sqlx_migrations ORDER BY version LIMIT 24",
    )
    .fetch_all(&mut **tx)
    .await
    .map_err(unavailable)?;
    if rows.len() != 23 || migrator.iter().count() != 23 {
        return Err(AutomationError::Corrupt);
    }
    for (row, migration) in rows.iter().zip(migrator.iter()) {
        let version: i64 = row.try_get("version").map_err(unavailable)?;
        let success: i64 = row.try_get("success").map_err(unavailable)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        if version != migration.version || success != 1 || checksum != migration.checksum.as_ref() {
            return Err(AutomationError::Corrupt);
        }
    }
    let schema: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(&mut **tx)
            .await
            .map_err(unavailable)?;
    let neural_rows: i64 = sqlx::query_scalar(
        "SELECT (SELECT count(*) FROM circuit_v2_definitions)
              + (SELECT count(*) FROM circuit_v2_runs)
              + (SELECT count(*) FROM circuit_v2_activations)",
    )
    .fetch_one(&mut **tx)
    .await
    .map_err(unavailable)?;
    if schema != 23 || neural_rows != 0 {
        return Err(AutomationError::Corrupt);
    }
    Ok(())
}

async fn reference_connection() -> Result<SqliteConnection, AutomationError> {
    SqliteConnection::connect_with(&SqliteConnectOptions::new().in_memory(true))
        .await
        .map_err(unavailable)
}

async fn schema(
    connection: &mut SqliteConnection,
    evidence: ImportEvidence,
) -> Result<Vec<SchemaRow>, AutomationError> {
    let query = match evidence {
        ImportEvidence::Exclude => sqlx::query_as(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema
             WHERE sql IS NOT NULL AND name != '_sqlx_migrations'
               AND name NOT GLOB 'sqlite_*' AND name NOT GLOB 'bounded_legacy_*'
             ORDER BY type, name LIMIT 513",
        ),
        ImportEvidence::Include => sqlx::query_as(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema
             WHERE sql IS NOT NULL AND name != '_sqlx_migrations'
               AND name NOT GLOB 'sqlite_*'
             ORDER BY type, name LIMIT 513",
        ),
    };
    let rows: Vec<SchemaRow> = query
        .fetch_all(&mut *connection)
        .await
        .map_err(unavailable)?;
    if rows.len() > 512 || rows.iter().any(|row| row.3.len() > 65_536) {
        return Err(AutomationError::Corrupt);
    }
    Ok(rows)
}

pub(crate) async fn integrity(tx: &mut Transaction<'_, Sqlite>) -> Result<(), AutomationError> {
    let quick: Vec<String> = sqlx::query_scalar("PRAGMA quick_check(1)")
        .fetch_all(&mut **tx)
        .await
        .map_err(unavailable)?;
    let foreign_keys = sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(&mut **tx)
        .await
        .map_err(unavailable)?;
    if quick != ["ok"] || !foreign_keys.is_empty() {
        return Err(AutomationError::Corrupt);
    }
    Ok(())
}
