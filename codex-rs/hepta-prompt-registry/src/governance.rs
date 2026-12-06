//! Versioned retention and external authority-fencing contracts.
//!
//! These values are deliberately separate from checkpoint activation. They can
//! be persisted by an owner or deployment controller, but constructing a value
//! never grants authority, proves physical erasure, or activates a checkpoint.

use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Serialize;
use serde::Serializer;

pub const RETENTION_POLICY_VERSION_V1: u32 = 1;
pub const AUTHORITY_FENCE_VERSION_V1: u32 = 1;

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RetentionPolicyV1 {
    pub revoked_payload_min_age_ms: u64,
    pub retired_payload_min_age_ms: u64,
    pub audit_metadata_min_age_ms: u64,
    pub tombstone_min_age_ms: u64,
    pub checkpoint_confirmations: u32,
    pub secure_disposal_required: bool,
}

impl RetentionPolicyV1 {
    pub fn validate(&self) -> Result<(), GovernanceError> {
        if self.checkpoint_confirmations == 0
            || self.audit_metadata_min_age_ms < self.revoked_payload_min_age_ms
            || self.audit_metadata_min_age_ms < self.retired_payload_min_age_ms
            || self.tombstone_min_age_ms < self.audit_metadata_min_age_ms
        {
            return Err(GovernanceError::InvalidRetentionPolicy);
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-registry.retention-policy.v1".to_vec();
        bytes.extend_from_slice(&self.revoked_payload_min_age_ms.to_be_bytes());
        bytes.extend_from_slice(&self.retired_payload_min_age_ms.to_be_bytes());
        bytes.extend_from_slice(&self.audit_metadata_min_age_ms.to_be_bytes());
        bytes.extend_from_slice(&self.tombstone_min_age_ms.to_be_bytes());
        bytes.extend_from_slice(&self.checkpoint_confirmations.to_be_bytes());
        bytes.push(u8::from(self.secure_disposal_required));
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PhysicalDisposalStateV1 {
    LogicalUseFenced,
    PayloadExtentReleased,
    BackupReleased,
    CheckpointConfirmed,
    IndependentlyVerified,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RetentionDecisionV1 {
    pub policy_version: u32,
    #[serde(serialize_with = "serialize_digest")]
    pub policy_digest: Digest32,
    pub decision_wall_time_ms: u64,
    pub decision_monotonic_epoch: u64,
    pub eligible_since_ms: u64,
    pub last_gc_attempt_ms: Option<u64>,
    #[serde(serialize_with = "serialize_optional_id")]
    pub last_gc_failure: Option<StableId>,
    pub physical_disposal_state: PhysicalDisposalStateV1,
}

impl RetentionDecisionV1 {
    pub fn validate(&self, policy: &RetentionPolicyV1) -> Result<(), GovernanceError> {
        policy.validate()?;
        if self.policy_version != RETENTION_POLICY_VERSION_V1
            || self.policy_digest != policy.compute_digest()
            || self.decision_wall_time_ms == 0
            || self.decision_monotonic_epoch == 0
            || self.eligible_since_ms > self.decision_wall_time_ms
            || self
                .last_gc_attempt_ms
                .is_some_and(|attempt| attempt < self.eligible_since_ms)
        {
            return Err(GovernanceError::InvalidRetentionDecision);
        }
        if policy.secure_disposal_required
            && self.physical_disposal_state < PhysicalDisposalStateV1::CheckpointConfirmed
        {
            return Err(GovernanceError::SecureDisposalEvidenceRequired);
        }
        Ok(())
    }

    #[must_use]
    pub fn physical_erasure_independently_verified(&self) -> bool {
        self.physical_disposal_state == PhysicalDisposalStateV1::IndependentlyVerified
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AuthorityFenceV1 {
    pub version: u32,
    pub authority_epoch: u64,
    #[serde(serialize_with = "serialize_id")]
    pub owner_instance_id: StableId,
    pub checkpoint_sequence: u64,
    #[serde(serialize_with = "serialize_digest")]
    pub handoff_nonce: Digest32,
    pub storage_generation: u64,
    pub transport_generation: u64,
}

impl AuthorityFenceV1 {
    pub fn validate(&self) -> Result<(), GovernanceError> {
        if self.version != AUTHORITY_FENCE_VERSION_V1
            || self.authority_epoch == 0
            || self.checkpoint_sequence == 0
            || self.handoff_nonce.is_zero()
            || self.storage_generation == 0
            || self.transport_generation == 0
        {
            return Err(GovernanceError::InvalidAuthorityFence);
        }
        Ok(())
    }

    pub fn authorize_current(&self, presented: &Self) -> Result<(), GovernanceError> {
        self.validate()?;
        presented.validate()?;
        if self != presented {
            return Err(GovernanceError::StaleAuthorityFence);
        }
        Ok(())
    }

    pub fn validate_successor(&self, successor: &Self) -> Result<(), GovernanceError> {
        self.validate()?;
        successor.validate()?;
        if successor.authority_epoch <= self.authority_epoch
            || successor.checkpoint_sequence < self.checkpoint_sequence
            || successor.storage_generation <= self.storage_generation
            || successor.transport_generation <= self.transport_generation
            || successor.owner_instance_id == self.owner_instance_id
            || successor.handoff_nonce == self.handoff_nonce
        {
            return Err(GovernanceError::InvalidAuthoritySuccessor);
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-registry.authority-fence.v1".to_vec();
        bytes.extend_from_slice(&self.version.to_be_bytes());
        bytes.extend_from_slice(&self.authority_epoch.to_be_bytes());
        let owner = self.owner_instance_id.as_str().as_bytes();
        bytes.extend_from_slice(&u32::try_from(owner.len()).unwrap_or(u32::MAX).to_be_bytes());
        bytes.extend_from_slice(owner);
        bytes.extend_from_slice(&self.checkpoint_sequence.to_be_bytes());
        bytes.extend_from_slice(self.handoff_nonce.as_array());
        bytes.extend_from_slice(&self.storage_generation.to_be_bytes());
        bytes.extend_from_slice(&self.transport_generation.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GovernanceError {
    InvalidRetentionPolicy,
    InvalidRetentionDecision,
    SecureDisposalEvidenceRequired,
    InvalidAuthorityFence,
    StaleAuthorityFence,
    InvalidAuthoritySuccessor,
}

impl fmt::Display for GovernanceError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for GovernanceError {}

fn serialize_digest<S: Serializer>(digest: &Digest32, serializer: S) -> Result<S::Ok, S::Error> {
    serializer.serialize_str(&digest.to_string())
}

fn serialize_id<S: Serializer>(id: &StableId, serializer: S) -> Result<S::Ok, S::Error> {
    serializer.serialize_str(id.as_str())
}

fn serialize_optional_id<S: Serializer>(
    id: &Option<StableId>,
    serializer: S,
) -> Result<S::Ok, S::Error> {
    match id {
        Some(id) => serializer.serialize_some(id.as_str()),
        None => serializer.serialize_none(),
    }
}

#[cfg(test)]
#[path = "governance_tests.rs"]
mod tests;
