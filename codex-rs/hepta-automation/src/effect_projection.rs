//! Read-only completion checks for an admitted effect's step/run projections.
//!
//! Retained from 30c583f9d1 without its historical schema migration. A terminal
//! provider observation alone cannot make cancellation terminal: the process
//! may have crashed before either projection. Exact generated command identities
//! distinguish completed historical attempts from another attempt's evidence.

use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;

use crate::AutomationStore;
use crate::TaskFlowCommand;
use crate::TaskFlowError;
use crate::TaskFlowFence;
use crate::TaskFlowReconcileOutcome;
use crate::TaskFlowStepObservation;
use crate::TaskFlowStepReceipt;
use crate::TaskFlowStepState;
use crate::TaskFlowTransition;
use crate::authorized_effect::effect_command_id;
use crate::effect_dispatch_ledger::EffectDispatchAttempt;
use crate::effect_dispatch_ledger::EffectDispatchObservationKind;
use crate::effect_dispatch_ledger::effect_attempt_from_row;

impl AutomationStore {
    pub(crate) async fn completed_effect_projection(
        &self,
        durable: &EffectDispatchAttempt,
        fence: &TaskFlowFence,
    ) -> Result<Option<TaskFlowStepReceipt>, TaskFlowError> {
        let mut transaction = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let receipt = completed_projection_tx(self, &mut transaction, durable).await?;
        if receipt.as_ref().is_some_and(|step| step.fence != *fence) {
            return Err(TaskFlowError::StaleFence);
        }
        transaction
            .commit()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(receipt)
    }

    /// Cancellation must retain every admitted effect until its terminal
    /// provider evidence has reached both immutable projections. Page by the
    /// durable identity so historical completed retries need no schema rewrite.
    pub(crate) async fn has_pending_effect_projection_tx(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
        run_id: &str,
        except_step_attempt: Option<(&str, u32)>,
    ) -> Result<bool, TaskFlowError> {
        let mut after_step = String::new();
        let mut after_attempt = 0_i64;
        loop {
            let rows = sqlx::query(
                "SELECT a.*,
                        COALESCE(r.observation, o.observation) AS observation,
                        COALESCE(r.evidence_digest, o.evidence_digest) AS evidence_digest,
                        COALESCE(r.observed_at_ms, o.observed_at_ms) AS observed_at_ms
                 FROM taskflow_effect_dispatch_attempts a
                 LEFT JOIN taskflow_effect_dispatch_observations o
                   ON o.owner_agent_id = a.owner_agent_id AND o.run_id = a.run_id
                  AND o.step_id = a.step_id AND o.attempt = a.attempt
                 LEFT JOIN taskflow_effect_dispatch_reconciliations r
                   ON r.owner_agent_id = a.owner_agent_id AND r.run_id = a.run_id
                  AND r.step_id = a.step_id AND r.attempt = a.attempt
                 WHERE a.owner_agent_id = ? AND a.run_id = ?
                   AND (a.step_id, a.attempt) > (?, ?)
                 ORDER BY a.step_id, a.attempt LIMIT 256",
            )
            .bind(self.taskflow_owner_agent_id().as_str())
            .bind(run_id)
            .bind(&after_step)
            .bind(after_attempt)
            .fetch_all(&mut **transaction)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
            if rows.is_empty() {
                return Ok(false);
            }
            for row in rows {
                let durable = effect_attempt_from_row(row)?;
                after_step.clone_from(&durable.step_id);
                after_attempt = i64::from(durable.attempt);
                if except_step_attempt == Some((durable.step_id.as_str(), durable.attempt)) {
                    continue;
                }
                if completed_projection_tx(self, transaction, &durable)
                    .await?
                    .is_none()
                {
                    return Ok(true);
                }
            }
        }
    }
}

pub(crate) async fn completed_projection_tx(
    store: &AutomationStore,
    transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    durable: &EffectDispatchAttempt,
) -> Result<Option<TaskFlowStepReceipt>, TaskFlowError> {
    let Some(observation) = &durable.observation else {
        return Ok(None);
    };
    if observation.kind == EffectDispatchObservationKind::Indeterminate {
        return Ok(None);
    }
    let Some(step) = store
        .read_taskflow_step_for_projection_tx(
            transaction,
            &durable.run_id,
            &durable.step_id,
            durable.attempt,
        )
        .await?
    else {
        return Ok(None);
    };
    if step.intent_digest != durable.intent_digest
        || step.payload_digest != durable.payload_digest
        || step.receipt_digest.as_ref() != Some(&observation.evidence_digest)
    {
        return Ok(None);
    }
    let expected_outcome = match observation.kind {
        EffectDispatchObservationKind::ProvenAbsent => TaskFlowReconcileOutcome::Cancelled,
        EffectDispatchObservationKind::Succeeded => TaskFlowReconcileOutcome::Succeeded,
        EffectDispatchObservationKind::Failed => TaskFlowReconcileOutcome::Failed,
        EffectDispatchObservationKind::Indeterminate => unreachable!(),
    };
    let terminal_step = (step.state == TaskFlowStepState::Reconciled
        && step.final_outcome == Some(expected_outcome))
        || (step.state == TaskFlowStepState::Recorded
            && matches!(
                (observation.kind, step.observation),
                (
                    EffectDispatchObservationKind::Succeeded,
                    Some(TaskFlowStepObservation::Succeeded)
                ) | (
                    EffectDispatchObservationKind::Failed,
                    Some(TaskFlowStepObservation::Failed)
                )
            ));
    if !terminal_step {
        return Ok(None);
    }
    let command_id = effect_command_id(
        if observation.kind == EffectDispatchObservationKind::ProvenAbsent {
            "requeue-absent"
        } else {
            "reconcile"
        },
        durable,
    );
    let row = sqlx::query(
        "SELECT payload_json, transition, command_digest, revision, recorded_at_ms FROM taskflow_events
         WHERE owner_agent_id = ? AND run_id = ? AND command_id = ?",
    )
    .bind(store.taskflow_owner_agent_id().as_str())
    .bind(&durable.run_id)
    .bind(&command_id)
    .fetch_optional(&mut **transaction)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    let Some(row) = row else {
        return Ok(None);
    };
    let payload: String = row
        .try_get("payload_json")
        .map_err(|_| TaskFlowError::Corrupt("effect projection command payload".to_string()))?;
    let transition: TaskFlowTransition = serde_json::from_str(&payload)
        .map_err(|_| TaskFlowError::Corrupt("effect projection transition payload".to_string()))?;
    let (expected_name, matches) = match &transition {
        TaskFlowTransition::RequeueProvenAbsent { proof_digest } => (
            "requeued_proven_absent",
            observation.kind == EffectDispatchObservationKind::ProvenAbsent
                && proof_digest == &observation.evidence_digest,
        ),
        TaskFlowTransition::CancelProvenAbsent { proof_digest } => (
            "cancelled_proven_absent",
            observation.kind == EffectDispatchObservationKind::ProvenAbsent
                && proof_digest == &observation.evidence_digest,
        ),
        TaskFlowTransition::Reconcile {
            receipt_digest,
            outcome,
        } => (
            "reconciled",
            observation.kind != EffectDispatchObservationKind::ProvenAbsent
                && receipt_digest == &observation.evidence_digest
                && *outcome == expected_outcome,
        ),
        _ => ("", false),
    };
    if !matches {
        return Err(TaskFlowError::Conflict(
            "effect projection command differs from provider evidence".to_string(),
        ));
    }
    // The completion command must use this immutable step's fence, not a
    // later owner's tuple or another command sharing the same receipt bytes.
    let recorded_name: String = row
        .try_get("transition")
        .map_err(|_| TaskFlowError::Corrupt("projection transition column".to_string()))?;
    let revision: i64 = row
        .try_get("revision")
        .map_err(|_| TaskFlowError::Corrupt("projection revision column".to_string()))?;
    let recorded_at_ms: i64 = row
        .try_get("recorded_at_ms")
        .map_err(|_| TaskFlowError::Corrupt("projection timestamp column".to_string()))?;
    let command = TaskFlowCommand::new(
        &durable.run_id,
        command_id,
        step.fence.clone(),
        u64::try_from(revision)
            .ok()
            .and_then(|revision| revision.checked_sub(1))
            .ok_or_else(|| TaskFlowError::Corrupt("projection command revision".to_string()))?,
        transition,
        u64::try_from(recorded_at_ms)
            .map_err(|_| TaskFlowError::Corrupt("projection command timestamp".to_string()))?,
    )?;
    let bytes = serde_json::to_vec(&command)
        .map_err(|_| TaskFlowError::Corrupt("projection command serialization".to_string()))?;
    let stored_digest: String = row
        .try_get("command_digest")
        .map_err(|_| TaskFlowError::Corrupt("projection command digest column".to_string()))?;
    if recorded_name != expected_name || stored_digest != Sha256Digest::for_bytes(&bytes).as_str() {
        return Err(TaskFlowError::Corrupt(
            "effect projection command differs from immutable step fence".to_string(),
        ));
    }
    Ok(Some(step))
}
