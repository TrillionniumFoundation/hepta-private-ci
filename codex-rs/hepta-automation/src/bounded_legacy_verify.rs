//! Replay every imported run before the migration transaction can commit.
//! Canonical JSON, immutable definitions, predecessors and learning receipts
//! are checked against the original event replay implementation.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::AutomationError;
use crate::BoundedCircuitDefinitionV2;
use crate::CircuitLearningIntentV1;
use crate::TaskFlowError;
use crate::bounded_legacy::unavailable;
use crate::circuit_journal;
use crate::circuit_profile;

const PAGE_ROWS: i64 = 64;

fn taskflow_error(error: TaskFlowError) -> AutomationError {
    match error {
        TaskFlowError::Unavailable => AutomationError::Unavailable,
        TaskFlowError::StaleFence => AutomationError::AccessDenied,
        TaskFlowError::Invalid(_)
        | TaskFlowError::Conflict(_)
        | TaskFlowError::Corrupt(_)
        | TaskFlowError::InvalidTransition(_) => AutomationError::Corrupt,
    }
}

pub(crate) async fn verify(
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
) -> Result<(), AutomationError> {
    for query in [
        "SELECT count(*) FROM bounded_circuit_v2_definitions WHERE owner_agent_id IS NOT ?",
        "SELECT count(*) FROM bounded_circuit_v2_runs WHERE owner_agent_id IS NOT ?",
        "SELECT count(*) FROM bounded_circuit_v2_events WHERE owner_agent_id IS NOT ?",
        "SELECT count(*) FROM bounded_circuit_learning_outbox_v1 WHERE owner_agent_id IS NOT ?",
    ] {
        let count: i64 = sqlx::query_scalar(query)
            .bind(owner.as_str())
            .fetch_one(&mut **tx)
            .await
            .map_err(unavailable)?;
        if count != 0 {
            return Err(AutomationError::AccessDenied);
        }
    }
    definitions(tx, owner).await?;
    runs(tx, owner).await?;
    deliveries(tx, owner).await?;
    Ok(())
}

async fn definitions(
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
) -> Result<(), AutomationError> {
    let mut after: Option<(String, i64)> = None;
    loop {
        let query = match &after {
            None => sqlx::query(
                "SELECT circuit_id, version, definition_digest, definition_json
                 FROM bounded_circuit_v2_definitions WHERE owner_agent_id = ?
                 ORDER BY circuit_id, version LIMIT ?",
            )
            .bind(owner.as_str()),
            Some((id, version)) => sqlx::query(
                "SELECT circuit_id, version, definition_digest, definition_json
                 FROM bounded_circuit_v2_definitions WHERE owner_agent_id = ?
                   AND (circuit_id, version) > (?, ?)
                 ORDER BY circuit_id, version LIMIT ?",
            )
            .bind(owner.as_str())
            .bind(id)
            .bind(*version),
        };
        let rows = query
            .bind(PAGE_ROWS)
            .fetch_all(&mut **tx)
            .await
            .map_err(unavailable)?;
        for row in &rows {
            let id: String = row.try_get("circuit_id").map_err(unavailable)?;
            let version: i64 = row.try_get("version").map_err(unavailable)?;
            let stored: String = row.try_get("definition_digest").map_err(unavailable)?;
            let json: String = row.try_get("definition_json").map_err(unavailable)?;
            if json.len() > 262_144 {
                return Err(AutomationError::Corrupt);
            }
            let definition: BoundedCircuitDefinitionV2 =
                serde_json::from_str(&json).map_err(|_| AutomationError::Corrupt)?;
            let digest = definition.definition_digest().map_err(taskflow_error)?;
            if definition.circuit_id != id
                || i64::from(definition.version) != version
                || digest.as_str() != stored
                || circuit_journal::encode(&definition).map_err(taskflow_error)? != json
            {
                return Err(AutomationError::Corrupt);
            }
            if let Some(predecessor) = &definition.predecessor_digest {
                let previous: Option<String> = sqlx::query_scalar(
                    "SELECT definition_digest FROM bounded_circuit_v2_definitions
                     WHERE owner_agent_id = ? AND circuit_id = ? AND version = ?",
                )
                .bind(owner.as_str())
                .bind(&id)
                .bind(version - 1)
                .fetch_optional(&mut **tx)
                .await
                .map_err(unavailable)?;
                if previous.as_deref() != Some(predecessor.as_str()) {
                    return Err(AutomationError::Corrupt);
                }
            }
            after = Some((id, version));
        }
        if rows.len() < PAGE_ROWS as usize {
            return Ok(());
        }
    }
}

async fn runs(tx: &mut Transaction<'_, Sqlite>, owner: &AgentId) -> Result<(), AutomationError> {
    let mut after: Option<String> = None;
    loop {
        let query = match &after {
            None => sqlx::query_scalar(
                "SELECT run_id FROM bounded_circuit_v2_runs WHERE owner_agent_id = ?
                 ORDER BY run_id LIMIT ?",
            )
            .bind(owner.as_str()),
            Some(id) => sqlx::query_scalar(
                "SELECT run_id FROM bounded_circuit_v2_runs
                 WHERE owner_agent_id = ? AND run_id > ? ORDER BY run_id LIMIT ?",
            )
            .bind(owner.as_str())
            .bind(id),
        };
        let ids: Vec<String> = query
            .bind(PAGE_ROWS)
            .fetch_all(&mut **tx)
            .await
            .map_err(unavailable)?;
        for id in &ids {
            circuit_journal::load(tx, owner, id)
                .await
                .map_err(taskflow_error)?
                .ok_or(AutomationError::Corrupt)?;
            after = Some(id.clone());
        }
        if ids.len() < PAGE_ROWS as usize {
            return Ok(());
        }
    }
}

async fn deliveries(
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
) -> Result<(), AutomationError> {
    let active: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM bounded_circuit_learning_outbox_v1 WHERE retired = 0",
    )
    .fetch_one(&mut **tx)
    .await
    .map_err(unavailable)?;
    if active > 256 {
        return Err(AutomationError::Corrupt);
    }
    let mut after: Option<String> = None;
    loop {
        let query = match &after {
            None => sqlx::query(
                "SELECT run_id, intent_json, request_digest, acknowledged_head, retired
                 FROM bounded_circuit_learning_outbox_v1 WHERE owner_agent_id = ?
                 ORDER BY run_id LIMIT ?",
            )
            .bind(owner.as_str()),
            Some(id) => sqlx::query(
                "SELECT run_id, intent_json, request_digest, acknowledged_head, retired
                 FROM bounded_circuit_learning_outbox_v1
                 WHERE owner_agent_id = ? AND run_id > ? ORDER BY run_id LIMIT ?",
            )
            .bind(owner.as_str())
            .bind(id),
        };
        let rows = query
            .bind(PAGE_ROWS)
            .fetch_all(&mut **tx)
            .await
            .map_err(unavailable)?;
        for row in &rows {
            let run_id: String = row.try_get("run_id").map_err(unavailable)?;
            let json: String = row.try_get("intent_json").map_err(unavailable)?;
            let request: Option<String> = row.try_get("request_digest").map_err(unavailable)?;
            let acknowledged: Option<String> =
                row.try_get("acknowledged_head").map_err(unavailable)?;
            let retired: i64 = row.try_get("retired").map_err(unavailable)?;
            if json.len() > 2048
                || !(0..=1).contains(&retired)
                || (retired == 1 && acknowledged.is_none())
                || (acknowledged.is_some() && request.is_none())
            {
                return Err(AutomationError::Corrupt);
            }
            let intent: CircuitLearningIntentV1 =
                serde_json::from_str(&json).map_err(|_| AutomationError::Corrupt)?;
            circuit_profile::digest(&intent.completed_task_receipt).map_err(taskflow_error)?;
            circuit_profile::digest(&intent.objective_digest).map_err(taskflow_error)?;
            let operation = format!(
                "circuit.learning.{}",
                circuit_profile::hash(
                    "hepta.circuit.learning-intent.v1",
                    &(
                        owner,
                        &run_id,
                        &intent.completed_task_receipt,
                        &intent.objective_digest
                    ),
                )
                .map_err(taskflow_error)?
                .as_str(),
            );
            if intent.source_run_id != run_id
                || intent.operation_id != operation
                || circuit_journal::encode(&intent).map_err(taskflow_error)? != json
            {
                return Err(AutomationError::Corrupt);
            }
            for value in [request, acknowledged].into_iter().flatten() {
                let digest = Sha256Digest::parse(value).map_err(|_| AutomationError::Corrupt)?;
                circuit_profile::digest(&digest).map_err(taskflow_error)?;
            }
            let history = circuit_journal::load(tx, owner, &run_id)
                .await
                .map_err(taskflow_error)?
                .ok_or(AutomationError::Corrupt)?;
            if history.last_digest != intent.completed_task_receipt
                || history.run.outcome().is_none()
                || history.run.unresolved() != 0
            {
                return Err(AutomationError::Corrupt);
            }
            after = Some(run_id);
        }
        if rows.len() < PAGE_ROWS as usize {
            return Ok(());
        }
    }
}
