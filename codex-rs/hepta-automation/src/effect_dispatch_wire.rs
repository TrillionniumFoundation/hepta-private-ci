//! Opt-in immutable request bytes for exact-packet provider reconciliation.
//!
//! Bytes grant no authority. Only the existing final-use execution boundary
//! writes them, in the same transaction as its first dispatch attempt. Legacy
//! and digest-only attempts cannot be backfilled through a recovery request.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::AuthorizedEffectDriver;
use crate::AuthorizedEffectError;
use crate::AuthorizedEffectExecutionRequest;
use crate::AuthorizedEffectPending;
use crate::AutomationStore;
use crate::TaskFlowError;
use crate::TaskFlowStepReceipt;

const MAX_RETAINED_WIRE_BYTES: usize = 1024 * 1024;

pub(crate) enum EffectWireRetention {
    DigestOnly,
    RetainExact,
}

pub(crate) fn validate_retained_wire(
    expected_digest: &Sha256Digest,
    wire_payload: &[u8],
) -> Result<(), TaskFlowError> {
    if wire_payload.is_empty() || wire_payload.len() > MAX_RETAINED_WIRE_BYTES {
        return Err(TaskFlowError::Invalid(
            "retained effect wire payload must contain 1..=1048576 bytes".to_string(),
        ));
    }
    if Sha256Digest::for_bytes(wire_payload) != *expected_digest {
        return Err(TaskFlowError::Conflict(
            "retained effect wire payload differs from its durable digest".to_string(),
        ));
    }
    Ok(())
}

impl AutomationStore {
    /// Execute through the ordinary signed final-use boundary while retaining
    /// the original provider packet for read-only reconciliation after restart.
    ///
    /// This explicit storage contract is limited to 1 MiB. It shares every
    /// claim, fence, revocation and at-most-once check with the digest-only
    /// entry point. An existing attempt is never updated or redispatched.
    pub async fn execute_authorized_taskflow_effect_retaining_wire<D: AuthorizedEffectDriver>(
        &self,
        authority: &FinalUseAuthority,
        driver: &mut D,
        request: AuthorizedEffectExecutionRequest<'_>,
        signed_grant: &SignedFinalUseGrant,
        expected_binding: &FinalUseBinding,
    ) -> Result<TaskFlowStepReceipt, AuthorizedEffectError> {
        self.execute_authorized_taskflow_effect_with_retention(
            authority,
            driver,
            request,
            signed_grant,
            expected_binding,
            EffectWireRetention::RetainExact,
        )
        .await
    }

    pub(crate) async fn retain_effect_wire_payload_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        payload_digest: &Sha256Digest,
        wire_payload: &[u8],
    ) -> Result<(), TaskFlowError> {
        sqlx::query(
            "INSERT INTO taskflow_effect_dispatch_payloads
                (owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload)
             VALUES (?, ?, ?, ?, ?, ?)",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .bind(payload_digest.as_str())
        .bind(wire_payload)
        .execute(&mut **transaction)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(())
    }

    /// Read only the original bytes of this exact durable attempt.
    ///
    /// Every existing pending identity field is checked against the immutable
    /// attempt. Missing legacy bytes return None, never a fabricated packet or
    /// permission to dispatch again. Normal recovery does not write any row.
    pub async fn authorized_taskflow_effect_wire_payload(
        &self,
        pending: &AuthorizedEffectPending,
    ) -> Result<Option<Vec<u8>>, AuthorizedEffectError> {
        let durable = self
            .effect_dispatch_attempt(&pending.run_id, &pending.step_id, pending.attempt)
            .await?
            .ok_or(AuthorizedEffectError::BindingMismatch)?;
        if AuthorizedEffectPending::from(durable) != *pending {
            return Err(AuthorizedEffectError::BindingMismatch);
        }
        // Keep the large value out of generic pending scans. The CASE also
        // bounds materialization if an inconsistent on-disk row is encountered.
        let row = sqlx::query(
            "SELECT payload_digest, length(wire_payload) AS wire_length,
                    CASE WHEN typeof(wire_payload) = 'blob'
                           AND length(wire_payload) BETWEEN 1 AND 1048576
                         THEN wire_payload ELSE NULL END AS wire_payload
             FROM taskflow_effect_dispatch_payloads
             WHERE owner_agent_id = ? AND run_id = ? AND step_id = ? AND attempt = ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(&pending.run_id)
        .bind(&pending.step_id)
        .bind(i64::from(pending.attempt))
        .fetch_optional(self.taskflow_pool())
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        let Some(row) = row else {
            return Ok(None);
        };
        let digest: String = row
            .try_get("payload_digest")
            .map_err(|_| TaskFlowError::Corrupt("effect recovery payload digest".to_string()))?;
        let length: i64 = row
            .try_get("wire_length")
            .map_err(|_| TaskFlowError::Corrupt("effect recovery payload length".to_string()))?;
        let wire: Option<Vec<u8>> = row
            .try_get("wire_payload")
            .map_err(|_| TaskFlowError::Corrupt("effect recovery payload bytes".to_string()))?;
        let wire = wire
            .ok_or_else(|| TaskFlowError::Corrupt("effect recovery payload bounds".to_string()))?;
        if digest != pending.payload_digest.as_str()
            || usize::try_from(length).ok() != Some(wire.len())
            || validate_retained_wire(&pending.payload_digest, &wire).is_err()
        {
            return Err(TaskFlowError::Corrupt(
                "effect recovery payload does not match its immutable attempt".to_string(),
            )
            .into());
        }
        Ok(Some(wire))
    }
}
