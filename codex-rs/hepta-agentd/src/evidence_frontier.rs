//! Historical V1 recovery checkpoint wire encoding.
//!
//! Ordinary Agentd recovery uses the separately versioned V4 admission path.
//! These retained DTO and signing bytes do not grant present recovery authority.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_evidence::EVIDENCE_DATABASE_LINEAGE;
use codex_hepta_evidence::EvidenceRecoverySnapshotV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentdError;
use crate::authbus_trust::hex_bytes;

const MAX_FUTURE_CLOCK_SKEW_MS: u64 = 5 * 60 * 1000;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EvidenceRecoveryFrontierV1 {
    pub schema_version: u32,
    pub store_id: String,
    pub frontier_generation: u64,
    pub snapshot: EvidenceRecoverySnapshotV1,
    pub source_commit: String,
    pub source_tree: String,
    pub created_at_unix_ms: u64,
    pub signer_principal_id: String,
    pub signer_key_epoch: u64,
    pub signature_hex: String,
}

impl EvidenceRecoveryFrontierV1 {
    fn validate(&self) -> Result<(), AgentdError> {
        if self.schema_version != 1
            || self.frontier_generation == 0
            || self.snapshot.schema_version != 1
            || self.snapshot.database_lineage != EVIDENCE_DATABASE_LINEAGE
        {
            return Err(invalid(
                "frontier schema, generation or database lineage is invalid",
            ));
        }
        StableId::new(self.store_id.clone())
            .map_err(|error| invalid(&format!("invalid recovery store id: {error}")))?;
        StableId::new(self.signer_principal_id.clone())
            .map_err(|error| invalid(&format!("invalid frontier signer principal: {error}")))?;
        Generation::new(self.signer_key_epoch)
            .map_err(|error| invalid(&format!("invalid frontier signer epoch: {error}")))?;
        validate_git_identity(&self.source_commit, "source commit")?;
        validate_git_identity(&self.source_tree, "source tree")?;
        let now = current_time_millis()?;
        if self.created_at_unix_ms > now.saturating_add(MAX_FUTURE_CLOCK_SKEW_MS) {
            return Err(invalid("frontier creation time is too far in the future"));
        }
        let _: [u8; 64] = hex_bytes(&self.signature_hex)?;
        Ok(())
    }
}

pub fn evidence_recovery_frontier_signing_bytes(
    frontier: &EvidenceRecoveryFrontierV1,
) -> Result<Vec<u8>, AgentdError> {
    frontier.validate()?;
    let mut bytes = b"hepta.kernel.evidence.recovery-frontier.v1\0".to_vec();
    push_part(&mut bytes, frontier.store_id.as_bytes());
    bytes.extend_from_slice(&frontier.frontier_generation.to_be_bytes());
    push_part(&mut bytes, frontier.snapshot.database_lineage.as_bytes());
    push_part(
        &mut bytes,
        frontier.snapshot.migration_set_sha256.as_str().as_bytes(),
    );
    bytes.extend_from_slice(&frontier.snapshot.qualification_max_seq.to_be_bytes());
    push_part(
        &mut bytes,
        frontier
            .snapshot
            .qualification_frontier_sha256
            .as_str()
            .as_bytes(),
    );
    push_part(
        &mut bytes,
        frontier
            .snapshot
            .authbus_replay_frontier_sha256
            .as_str()
            .as_bytes(),
    );
    push_part(&mut bytes, frontier.source_commit.as_bytes());
    push_part(&mut bytes, frontier.source_tree.as_bytes());
    bytes.extend_from_slice(&frontier.created_at_unix_ms.to_be_bytes());
    push_part(&mut bytes, frontier.signer_principal_id.as_bytes());
    bytes.extend_from_slice(&frontier.signer_key_epoch.to_be_bytes());
    Ok(bytes)
}

fn validate_git_identity(value: &str, label: &str) -> Result<(), AgentdError> {
    if !matches!(value.len(), 40 | 64)
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(invalid(&format!(
            "{label} must be a 40- or 64-character lowercase hexadecimal object id"
        )));
    }
    Ok(())
}

fn current_time_millis() -> Result<u64, AgentdError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| invalid(&format!("system clock is before Unix epoch: {error}")))?
        .as_millis();
    u64::try_from(millis).map_err(|error| invalid(&format!("system clock overflow: {error}")))
}

fn push_part(bytes: &mut Vec<u8>, part: &[u8]) {
    bytes.extend_from_slice(&u64::try_from(part.len()).unwrap_or(u64::MAX).to_be_bytes());
    bytes.extend_from_slice(part);
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("kernel.evidence recovery: {message}"))
}
