//! Exact, bounded PoN packet recovery at the durable attempt boundary.

use std::fmt;

use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;

use crate::AuthorizedEffectDriverError;
use crate::AuthorizedEffectError;
use crate::AuthorizedEffectPending;
use crate::AutomationStore;
use crate::TaskFlowError;

/// Maximum retained packet size. Pending scans contain only its byte length.
pub const MAX_PON_PACKET_RECOVERY_BYTES: usize = 1_048_576;

/// Immutable public packet explicitly selected by a registered PoN driver.
///
/// This type bounds storage, not packet validity or execution authority. The
/// native PoN owner remains responsible for interpreting and validating the
/// packet. Generic HTTP request bodies must never opt in to this storage path.
#[derive(Clone, Eq, PartialEq)]
pub struct PonPacketRecoveryV1(Vec<u8>);

impl PonPacketRecoveryV1 {
    pub fn from_wire_packet(bytes: &[u8]) -> Result<Self, AuthorizedEffectDriverError> {
        if !(1..=MAX_PON_PACKET_RECOVERY_BYTES).contains(&bytes.len()) {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        Ok(Self(bytes.to_vec()))
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.0
    }
}

impl fmt::Debug for PonPacketRecoveryV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PonPacketRecoveryV1")
            .field("byte_len", &self.0.len())
            .finish_non_exhaustive()
    }
}

impl AutomationStore {
    /// Read the original packet for one exact durable attempt, without
    /// dispatching, acquiring a new final-use grant, or inferring an outcome.
    ///
    /// Metadata, type, and length are checked before loading a BLOB, in the same
    /// SQLite snapshot. A pending page never materializes packet bodies.
    pub async fn authorized_pon_packet_recovery(
        &self,
        pending: &AuthorizedEffectPending,
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectError> {
        let mut transaction = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let current = self
            .read_effect_dispatch_attempt(
                &mut *transaction,
                &pending.run_id,
                &pending.step_id,
                pending.attempt,
            )
            .await?
            .ok_or_else(|| TaskFlowError::Conflict("effect attempt is missing".to_string()))?;
        if AuthorizedEffectPending::from(current) != *pending {
            return Err(
                TaskFlowError::Conflict("effect recovery identity differs".to_string()).into(),
            );
        }
        let Some(length) = pending.pon_packet_recovery_bytes_v1 else {
            return Ok(None);
        };
        let row = sqlx::query(
            "SELECT pon_packet_recovery_v1 FROM taskflow_effect_dispatch_attempts
             WHERE owner_agent_id = ? AND run_id = ? AND step_id = ? AND attempt = ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(&pending.run_id)
        .bind(&pending.step_id)
        .bind(i64::from(pending.attempt))
        .fetch_one(&mut *transaction)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        let bytes: Vec<u8> = row
            .try_get("pon_packet_recovery_v1")
            .map_err(|_| TaskFlowError::Corrupt("PoN recovery packet column".to_string()))?;
        if bytes.len() != length as usize
            || Sha256Digest::for_bytes(&bytes) != pending.payload_digest
        {
            return Err(TaskFlowError::Corrupt("PoN recovery packet binding".to_string()).into());
        }
        Ok(Some(PonPacketRecoveryV1(bytes)))
    }
}
