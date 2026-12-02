//! Atomic shared work belongs to one actual owner DB, not a global dedupe ledger.
//! Member fences authorize admission separately; result retention never adopts.

use super::*;

#[path = "circuit_v2_shared_computation_read.rs"]
mod read;
#[path = "circuit_v2_shared_computation_write.rs"]
mod write;

pub const MAX_CIRCUIT_SHARED_MEMBERS_V2: usize = 32;
pub const MAX_CIRCUIT_SHARED_BYTES_V2: usize = 262_144;
const MEMBER_PROFILE: &str = "circuit-shared-computation-member-v2";

/// Caller assertions, checked against each actual claimed activation in one
/// transaction. These values neither mint a claim nor authenticate a source.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct CircuitSharedComputationMemberV2 {
    pub run_id: String,
    pub activation_id: u32,
    pub input_digest: Sha256Digest,
    pub fence: TaskFlowFence,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct CircuitSharedComputationMemberRecordV2 {
    pub member: CircuitSharedComputationMemberV2,
    /// Read from the original claim; not a caller-chosen admission timestamp.
    pub claimed_at_ms: u64,
    pub computation: CircuitComputationRecordV2,
}

/// One bounded shared response/cost plus ordered member references. Public data
/// cannot recreate a private dispatch/result ticket or a numerical batch.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct CircuitSharedComputationRecordV2 {
    pub owner_agent_id: AgentId,
    pub shared_work_digest: Sha256Digest,
    pub admission_digest: Sha256Digest,
    pub profile_digest: Sha256Digest,
    pub request_bytes: Vec<u8>,
    pub members: Vec<CircuitSharedComputationMemberRecordV2>,
    pub admitted_at_ms: u64,
    pub response_digest: Option<Sha256Digest>,
    pub response_bytes: Option<Vec<u8>>,
    pub completed_at_ms: Option<u64>,
}

/// Only a new atomic commit acknowledgement constructs this live owner witness.
/// It is not Clone/Deserialize; public readback cannot recover dispatch or write
/// permission. The original owner keeps it with its exact unacknowledged result.
#[derive(Debug)]
pub struct CircuitSharedComputationTicketV2 {
    record: CircuitSharedComputationRecordV2,
}

impl CircuitSharedComputationTicketV2 {
    pub fn record(&self) -> &CircuitSharedComputationRecordV2 {
        &self.record
    }
}

#[derive(Debug)]
pub enum CircuitSharedComputationAdmissionV2 {
    New(CircuitSharedComputationTicketV2),
    /// Never grants redispatch or first-result write permission.
    Existing(CircuitSharedComputationRecordV2),
}

impl AutomationStore {
    /// Readback only, including pending or indeterminate work. No ticket is
    /// reconstructed, even if no result was retained before a process crash.
    pub async fn shared_circuit_computation_v2(
        &self,
        shared_work_digest: &Sha256Digest,
    ) -> Result<Option<CircuitSharedComputationRecordV2>, TaskFlowError> {
        validate_digest(shared_work_digest, "shared work")?;
        let mut tx = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let record = read::read_on(&mut tx, self.owner_agent_id(), shared_work_digest).await?;
        tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
        Ok(record)
    }
}

fn member_request(work: &Sha256Digest, ordinal: usize) -> Result<Vec<u8>, TaskFlowError> {
    serde_json::to_vec(&(MEMBER_PROFILE, "request", work, ordinal))
        .map_err(|_| invalid("shared member reference encoding"))
}

fn member_response(
    work: &Sha256Digest,
    ordinal: usize,
    response: &Sha256Digest,
) -> Result<Vec<u8>, TaskFlowError> {
    serde_json::to_vec(&(MEMBER_PROFILE, "response", work, ordinal, response))
        .map_err(|_| invalid("shared result reference encoding"))
}

fn fence_bytes(fence: &TaskFlowFence) -> Result<Vec<u8>, TaskFlowError> {
    validate_text(&fence.owner_id, "shared fence owner")?;
    validate_text(&fence.fencing_token, "shared fence token")?;
    serde_json::to_vec(&(
        fence.owner_agent_id.as_str(),
        &fence.owner_id,
        fence.owner_epoch,
        fence.generation,
        &fence.fencing_token,
    ))
    .map_err(|_| invalid("shared fence encoding"))
}

fn admission_digest(
    owner: &AgentId,
    profile: &Sha256Digest,
    work: &Sha256Digest,
    members: &[CircuitSharedComputationMemberRecordV2],
) -> Result<Sha256Digest, TaskFlowError> {
    let claimed = members
        .iter()
        .map(|m| (&m.member, m.claimed_at_ms))
        .collect::<Vec<_>>();
    let bytes = serde_json::to_vec(&("circuit-shared-admission-v2", owner, profile, work, claimed))
        .map_err(|_| invalid("shared admission encoding"))?;
    Ok(Sha256Digest::for_bytes(&bytes))
}

fn validate_shared_bytes(bytes: &[u8]) -> Result<(), TaskFlowError> {
    if bytes.is_empty() || bytes.len() > MAX_CIRCUIT_SHARED_BYTES_V2 {
        return Err(invalid("shared computation byte limit"));
    }
    Ok(())
}

pub(super) async fn verify_shared_store(
    pool: &sqlx::SqlitePool,
    owner: &AgentId,
) -> Result<(), TaskFlowError> {
    // One read snapshot, bounded key pages and bounded per-group/member reads.
    // This is real owner recovery work; sharing an Encoder does not erase it.
    let mut tx = pool.begin().await.map_err(|_| TaskFlowError::Unavailable)?;
    let malformed: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM circuit_v2_shared_computations g
         WHERE g.owner_agent_id != ? OR g.member_count !=
          (SELECT COUNT(*) FROM circuit_v2_shared_members m
           WHERE m.owner_agent_id = g.owner_agent_id AND m.shared_work_digest = g.shared_work_digest)
         OR (SELECT MAX(ordinal) FROM circuit_v2_shared_members m
             WHERE m.owner_agent_id = g.owner_agent_id AND m.shared_work_digest = g.shared_work_digest)
             != g.member_count - 1",
    ).bind(owner.as_str()).fetch_one(&mut *tx).await.map_err(|_| TaskFlowError::Unavailable)?;
    if malformed != 0 {
        return Err(corrupt("shared computation owner or membership changed"));
    }
    let mut cursor = String::new();
    loop {
        let keys: Vec<String> = sqlx::query_scalar(
            "SELECT shared_work_digest FROM circuit_v2_shared_computations
             WHERE owner_agent_id = ? AND shared_work_digest > ? ORDER BY shared_work_digest LIMIT 64",
        ).bind(owner.as_str()).bind(&cursor).fetch_all(&mut *tx)
            .await.map_err(|_| TaskFlowError::Unavailable)?;
        if keys.is_empty() {
            break;
        }
        for key in &keys {
            read::read_on(&mut tx, owner, &parse_digest(key.clone())?)
                .await?
                .ok_or_else(|| corrupt("shared recovery row disappeared"))?;
        }
        cursor = keys
            .last()
            .cloned()
            .ok_or_else(|| corrupt("shared recovery page"))?;
    }
    tx.commit().await.map_err(|_| TaskFlowError::Unavailable)?;
    Ok(())
}
