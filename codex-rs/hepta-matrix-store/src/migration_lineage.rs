//! Reconcile the independently published index migration without changing SQL.

use super::*;

pub(super) async fn migrate_owner(
    pool: &SqlitePool,
    owner: &AgentId,
) -> Result<(), MatrixDurableError> {
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(unavailable)?;
    let has_meta: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'matrix_meta'",
    )
    .fetch_one(&mut *transaction)
    .await
    .map_err(unavailable)?;
    if has_meta == 0 {
        let objects: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM main.sqlite_schema")
            .fetch_one(&mut *transaction)
            .await
            .map_err(unavailable)?;
        if objects != 0 {
            return Err(MatrixDurableError::Corrupt);
        }
    } else {
        let rows = sqlx::query(
            "SELECT singleton, schema_version, owner_agent_id FROM matrix_meta LIMIT 2",
        )
        .fetch_all(&mut *transaction)
        .await
        .map_err(|_| MatrixDurableError::Corrupt)?;
        if rows.len() != 1 {
            return Err(MatrixDurableError::Corrupt);
        }
        let row = &rows[0];
        let singleton: i64 = row
            .try_get("singleton")
            .map_err(|_| MatrixDurableError::Corrupt)?;
        let schema: i64 = row
            .try_get("schema_version")
            .map_err(|_| MatrixDurableError::Corrupt)?;
        let stored_owner: String = row
            .try_get("owner_agent_id")
            .map_err(|_| MatrixDurableError::Corrupt)?;
        if singleton != 1
            || schema != i64::from(MATRIX_SCHEMA_VERSION)
            || AgentId::parse(&stored_owner).is_err()
        {
            return Err(MatrixDurableError::Corrupt);
        }
        if stored_owner != owner.as_str() {
            return Err(MatrixDurableError::AccessDenied);
        }
    }
    reconcile_history(&mut transaction).await?;
    MIGRATOR
        .run_direct(None, &mut *transaction, false)
        .await
        .map_err(unavailable)?;
    sqlx::query(
        "INSERT INTO matrix_meta (singleton, schema_version, owner_agent_id)
         VALUES (1, ?, ?) ON CONFLICT(singleton) DO NOTHING",
    )
    .bind(i64::from(MATRIX_SCHEMA_VERSION))
    .bind(owner.as_str())
    .execute(&mut *transaction)
    .await
    .map_err(unavailable)?;
    transaction.commit().await.map_err(unavailable)
}

async fn reconcile_history(
    connection: &mut sqlx::SqliteConnection,
) -> Result<(), MatrixDurableError> {
    let exists: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if exists == 0 {
        return Ok(());
    }
    let maximum = MIGRATOR.iter().count();
    let rows = sqlx::query(
        "SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version LIMIT ?",
    )
    .bind(i64::try_from(maximum + 1).map_err(|_| MatrixDurableError::Corrupt)?)
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    if rows.len() > maximum {
        return Err(MatrixDurableError::Corrupt);
    }
    let relocated = MIGRATOR
        .iter()
        .find(|entry| entry.version == 20)
        .ok_or(MatrixDurableError::Corrupt)?;
    let mut legacy_checksum = None;
    for row in &rows {
        let version: i64 = row.try_get("version").map_err(unavailable)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        let success: bool = row.try_get("success").map_err(unavailable)?;
        if !success {
            return Err(MatrixDurableError::Corrupt);
        }
        if MIGRATOR
            .iter()
            .any(|entry| entry.version == version && entry.checksum.as_ref() == checksum.as_slice())
        {
            continue;
        }
        if version != 17 || relocated.checksum.as_ref() != checksum.as_slice() {
            return Err(MatrixDurableError::Corrupt);
        }
        legacy_checksum = Some(checksum);
    }
    let Some(checksum) = legacy_checksum else {
        return Ok(());
    };
    // The original branch applied every canonical migration through 16, then
    // only its own index migration at 17. Mixed, truncated or future histories
    // are not assigned this lineage.
    let preceding = MIGRATOR
        .iter()
        .filter(|entry| entry.version < 17)
        .collect::<Vec<_>>();
    if rows.len() != preceding.len() + 1
        || rows.iter().any(|row| row.get::<i64, _>("version") > 17)
        || preceding.iter().any(|entry| {
            !rows.iter().any(|row| {
                row.get::<i64, _>("version") == entry.version
                    && row.get::<Vec<u8>, _>("checksum").as_slice() == entry.checksum.as_ref()
            })
        })
    {
        return Err(MatrixDurableError::Corrupt);
    }
    let updated = sqlx::query(
        "UPDATE _sqlx_migrations SET version = 20
         WHERE version = 17 AND checksum = ? AND success = 1",
    )
    .bind(checksum)
    .execute(&mut *connection)
    .await
    .map_err(unavailable)?;
    if updated.rows_affected() != 1 {
        return Err(MatrixDurableError::Corrupt);
    }
    Ok(())
}

#[cfg(test)]
#[path = "migration_lineage_tests.rs"]
mod tests;
