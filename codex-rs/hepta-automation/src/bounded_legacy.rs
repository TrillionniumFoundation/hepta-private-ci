//! Recognize the exact bounded-Circuit lineage without rewriting its history.
//!
//! Cuts 20..=22 are imported under one writer transaction. The raw recovery
//! cut 23 is deliberately refused: a separate stopped-writer, clean-database
//! publication protocol must own that transition.

use std::path::Path;

use codex_hepta_contracts::AgentId;
use sha2::Digest;
use sha2::Sha384;
use sqlx::Connection;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::Transaction;
use sqlx::migrate::Migrator;
use sqlx::sqlite::SqliteConnectOptions;

use crate::AutomationError;
use crate::bounded_legacy_archive;
use crate::bounded_legacy_common;
use crate::bounded_legacy_schema;
use crate::bounded_legacy_verify;

pub(crate) const HISTORICAL_SQL: [(&str, &str); 4] = [
    (
        "bounded circuit",
        include_str!("../legacy-migrations/0020_bounded_circuit.sql"),
    ),
    (
        "circuit learning outbox",
        include_str!("../legacy-migrations/0021_circuit_learning_outbox.sql"),
    ),
    (
        "circuit learning retirement",
        include_str!("../legacy-migrations/0022_circuit_learning_retirement.sql"),
    ),
    (
        "effect dispatch recovery material",
        include_str!("../legacy-migrations/0023_effect_dispatch_recovery_material.sql"),
    ),
];

pub(crate) fn unavailable(_: sqlx::Error) -> AutomationError {
    AutomationError::Unavailable
}

pub(crate) fn checksum(sql: &str) -> Vec<u8> {
    Sha384::digest(sql.as_bytes()).to_vec()
}

/// Check the live database, including its WAL, before opening the durable pool.
/// This never uses immutable mode, changes journal mode, or reads payload bytes.
/// SQLite may maintain its WAL shared-memory index; this is not an erasure or
/// byte-for-byte custody receipt for a historical database.
pub(crate) async fn reject_raw_recovery_file(path: &Path) -> Result<(), AutomationError> {
    match std::fs::symlink_metadata(path) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(_) => return Err(AutomationError::Unavailable),
        Ok(metadata) if metadata.file_type().is_dir() => {
            // An occupied database path is a storage outage. Refuse to open it
            // while preserving Agentd's typed automation-isolation policy.
            return Err(AutomationError::Unavailable);
        }
        Ok(metadata) if !metadata.file_type().is_file() => {
            return Err(AutomationError::AccessDenied);
        }
        Ok(_) => {}
    }
    let options = SqliteConnectOptions::new()
        .filename(path)
        .read_only(true)
        .create_if_missing(false);
    let mut connection = SqliteConnection::connect_with(&options)
        .await
        .map_err(unavailable)?;
    let result = reject_raw_recovery(&mut connection).await;
    connection.close().await.map_err(unavailable)?;
    result
}

async fn reject_raw_recovery(connection: &mut SqliteConnection) -> Result<(), AutomationError> {
    let raw_column: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM pragma_table_xinfo('taskflow_effect_dispatch_attempts')
         WHERE name = 'wire_payload'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if raw_column != 0 {
        return Err(AutomationError::LegacyRecoveryMigrationRequired);
    }
    let ledger: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM sqlite_schema WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if ledger != 0 {
        let raw_version: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM _sqlx_migrations WHERE version = 23 AND checksum = ?",
        )
        .bind(checksum(HISTORICAL_SQL[3].1))
        .fetch_one(&mut *connection)
        .await
        .map_err(unavailable)?;
        if raw_version != 0 {
            return Err(AutomationError::LegacyRecoveryMigrationRequired);
        }
    }
    Ok(())
}

pub(crate) async fn import_if_legacy(
    pool: &SqlitePool,
    owner: &AgentId,
    migrator: &Migrator,
) -> Result<(), AutomationError> {
    let mut tx = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(unavailable)?;
    let result = import_locked(pool, &mut tx, owner, migrator).await;
    match result {
        Ok(()) => tx.commit().await.map_err(unavailable),
        Err(error) => {
            tx.rollback().await.map_err(unavailable)?;
            Err(error)
        }
    }
}

async fn import_locked(
    pool: &SqlitePool,
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    migrator: &Migrator,
) -> Result<(), AutomationError> {
    // Recheck after reserving the writer. A legacy writer may have advanced
    // between the read-only preflight and this transaction.
    reject_raw_recovery(&mut **tx).await?;
    let Some(cut) = classify(tx, owner, migrator).await? else {
        return Ok(());
    };
    bounded_legacy_schema::verify_legacy(tx, migrator, cut).await?;
    // No schema or row has changed yet. The writer reservation keeps these
    // existing read-only verifiers on the same committed source state.
    bounded_legacy_common::verify(pool, owner).await?;
    bounded_legacy_archive::preserve_and_stage(tx, owner, cut).await?;
    bounded_legacy_archive::apply_canonical(tx, migrator).await?;
    bounded_legacy_archive::copy_and_compare(tx, cut).await?;
    bounded_legacy_verify::verify(tx, owner).await?;
    bounded_legacy_archive::drop_staging(tx, cut).await?;
    bounded_legacy_schema::verify_canonical(tx, migrator).await?;
    bounded_legacy_schema::integrity(tx).await?;
    Ok(())
}

async fn classify(
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    migrator: &Migrator,
) -> Result<Option<i64>, AutomationError> {
    let ledger: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM sqlite_schema WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut **tx)
    .await
    .map_err(unavailable)?;
    if ledger == 0 {
        return Ok(None);
    }
    let at_twenty: Option<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 20")
            .fetch_optional(&mut **tx)
            .await
            .map_err(unavailable)?;
    if at_twenty.as_deref() != Some(checksum(HISTORICAL_SQL[0].1).as_slice()) {
        // The existing canonical/displaced-neural remapper remains responsible
        // for other lineages. No checksum or version is changed here.
        return Ok(None);
    }
    bounded_legacy_schema::verify_ledger_columns(tx).await?;
    let rows = sqlx::query(
        "SELECT version, success, checksum FROM _sqlx_migrations ORDER BY version LIMIT 24",
    )
    .fetch_all(&mut **tx)
    .await
    .map_err(unavailable)?;
    let cut = i64::try_from(rows.len()).map_err(|_| AutomationError::Corrupt)?;
    if !(20..=22).contains(&cut) {
        return Err(AutomationError::Corrupt);
    }
    for (index, row) in rows.iter().enumerate() {
        let version = i64::try_from(index + 1).map_err(|_| AutomationError::Corrupt)?;
        let actual_version: i64 = row.try_get("version").map_err(unavailable)?;
        let success: i64 = row.try_get("success").map_err(unavailable)?;
        let actual_checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        let expected = if version <= 19 {
            migrator
                .iter()
                .find(|migration| migration.version == version)
                .ok_or(AutomationError::Corrupt)?
                .checksum
                .to_vec()
        } else {
            checksum(HISTORICAL_SQL[(version - 20) as usize].1)
        };
        if actual_version != version || success != 1 || actual_checksum != expected {
            return Err(AutomationError::Corrupt);
        }
    }
    let (schema, actual_owner): (i64, String) = sqlx::query_as(
        "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton = 1",
    )
    .fetch_one(&mut **tx)
    .await
    .map_err(unavailable)?;
    if schema != 20 {
        return Err(AutomationError::Corrupt);
    }
    if actual_owner != owner.as_str() {
        return Err(AutomationError::AccessDenied);
    }
    Ok(Some(cut))
}

#[cfg(test)]
#[path = "bounded_legacy_tests.rs"]
mod tests;
