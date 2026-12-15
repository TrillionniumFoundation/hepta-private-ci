//! Existing common-row open checks at the historical schema-20 boundary.
//! Called only while the import transaction holds BEGIN IMMEDIATE, before DDL.
//! No bounded or neural rows are trusted here; those are checked after copy.
use crate::AutomationError;
use crate::TaskFlowError;
use crate::bounded_legacy::unavailable;
use crate::taskflow::verify_taskflow_store;
use codex_hepta_contracts::AgentId;
use sqlx::Row;
use sqlx::SqlitePool;

pub(crate) async fn verify(
    pool: &SqlitePool,
    owner_agent_id: &AgentId,
) -> Result<(), AutomationError> {
    let quick_check = sqlx::query_scalar::<_, String>("PRAGMA quick_check(1)")
        .fetch_all(pool)
        .await
        .map_err(unavailable)?;
    if quick_check != ["ok"] {
        return Err(AutomationError::Corrupt);
    }
    if !sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(pool)
        .await
        .map_err(unavailable)?
        .is_empty()
    {
        return Err(AutomationError::Corrupt);
    }
    let row = sqlx::query(
        "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton = 1",
    )
    .fetch_one(pool)
    .await
    .map_err(unavailable)?;
    let schema: i64 = row.try_get("schema_version").map_err(unavailable)?;
    let owner: String = row.try_get("owner_agent_id").map_err(unavailable)?;
    if schema != 20 {
        return Err(AutomationError::Corrupt);
    }
    if owner != owner_agent_id.as_str() {
        return Err(AutomationError::AccessDenied);
    }
    let foreign: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM automation_tasks WHERE owner_agent_id != ?")
            .bind(owner_agent_id.as_str())
            .fetch_one(pool)
            .await
            .map_err(unavailable)?;
    if foreign != 0 {
        return Err(AutomationError::AccessDenied);
    }
    let invalid_outcomes: i64 = sqlx::query_scalar(
        "SELECT COUNT(*)
         FROM automation_dispatch_outcomes o
         LEFT JOIN automation_runs r
           ON r.task_id = o.task_id AND r.occurrence = o.occurrence
         JOIN automation_tasks t ON t.task_id = o.task_id
         WHERE t.owner_agent_id = ?
           AND (r.task_id IS NULL
                OR (o.outcome = 'uncertain' AND r.state != 'leased')
                OR (o.outcome = 'submitted' AND r.state != 'submitted')
                OR o.client_user_message_id != r.client_user_message_id
                OR (o.outcome = 'submitted' AND (
                    o.queued_submission_id IS NULL
                    OR o.queued_submission_id IS NOT r.queued_submission_id
                    OR o.submitted_at_ms IS NOT r.submitted_at_ms
                )))",
    )
    .bind(owner_agent_id.as_str())
    .fetch_one(pool)
    .await
    .map_err(unavailable)?;
    if invalid_outcomes != 0 {
        return Err(AutomationError::Corrupt);
    }
    let invalid_legacy_reconciliations: i64 = sqlx::query_scalar(
        "SELECT COUNT(*)
         FROM automation_legacy_dispatch_reconciliations l
         LEFT JOIN automation_runs r
           ON r.task_id = l.task_id AND r.occurrence = l.occurrence
         LEFT JOIN automation_tasks t ON t.task_id = l.task_id
         WHERE t.owner_agent_id IS NULL
            OR t.owner_agent_id != ?
            OR r.task_id IS NULL
            OR r.schedule_revision IS NOT NULL
            OR r.state != 'cancelled'
            OR r.client_user_message_id != l.client_user_message_id
            OR EXISTS (
                SELECT 1 FROM automation_dispatch_outcomes d
                WHERE d.task_id = l.task_id AND d.occurrence = l.occurrence
            )
            OR EXISTS (
                SELECT 1 FROM automation_occurrence_lifecycle o
                WHERE o.task_id = l.task_id AND o.occurrence = l.occurrence
            )",
    )
    .bind(owner_agent_id.as_str())
    .fetch_one(pool)
    .await
    .map_err(unavailable)?;
    if invalid_legacy_reconciliations != 0 {
        return Err(AutomationError::Corrupt);
    }
    crate::lifecycle::verify_occurrence_store(pool, owner_agent_id.as_str()).await?;
    verify_taskflow_store(pool, owner_agent_id)
        .await
        .map_err(map_taskflow_verify_error)?;
    Ok(())
}

fn map_taskflow_verify_error(error: TaskFlowError) -> AutomationError {
    match error {
        TaskFlowError::Unavailable => AutomationError::Unavailable,
        TaskFlowError::StaleFence => AutomationError::AccessDenied,
        TaskFlowError::Invalid(_)
        | TaskFlowError::Conflict(_)
        | TaskFlowError::Corrupt(_)
        | TaskFlowError::InvalidTransition(_) => AutomationError::Corrupt,
    }
}
