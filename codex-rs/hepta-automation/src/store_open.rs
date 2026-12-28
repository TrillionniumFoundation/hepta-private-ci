//! Qualify the existing logical owner before its schema is changed.

use codex_hepta_contracts::AgentId;
use sqlx::Row;

use crate::AUTOMATION_SCHEMA_VERSION;
use crate::AutomationError;

use super::MIGRATOR;
use super::reconcile_legacy_migration_ids_tx;
use super::unavailable;

/// Fence logical owner qualification and schema changes on one connection.
/// The existing pool has already opened/configured SQLite. This is not a
/// side-effect-free filesystem preflight or a descriptor-bound writer admission.
pub(super) async fn migrate_owner(
    pool: &sqlx::SqlitePool,
    owner_agent_id: &AgentId,
) -> Result<(), AutomationError> {
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(unavailable)?;
    let has_meta: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'automation_meta'",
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
            return Err(AutomationError::Corrupt);
        }
    } else {
        let rows = sqlx::query(
            "SELECT singleton, schema_version, owner_agent_id FROM automation_meta LIMIT 2",
        )
        .fetch_all(&mut *transaction)
        .await
        .map_err(|_| AutomationError::Corrupt)?;
        if rows.len() != 1 {
            return Err(AutomationError::Corrupt);
        }
        let row = &rows[0];
        let singleton: i64 = row
            .try_get("singleton")
            .map_err(|_| AutomationError::Corrupt)?;
        let schema: i64 = row
            .try_get("schema_version")
            .map_err(|_| AutomationError::Corrupt)?;
        let owner: String = row
            .try_get("owner_agent_id")
            .map_err(|_| AutomationError::Corrupt)?;
        if singleton != 1
            || schema <= 0
            || schema > i64::from(AUTOMATION_SCHEMA_VERSION)
            || AgentId::parse(&owner).is_err()
        {
            return Err(AutomationError::Corrupt);
        }
        if owner != owner_agent_id.as_str() {
            return Err(AutomationError::AccessDenied);
        }
        // An owned schema must retain its original migration journal. Do not
        // adopt metadata-only imports as a fresh database.
        let has_journal: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema
                           WHERE type = 'table' AND name = '_sqlx_migrations')",
        )
        .fetch_one(&mut *transaction)
        .await
        .map_err(unavailable)?;
        if !has_journal {
            return Err(AutomationError::Corrupt);
        }
        let has_applied_migration: bool =
            sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM _sqlx_migrations)")
                .fetch_one(&mut *transaction)
                .await
                .map_err(|_| AutomationError::Corrupt)?;
        if !has_applied_migration {
            return Err(AutomationError::Corrupt);
        }
    }
    let has_tasks: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema
                       WHERE type = 'table' AND name = 'automation_tasks')",
    )
    .fetch_one(&mut *transaction)
    .await
    .map_err(unavailable)?;
    if has_tasks
        && sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM automation_tasks WHERE owner_agent_id IS NOT ?)",
        )
        .bind(owner_agent_id.as_str())
        .fetch_one(&mut *transaction)
        .await
        .map_err(unavailable)?
    {
        return Err(AutomationError::AccessDenied);
    }
    reconcile_legacy_migration_ids_tx(&mut transaction).await?;
    MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .map_err(unavailable)?;
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id)
         VALUES (1, ?, ?) ON CONFLICT(singleton) DO NOTHING",
    )
    .bind(i64::from(AUTOMATION_SCHEMA_VERSION))
    .bind(owner_agent_id.as_str())
    .execute(&mut *transaction)
    .await
    .map_err(unavailable)?;
    transaction.commit().await.map_err(unavailable)
}
