//! Durable admission and exact readback for one bounded computation per activation.
//! An admitted row without a response is unknown, never permission to redispatch.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Serialize;
use sqlx::Row;

use super::circuit_activation_from_row;
use super::circuit_run_from_row;
use super::corrupt;
use super::invalid;
use super::optional_u64;
use super::parse_digest;
use super::run_matches_fence;
use super::to_i64;
use super::to_u32;
use super::to_u64;
use super::validate_circuit_fence;
use super::validate_digest;
use super::validate_text;
use crate::AutomationStore;
use crate::CircuitActivationStateV2;
use crate::TaskFlowError;
use crate::TaskFlowFence;

#[path = "circuit_v2_shared_computation.rs"]
mod shared;
pub use shared::CircuitSharedComputationAdmissionV2;
pub use shared::CircuitSharedComputationMemberRecordV2;
pub use shared::CircuitSharedComputationMemberV2;
pub use shared::CircuitSharedComputationRecordV2;
pub use shared::CircuitSharedComputationTicketV2;
pub use shared::MAX_CIRCUIT_SHARED_BYTES_V2;
pub use shared::MAX_CIRCUIT_SHARED_MEMBERS_V2;

pub const MAX_CIRCUIT_COMPUTATION_BYTES_V2: usize = 65_536;

/// Owner-local persisted bytes, not authentication of a model or dispatch authority.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct CircuitComputationRecordV2 {
    pub owner_agent_id: AgentId,
    pub run_id: String,
    pub activation_id: u32,
    pub input_digest: Sha256Digest,
    pub profile_digest: Sha256Digest,
    pub request_digest: Sha256Digest,
    pub request_bytes: Vec<u8>,
    pub response_digest: Option<Sha256Digest>,
    pub response_bytes: Option<Vec<u8>>,
    pub admitted_at_ms: u64,
    pub completed_at_ms: Option<u64>,
}

/// Produced only after a new admission's commit acknowledgement. Not replayable.
#[derive(Debug)]
pub struct CircuitComputationTicketV2 {
    record: CircuitComputationRecordV2,
}

impl CircuitComputationTicketV2 {
    pub fn record(&self) -> &CircuitComputationRecordV2 {
        &self.record
    }
}

#[derive(Debug)]
pub enum CircuitComputationAdmissionV2 {
    New(CircuitComputationTicketV2),
    /// Includes pending/unknown records. This variant never grants dispatch.
    Existing(CircuitComputationRecordV2),
}

impl AutomationStore {
    /// Commit admission before calling a model. Any commit error requires readback;
    /// even absent readback after an uncertain acknowledgement permits no resend.
    #[allow(clippy::too_many_arguments)]
    pub async fn admit_circuit_computation_v2(
        &self,
        run_id: &str,
        activation_id: u32,
        expected_input_digest: &Sha256Digest,
        profile_digest: &Sha256Digest,
        request_bytes: &[u8],
        fence: &TaskFlowFence,
        now_ms: u64,
    ) -> Result<CircuitComputationAdmissionV2, TaskFlowError> {
        validate_identity(run_id, activation_id)?;
        validate_digest(expected_input_digest, "computation input")?;
        validate_digest(profile_digest, "computation profile")?;
        validate_bytes(request_bytes)?;
        let now = to_i64(now_ms)?;
        let mut tx = self
            .taskflow_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        if let Some(record) =
            read_on(&mut *tx, self.owner_agent_id(), run_id, activation_id).await?
        {
            if record.input_digest != *expected_input_digest
                || record.profile_digest != *profile_digest
                || record.request_bytes.as_slice() != request_bytes
            {
                return Err(TaskFlowError::Conflict(
                    "Circuit computation binding changed".into(),
                ));
            }
            tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
            return Ok(CircuitComputationAdmissionV2::Existing(record));
        }
        authorize_new_on(
            self,
            &mut tx,
            run_id,
            activation_id,
            expected_input_digest,
            fence,
            now_ms,
        )
        .await?;
        let record = insert_new_on(
            self,
            &mut tx,
            run_id,
            activation_id,
            expected_input_digest,
            profile_digest,
            request_bytes,
            now,
        )
        .await?;
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(CircuitComputationAdmissionV2::New(
            CircuitComputationTicketV2 { record },
        ))
    }

    pub async fn circuit_computation_v2(
        &self,
        run_id: &str,
        activation_id: u32,
    ) -> Result<Option<CircuitComputationRecordV2>, TaskFlowError> {
        validate_identity(run_id, activation_id)?;
        read_on(
            self.taskflow_pool(),
            self.owner_agent_id(),
            run_id,
            activation_id,
        )
        .await
    }

    /// Preserve the original result even after lease drift or run termination.
    /// This records bytes only: it neither advances a Circuit nor authenticates
    /// their producer. The caller must retain the real port/readback boundary.
    pub async fn record_circuit_computation_result_v2(
        &self,
        run_id: &str,
        activation_id: u32,
        expected_request_digest: &Sha256Digest,
        response_bytes: &[u8],
        now_ms: u64,
    ) -> Result<CircuitComputationRecordV2, TaskFlowError> {
        validate_identity(run_id, activation_id)?;
        validate_digest(expected_request_digest, "computation request")?;
        validate_bytes(response_bytes)?;
        let now = to_i64(now_ms)?;
        let mut tx = self
            .taskflow_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let record = read_on(&mut *tx, self.owner_agent_id(), run_id, activation_id)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Conflict("Circuit computation was not admitted".into())
            })?;
        let shared: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM circuit_v2_shared_members
             WHERE owner_agent_id = ? AND run_id = ? AND activation_id = ?)",
        )
        .bind(self.owner_agent_id().as_str())
        .bind(run_id)
        .bind(i64::from(activation_id))
        .fetch_one(&mut *tx)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        if shared {
            return Err(TaskFlowError::Conflict(
                "shared result requires the original group ticket".into(),
            ));
        }
        if record.request_digest != *expected_request_digest || now_ms < record.admitted_at_ms {
            return Err(TaskFlowError::Conflict(
                "Circuit computation result identity or time changed".into(),
            ));
        }
        if let Some(existing) = &record.response_bytes {
            if existing.as_slice() != response_bytes {
                return Err(TaskFlowError::Conflict(
                    "Circuit computation result is immutable".into(),
                ));
            }
            tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
            return Ok(record);
        }
        let response_digest = Sha256Digest::for_bytes(response_bytes);
        let updated = sqlx::query(
            "UPDATE circuit_v2_computations
             SET response_bytes = ?, response_digest = ?, completed_at_ms = ?
             WHERE owner_agent_id = ? AND run_id = ? AND activation_id = ?
               AND request_digest = ? AND response_bytes IS NULL",
        )
        .bind(response_bytes)
        .bind(response_digest.as_str())
        .bind(now)
        .bind(self.owner_agent_id().as_str())
        .bind(run_id)
        .bind(i64::from(activation_id))
        .bind(expected_request_digest.as_str())
        .execute(&mut *tx)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        if updated.rows_affected() != 1 {
            return Err(TaskFlowError::Conflict(
                "Circuit computation result changed".into(),
            ));
        }
        let completed = read_on(&mut *tx, self.owner_agent_id(), run_id, activation_id)
            .await?
            .ok_or_else(|| corrupt("completed Circuit computation missing"))?;
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(completed)
    }
}

// Reused only inside this computation owner. These helpers neither commit nor
// mint a dispatch ticket; a caller must validate its complete transaction first.
#[allow(clippy::too_many_arguments)]
async fn authorize_new_on(
    store: &AutomationStore,
    connection: &mut sqlx::SqliteConnection,
    run_id: &str,
    activation_id: u32,
    expected_input_digest: &Sha256Digest,
    fence: &TaskFlowFence,
    now_ms: u64,
) -> Result<u64, TaskFlowError> {
    validate_circuit_fence(store, fence)?;
    let run_row =
        sqlx::query("SELECT * FROM circuit_v2_runs WHERE owner_agent_id = ? AND run_id = ?")
            .bind(store.owner_agent_id().as_str())
            .bind(run_id)
            .fetch_optional(&mut *connection)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?
            .ok_or_else(|| TaskFlowError::Conflict("Circuit run does not exist".into()))?;
    let run = circuit_run_from_row(&run_row)?;
    if run.state.terminal()
        || !run_matches_fence(&run, fence)
        || run
            .lease_expires_at_ms
            .is_none_or(|expiry| expiry <= now_ms)
    {
        return Err(TaskFlowError::StaleFence);
    }
    run.fleet_lease.validate_at(now_ms)?;
    let activation_row = sqlx::query(
        "SELECT * FROM circuit_v2_activations
         WHERE owner_agent_id = ? AND run_id = ? AND activation_id = ?",
    )
    .bind(store.owner_agent_id().as_str())
    .bind(run_id)
    .bind(i64::from(activation_id))
    .fetch_optional(&mut *connection)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?
    .ok_or_else(|| TaskFlowError::Conflict("Circuit activation does not exist".into()))?;
    let activation = circuit_activation_from_row(&activation_row)?;
    // The original claim writes both timestamps together. An expired-lease
    // reconciliation changes only the run, never granting a fresh dispatch.
    // This checks that claim fact in addition to the actual fence/lease;
    // timestamps alone are not authority or a substitute for recovery mode.
    if activation.state != CircuitActivationStateV2::Claimed
        || activation.input_digest != *expected_input_digest
        || run.updated_at_ms != activation.updated_at_ms
        || run.updated_at_ms < run.created_at_ms
        || activation.updated_at_ms < activation.created_at_ms
        || now_ms < run.updated_at_ms
        || now_ms < activation.updated_at_ms
    {
        return Err(TaskFlowError::Conflict(
            "Circuit computation admission boundary changed".into(),
        ));
    }
    Ok(activation.updated_at_ms)
}

#[allow(clippy::too_many_arguments)]
async fn insert_new_on(
    store: &AutomationStore,
    connection: &mut sqlx::SqliteConnection,
    run_id: &str,
    activation_id: u32,
    expected_input_digest: &Sha256Digest,
    profile_digest: &Sha256Digest,
    request_bytes: &[u8],
    now: i64,
) -> Result<CircuitComputationRecordV2, TaskFlowError> {
    let request_digest = Sha256Digest::for_bytes(request_bytes);
    sqlx::query(
        "INSERT INTO circuit_v2_computations
         (owner_agent_id, run_id, activation_id, input_digest, profile_digest,
          request_digest, request_bytes, admitted_at_ms)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(store.owner_agent_id().as_str())
    .bind(run_id)
    .bind(i64::from(activation_id))
    .bind(expected_input_digest.as_str())
    .bind(profile_digest.as_str())
    .bind(request_digest.as_str())
    .bind(request_bytes)
    .bind(now)
    .execute(&mut *connection)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    let record = read_on(
        &mut *connection,
        store.owner_agent_id(),
        run_id,
        activation_id,
    )
    .await?
    .ok_or_else(|| corrupt("inserted Circuit computation missing"))?;
    Ok(record)
}

async fn read_on<'e, E: sqlx::Executor<'e, Database = sqlx::Sqlite>>(
    executor: E,
    owner: &AgentId,
    run_id: &str,
    activation_id: u32,
) -> Result<Option<CircuitComputationRecordV2>, TaskFlowError> {
    // CASE bounds even a corrupt stored BLOB before sqlx materializes its bytes.
    let row = sqlx::query(
        "SELECT c.owner_agent_id, c.run_id, c.activation_id, c.input_digest,
                c.profile_digest, c.request_digest, c.response_digest,
                c.admitted_at_ms, c.completed_at_ms,
                c.response_bytes IS NOT NULL AS response_present,
                CASE WHEN typeof(c.request_bytes) = 'blob'
                     AND length(c.request_bytes) BETWEEN 1 AND 65536
                     THEN c.request_bytes END AS request_bytes,
                CASE WHEN typeof(c.response_bytes) = 'blob'
                     AND length(c.response_bytes) BETWEEN 1 AND 65536
                     THEN c.response_bytes END AS response_bytes,
                a.input_digest AS activation_input_digest
         FROM circuit_v2_computations c LEFT JOIN circuit_v2_activations a
           ON a.owner_agent_id = c.owner_agent_id AND a.run_id = c.run_id
          AND a.activation_id = c.activation_id
         WHERE c.owner_agent_id = ? AND c.run_id = ? AND c.activation_id = ?",
    )
    .bind(owner.as_str().to_owned())
    .bind(run_id.to_owned())
    .bind(i64::from(activation_id))
    .fetch_optional(executor)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    row.as_ref()
        .map(|row| record_from_row(row, owner))
        .transpose()
}

fn record_from_row(
    row: &sqlx::sqlite::SqliteRow,
    expected_owner: &AgentId,
) -> Result<CircuitComputationRecordV2, TaskFlowError> {
    let malformed = |_| corrupt("invalid Circuit computation column");
    let owner: String = row.try_get("owner_agent_id").map_err(malformed)?;
    let response_digest: Option<String> = row.try_get("response_digest").map_err(malformed)?;
    let record = CircuitComputationRecordV2 {
        owner_agent_id: AgentId::parse(owner).map_err(|_| corrupt("invalid computation owner"))?,
        run_id: row.try_get("run_id").map_err(malformed)?,
        activation_id: to_u32(row.try_get("activation_id").map_err(malformed)?)?,
        input_digest: parse_digest(row.try_get("input_digest").map_err(malformed)?)?,
        profile_digest: parse_digest(row.try_get("profile_digest").map_err(malformed)?)?,
        request_digest: parse_digest(row.try_get("request_digest").map_err(malformed)?)?,
        request_bytes: row.try_get("request_bytes").map_err(malformed)?,
        response_digest: response_digest.map(parse_digest).transpose()?,
        response_bytes: row.try_get("response_bytes").map_err(malformed)?,
        admitted_at_ms: to_u64(row.try_get("admitted_at_ms").map_err(malformed)?)?,
        completed_at_ms: optional_u64(row.try_get("completed_at_ms").map_err(malformed)?)?,
    };
    let input = parse_digest(row.try_get("activation_input_digest").map_err(malformed)?)?;
    validate_identity(&record.run_id, record.activation_id)
        .map_err(|_| corrupt("invalid computation identity"))?;
    validate_digest(&record.profile_digest, "computation profile")
        .map_err(|_| corrupt("invalid computation profile"))?;
    validate_digest(&record.input_digest, "computation input")
        .map_err(|_| corrupt("invalid computation input"))?;
    let response_present: bool = row.try_get("response_present").map_err(malformed)?;
    if &record.owner_agent_id != expected_owner
        || record.input_digest != input
        || record.request_digest != Sha256Digest::for_bytes(&record.request_bytes)
        || response_present != record.response_bytes.is_some()
    {
        return Err(corrupt(
            "Circuit computation binding or request hash changed",
        ));
    }
    validate_bytes(&record.request_bytes)
        .map_err(|_| corrupt("invalid computation request size"))?;
    match (
        &record.response_bytes,
        &record.response_digest,
        record.completed_at_ms,
    ) {
        (None, None, None) => {}
        (Some(bytes), Some(digest), Some(completed))
            if completed >= record.admitted_at_ms
                && validate_bytes(bytes).is_ok()
                && *digest == Sha256Digest::for_bytes(bytes) => {}
        _ => return Err(corrupt("Circuit computation response is inconsistent")),
    }
    Ok(record)
}

pub(super) async fn verify_computation_store(
    pool: &sqlx::SqlitePool,
    owner: &AgentId,
) -> Result<(), TaskFlowError> {
    let foreign: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM circuit_v2_computations WHERE owner_agent_id != ?",
    )
    .bind(owner.as_str())
    .fetch_one(pool)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    if foreign != 0 {
        return Err(TaskFlowError::StaleFence);
    }
    let malformed: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM circuit_v2_computations c LEFT JOIN circuit_v2_activations a
           ON a.owner_agent_id = c.owner_agent_id AND a.run_id = c.run_id
          AND a.activation_id = c.activation_id
         WHERE a.activation_id IS NULL OR c.input_digest IS NOT a.input_digest",
    )
    .fetch_one(pool)
    .await
    .map_err(|_| TaskFlowError::Unavailable)?;
    if malformed != 0 {
        return Err(corrupt("Circuit computation has no exact activation"));
    }
    shared::verify_shared_store(pool, owner).await?;
    Ok(())
}

fn validate_identity(run_id: &str, activation_id: u32) -> Result<(), TaskFlowError> {
    validate_text(run_id, "Circuit computation run id")?;
    if activation_id == 0 || activation_id > super::MAX_CIRCUIT_V2_ACTIVATIONS {
        return Err(invalid("Circuit computation activation id is invalid"));
    }
    Ok(())
}

fn validate_bytes(bytes: &[u8]) -> Result<(), TaskFlowError> {
    if bytes.is_empty() || bytes.len() > MAX_CIRCUIT_COMPUTATION_BYTES_V2 {
        return Err(invalid(
            "Circuit computation bytes exceed the bounded envelope",
        ));
    }
    Ok(())
}

#[cfg(test)]
#[path = "circuit_v2_computation_tests.rs"]
mod tests;
