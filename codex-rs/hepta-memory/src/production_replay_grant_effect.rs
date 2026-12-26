//! Private destination evidence, committed atomically with the exact policy.
//! Generic journal success text cannot create this witness. It records history;
//! consumers must still read the current, unrevoked Replay policy before use.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;
use sqlx::Row;

use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::SharedExperienceUseV1;
use crate::cognitive_store::unavailable;

const PROFILE: &str = "hepta.cognitive.replay-grant.effect.v1";

/// Owner-read historical effect, never a live Replay permission or a dispatch
/// token. No public constructor/Deserialize mints this validated wrapper.
/// Recorded authority/signature digests are audit metadata; their presence
/// alone does not independently reverify the original issuer's signature.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(transparent)]
pub struct ReplayGrantEffectReceiptV1 {
    pub(super) data: EffectDataV1,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct EffectDataV1 {
    pub(super) profile: String,
    pub(super) owner_agent_id: AgentId,
    pub(super) lease_id: String,
    pub(super) operation_id: String,
    pub(super) operation_semantic_sha256: Sha256Digest,
    pub(super) payload_sha256: Sha256Digest,
    pub(super) policy_id: Sha256Digest,
    pub(super) policy_revision: u64,
    pub(super) writer_authority_grant_sha256: Sha256Digest,
    pub(super) writer_authority_epoch: u64,
    pub(super) writer_owner_epoch: u64,
    pub(super) writer_generation: u64,
    pub(super) final_use_grant_sha256: Sha256Digest,
}

impl ReplayGrantEffectReceiptV1 {
    pub fn policy_id(&self) -> &Sha256Digest {
        &self.data.policy_id
    }
    pub fn policy_revision(&self) -> u64 {
        self.data.policy_revision
    }
    pub fn operation_id(&self) -> &str {
        &self.data.operation_id
    }
}

pub(super) async fn append_effect_tx(
    writer: &ProductionDurableWriter,
    tx: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    request: &ProductionDispatchRequest,
    policy: &SharedExperienceUseV1,
    final_use_grant_sha256: &Sha256Digest,
) -> Result<ReplayGrantEffectReceiptV1, CognitiveStoreError> {
    if policy.owner_id() != writer.owner_agent_id()
        || request.operation_subject_id != writer.owner_agent_id().as_str()
    {
        return Err(CognitiveStoreError::AccessDenied(
            "Replay effect owner mismatch".into(),
        ));
    }
    let receipt = EffectDataV1 {
        profile: PROFILE.into(),
        owner_agent_id: writer.owner_agent_id().clone(),
        lease_id: writer.lease_id().into(),
        operation_id: request.occurrence_key.clone(),
        operation_semantic_sha256: request.operation_semantic_sha256.clone(),
        payload_sha256: request.payload_sha256.clone(),
        policy_id: policy.policy_id().clone(),
        policy_revision: policy.policy_revision(),
        writer_authority_grant_sha256: writer.authority.grant_digest.clone(),
        writer_authority_epoch: writer.authority.authority_epoch,
        writer_owner_epoch: writer.authority.owner_epoch,
        writer_generation: writer.generation(),
        final_use_grant_sha256: final_use_grant_sha256.clone(),
    };
    let json = serde_json::to_string(&receipt).map_err(unavailable)?;
    let inserted = sqlx::query("INSERT INTO replay_grant_effect_v1 (operation_id,payload_sha256,policy_id,policy_revision,receipt_json,receipt_sha256) SELECT operation_id,payload_sha256,?,?,?,? FROM cognitive_operation_ledger WHERE operation_id=? AND payload_sha256=? AND semantic_sha256=? AND owner_agent_id=? AND lease_id=? AND generation=? AND authority_epoch=? AND owner_epoch=? AND fencing_token=?")
        .bind(receipt.policy_id.as_str()).bind(i64::try_from(receipt.policy_revision).map_err(unavailable)?)
        .bind(&json).bind(Sha256Digest::for_bytes(json.as_bytes()).as_str())
        .bind(&receipt.operation_id).bind(receipt.payload_sha256.as_str())
        .bind(receipt.operation_semantic_sha256.as_str()).bind(receipt.owner_agent_id.as_str())
        .bind(&receipt.lease_id).bind(i64::try_from(receipt.writer_generation).map_err(unavailable)?)
        .bind(i64::try_from(receipt.writer_authority_epoch).map_err(unavailable)?).bind(i64::try_from(receipt.writer_owner_epoch).map_err(unavailable)?)
        .bind(writer.lease.fencing_token()).execute(&mut **tx).await.map_err(unavailable)?;
    if inserted.rows_affected() != 1 {
        return Err(CognitiveStoreError::Conflict(
            "Replay effect lacks the original operation binding".into(),
        ));
    }
    Ok(ReplayGrantEffectReceiptV1 { data: receipt })
}

pub(super) async fn read_effect_tx(
    store: &CognitiveStore,
    tx: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    operation_id: &str,
) -> Result<Option<ReplayGrantEffectReceiptV1>, CognitiveStoreError> {
    let Some(row) = sqlx::query("SELECT e.*,o.semantic_sha256,o.owner_agent_id,o.lease_id,o.generation,o.authority_epoch,o.owner_epoch,o.payload_sha256 AS operation_payload_sha256 FROM replay_grant_effect_v1 e JOIN cognitive_operation_ledger o USING(operation_id) WHERE e.operation_id=?")
        .bind(operation_id).fetch_optional(&mut **tx).await.map_err(unavailable)? else {
        return Ok(None);
    };
    let json: String = row.try_get("receipt_json").map_err(unavailable)?;
    if json.len() > 16_384 {
        return Err(CognitiveStoreError::Corrupt(
            "Replay effect exceeds stored profile capacity".into(),
        ));
    }
    let receipt: EffectDataV1 = serde_json::from_str(&json)
        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
    let valid = receipt.profile == PROFILE
        && receipt.operation_id == operation_id
        && receipt.owner_agent_id == *store.owner_agent_id()
        && receipt.owner_agent_id.as_str()
            == row
                .try_get::<String, _>("owner_agent_id")
                .map_err(unavailable)?
        && receipt.lease_id == row.try_get::<String, _>("lease_id").map_err(unavailable)?
        && receipt.operation_semantic_sha256.as_str()
            == row
                .try_get::<String, _>("semantic_sha256")
                .map_err(unavailable)?
        && receipt.payload_sha256.as_str()
            == row
                .try_get::<String, _>("payload_sha256")
                .map_err(unavailable)?
        && receipt.payload_sha256.as_str()
            == row
                .try_get::<String, _>("operation_payload_sha256")
                .map_err(unavailable)?
        && receipt.policy_id.as_str()
            == row.try_get::<String, _>("policy_id").map_err(unavailable)?
        && i64::try_from(receipt.policy_revision).ok()
            == Some(row.try_get("policy_revision").map_err(unavailable)?)
        && i64::try_from(receipt.writer_generation).ok()
            == Some(row.try_get("generation").map_err(unavailable)?)
        && i64::try_from(receipt.writer_authority_epoch).ok()
            == Some(row.try_get("authority_epoch").map_err(unavailable)?)
        && i64::try_from(receipt.writer_owner_epoch).ok()
            == Some(row.try_get("owner_epoch").map_err(unavailable)?)
        && Sha256Digest::for_bytes(json.as_bytes()).as_str()
            == row
                .try_get::<String, _>("receipt_sha256")
                .map_err(unavailable)?;
    if !valid {
        return Err(CognitiveStoreError::Corrupt(
            "Replay effect receipt binding".into(),
        ));
    }
    Ok(Some(ReplayGrantEffectReceiptV1 { data: receipt }))
}

#[cfg(test)]
#[path = "production_replay_grant_effect_tests.rs"]
mod tests;
