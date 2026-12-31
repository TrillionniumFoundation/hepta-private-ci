//! Lease recovery for an already claimed activation with an unknown outcome.
//! The activation stays claimed; hosts inspect the original computation/effect
//! owner and only complete it with that owner's retained result.

use super::CircuitActivationStateV2;
use super::CircuitActivationV2;
use super::CircuitRunV2;
use super::circuit_activation_from_row;
use super::circuit_run_from_row;
use super::invalid;
use super::run_matches_fence;
use super::to_i64;
use super::validate_circuit_fence;
use super::validate_digest;
use super::validate_text;
use crate::AutomationStore;
use crate::TaskFlowError;
use crate::TaskFlowFence;
use codex_hepta_contracts::Sha256Digest;

/// A retained claimed activation and the lease that can reconcile its result.
/// This carries no new dispatch authorization. Recovery must query the original
/// request's owner; a missing or indeterminate result remains pending.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CircuitReconciliationV2 {
    pub run: CircuitRunV2,
    pub activation: CircuitActivationV2,
}

impl AutomationStore {
    /// Acquire an expired run lease for readback of an exact claimed activation.
    ///
    /// A live matching fence returns the same lease without extending it. A new
    /// fence requires an expired lease, a strictly newer generation, and a
    /// nondecreasing owner epoch. The new lease cannot outlive the run's Fleet
    /// lease. The activation's identity, input, state and original claim time
    /// are unchanged; it never becomes ready again.
    ///
    /// After independent readback, use `complete_circuit_activation_v2` with
    /// this fence and the original result. This operation does not call a model,
    /// perform an effect, interpret an absent receipt as failure, or complete
    /// the activation. An uncertain database response requires persisted lease
    /// readback, not another dispatch.
    pub async fn claim_circuit_reconciliation_v2(
        &self,
        run_id: &str,
        activation_id: u32,
        expected_input_digest: &Sha256Digest,
        fence: &TaskFlowFence,
        now_ms: u64,
        lease_duration_ms: u64,
    ) -> Result<CircuitReconciliationV2, TaskFlowError> {
        validate_text(run_id, "Circuit V2 run id")?;
        validate_digest(
            expected_input_digest,
            "Circuit V2 original activation input",
        )?;
        validate_circuit_fence(self, fence)?;
        if activation_id == 0 || lease_duration_ms == 0 {
            return Err(invalid(
                "Circuit V2 reconciliation id and duration must be non-zero",
            ));
        }
        let requested_expiry = now_ms
            .checked_add(lease_duration_ms)
            .ok_or_else(|| invalid("Circuit V2 reconciliation lease overflows"))?;
        to_i64(requested_expiry)?;
        let mut tx = self
            .taskflow_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let row =
            sqlx::query("SELECT * FROM circuit_v2_runs WHERE owner_agent_id = ? AND run_id = ?")
                .bind(self.taskflow_owner_agent_id().as_str())
                .bind(run_id)
                .fetch_optional(&mut *tx)
                .await
                .map_err(|_| TaskFlowError::Unavailable)?
                .ok_or_else(|| TaskFlowError::Conflict("Circuit V2 run does not exist".into()))?;
        let mut run = circuit_run_from_row(&row)?;
        if run.state.terminal() || now_ms < run.updated_at_ms {
            return Err(TaskFlowError::StaleFence);
        }
        run.fleet_lease.validate_at(now_ms)?;
        let granted_expiry = requested_expiry.min(run.fleet_lease.expires_at_ms);
        let row = sqlx::query(
            "SELECT * FROM circuit_v2_activations
             WHERE owner_agent_id = ? AND run_id = ? AND activation_id = ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(i64::from(activation_id))
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?
        .ok_or_else(|| TaskFlowError::Conflict("Circuit V2 activation does not exist".into()))?;
        let activation = circuit_activation_from_row(&row)?;
        if activation.state != CircuitActivationStateV2::Claimed
            || &activation.input_digest != expected_input_digest
            || now_ms < activation.updated_at_ms
        {
            return Err(TaskFlowError::Conflict(
                "Circuit V2 reconciliation requires the original claimed input".into(),
            ));
        }
        if run
            .lease_expires_at_ms
            .is_some_and(|expiry| expiry > now_ms)
        {
            if !run_matches_fence(&run, fence) {
                return Err(TaskFlowError::StaleFence);
            }
        } else {
            if run.generation.is_none_or(|old| fence.generation <= old)
                || run.owner_epoch.is_none_or(|old| fence.owner_epoch < old)
            {
                return Err(TaskFlowError::StaleFence);
            }
            run.owner_id = Some(fence.owner_id.clone());
            run.owner_epoch = Some(fence.owner_epoch);
            run.generation = Some(fence.generation);
            run.fencing_token = Some(fence.fencing_token.clone());
            run.lease_expires_at_ms = Some(granted_expiry);
            run.updated_at_ms = now_ms;
            let updated = sqlx::query(
                "UPDATE circuit_v2_runs SET
                    owner_id = ?, owner_epoch = ?, generation = ?, fencing_token = ?,
                    lease_expires_at_ms = ?, updated_at_ms = ?
                 WHERE owner_agent_id = ? AND run_id = ?",
            )
            .bind(&run.owner_id)
            .bind(to_i64(fence.owner_epoch)?)
            .bind(to_i64(fence.generation)?)
            .bind(&run.fencing_token)
            .bind(to_i64(granted_expiry)?)
            .bind(to_i64(now_ms)?)
            .bind(self.taskflow_owner_agent_id().as_str())
            .bind(run_id)
            .execute(&mut *tx)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
            if updated.rows_affected() != 1 {
                return Err(TaskFlowError::Conflict(
                    "Circuit V2 run lease disappeared".into(),
                ));
            }
        }
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(CircuitReconciliationV2 { run, activation })
    }
}
