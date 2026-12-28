//! Qualify the existing logical owner before its schema is changed.

use codex_hepta_contracts::AgentId;
use sqlx::Row;

use crate::AUTOMATION_SCHEMA_VERSION;
use crate::AutomationError;

use super::lineage;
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
    validate_owner_metadata_before_migration(&mut transaction, owner_agent_id).await?;
    let migrator = lineage::reconcile(&mut transaction).await?;
    migrator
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

/// Read owner metadata and existing task ownership before remapping or migrating.
/// The caller retains the same immediate transaction through migration commit.
pub(super) async fn validate_owner_metadata_before_migration(
    connection: &mut sqlx::SqliteConnection,
    owner_agent_id: &AgentId,
) -> Result<(), AutomationError> {
    let has_meta: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'automation_meta'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if has_meta == 0 {
        let objects: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM main.sqlite_schema")
            .fetch_one(&mut *connection)
            .await
            .map_err(unavailable)?;
        if objects != 0 {
            return Err(AutomationError::Corrupt);
        }
    } else {
        let rows = sqlx::query(
            "SELECT singleton, schema_version, owner_agent_id,
                    (typeof(singleton) = 'integer'
                     AND typeof(schema_version) = 'integer'
                     AND typeof(owner_agent_id) = 'text') AS valid_types
             FROM automation_meta LIMIT 2",
        )
        .fetch_all(&mut *connection)
        .await
        .map_err(|_| AutomationError::Corrupt)?;
        if rows.len() != 1 {
            return Err(AutomationError::Corrupt);
        }
        let row = &rows[0];
        if !row
            .try_get::<bool, _>("valid_types")
            .map_err(|_| AutomationError::Corrupt)?
        {
            return Err(AutomationError::Corrupt);
        }
        let singleton: i64 = row
            .try_get("singleton")
            .map_err(|_| AutomationError::Corrupt)?;
        let schema: i64 = row
            .try_get("schema_version")
            .map_err(|_| AutomationError::Corrupt)?;
        let owner: String = row
            .try_get("owner_agent_id")
            .map_err(|_| AutomationError::Corrupt)?;
        // Relocated migrations 17/18 emitted legacy metadata versions 4/5.
        // Relocated circuit/native/listing migrations can emit metadata 20.
        // Exact retained current SQL also emits 24/26/28; lineage::reconcile
        // requires their real successful SQL identities before accepting them.
        if singleton != 1
            || !matches!(
                schema,
                1..=16 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 30 | 31 | 33 | 39
            )
            || AgentId::parse(&owner).is_err()
        {
            return Err(AutomationError::Corrupt);
        }
        if owner != owner_agent_id.as_str() {
            return Err(AutomationError::AccessDenied);
        }
    }
    // Matching metadata cannot authorize task rows owned by another agent.
    // The caller retains this same immediate transaction through migration.
    let has_tasks: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema WHERE type = 'table' AND name = 'automation_tasks')",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if has_tasks
        && sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM automation_tasks WHERE owner_agent_id IS NOT ?)",
        )
        .bind(owner_agent_id.as_str())
        .fetch_one(&mut *connection)
        .await
        .map_err(unavailable)?
    {
        return Err(AutomationError::AccessDenied);
    }
    Ok(())
}
