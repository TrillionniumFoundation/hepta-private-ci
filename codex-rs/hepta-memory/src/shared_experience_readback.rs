//! Content-free historical observations for reopening the original source owner.
//! A decoded readback is untrusted data, never a source-use or ModelUpdate token.

use std::io::Write;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::FederationConsumerAccess;
use crate::cognitive_store::unavailable;

use super::MAX_POLICY_REVISIONS;
use super::SharedExperiencePurposeV1;
use super::SharedExperienceUseV1;
use super::now;

const READBACK_SCHEMA_VERSION: u32 = 1;
/// Maximum encoded historical readback size, checked before decoding any field.
pub const MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1: usize = 512;

/// Bounded historical pin for one complete owner-produced observation. Persist
/// these bytes in the caller's original record; this type does not make that
/// record durable or attest its origin. Only `read_shared_experience_pinned`
/// can return a current use after reading the actual source owner again.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedExperienceReadbackV1(ReadbackWireV1);

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct ReadbackWireV1 {
    schema_version: u32,
    owner_id: AgentId,
    policy_id: Sha256Digest,
    policy_revision: u64,
    observed_use_sha256: Sha256Digest,
}

impl SharedExperienceReadbackV1 {
    /// Encode observations only: no Memory text, authenticated consumer handle,
    /// source-use capability or model-update permission is serialized.
    pub fn to_bytes(&self) -> Result<Vec<u8>, CognitiveStoreError> {
        let bytes = serde_json::to_vec(&self.0).map_err(unavailable)?;
        if bytes.len() > MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1 {
            return Err(CognitiveStoreError::Invalid(
                "shared experience readback exceeds byte bound".into(),
            ));
        }
        Ok(bytes)
    }

    /// Decode a bounded assertion. Unknown/duplicate fields, other versions,
    /// invalid identities and trailing non-whitespace are rejected. Decoding cannot
    /// create `SharedExperienceUseV1`; independently authenticated consumer and
    /// exact purpose are still required by the original owner read.
    pub fn from_bytes(bytes: &[u8]) -> Result<Self, CognitiveStoreError> {
        if bytes.len() > MAX_SHARED_EXPERIENCE_READBACK_BYTES_V1 {
            return Err(CognitiveStoreError::Invalid(
                "shared experience readback exceeds byte bound".into(),
            ));
        }
        let wire: ReadbackWireV1 = serde_json::from_slice(bytes).map_err(|_| {
            CognitiveStoreError::Invalid("invalid shared experience readback".into())
        })?;
        if wire.schema_version != READBACK_SCHEMA_VERSION
            || wire.policy_revision == 0
            || wire.policy_revision > MAX_POLICY_REVISIONS as u64
            || Sha256Digest::parse(wire.policy_id.as_str()).is_err()
            || Sha256Digest::parse(wire.observed_use_sha256.as_str()).is_err()
        {
            return Err(CognitiveStoreError::Invalid(
                "invalid shared experience readback".into(),
            ));
        }
        Ok(Self(wire))
    }
}

impl SharedExperienceUseV1 {
    /// Pin the complete observation, including its consumer, purpose, expiry
    /// and full Memory record. The source-support digest keeps its separate
    /// meaning and is never substituted for this observation commitment.
    pub fn readback(&self) -> Result<SharedExperienceReadbackV1, CognitiveStoreError> {
        // Exhaustive destructuring makes new receipt fields an explicit binding
        // obligation. The v1 digest binds the serialized Memory record,
        // including content, scope, validity, predecessor and citations.
        let Self {
            policy_id,
            policy_revision,
            owner_id,
            consumer,
            purpose,
            expires_at_unix_seconds,
            memory,
        } = self;
        let mut hash = ObservationHasher(Sha256::new());
        serde_json::to_writer(
            &mut hash,
            &(
                "hepta.shared-experience.observed-use.v1",
                policy_id,
                policy_revision,
                owner_id,
                consumer.agent_id(),
                consumer.workspace_sha256(),
                purpose.parts()?,
                expires_at_unix_seconds,
                memory,
            ),
        )
        .map_err(unavailable)?;
        Ok(SharedExperienceReadbackV1(ReadbackWireV1 {
            schema_version: READBACK_SCHEMA_VERSION,
            owner_id: owner_id.clone(),
            policy_id: policy_id.clone(),
            policy_revision: *policy_revision,
            observed_use_sha256: Sha256Digest::from_sha256_output(hash.0.finalize()),
        }))
    }
}

impl CognitiveStore {
    /// Read current policy and source through the original owner, then require
    /// the complete historical pin. Consumer identity and exact purpose come
    /// from the host's authenticated context, never from the decoded readback.
    /// Constructing `FederationConsumerAccess` itself does not authenticate it.
    ///
    /// This is a source read at this boundary, not a lock across training, a
    /// durable training admission, a ModelUpdate lease or permission to adopt
    /// a candidate. Later use boundaries must revalidate with the owner again.
    pub async fn read_shared_experience_pinned(
        &self,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
        expected: &SharedExperienceReadbackV1,
    ) -> Result<SharedExperienceUseV1, CognitiveStoreError> {
        if expected.0.owner_id != *self.owner_agent_id() {
            return Err(CognitiveStoreError::AccessDenied(
                "wrong shared source owner".into(),
            ));
        }
        let current = self
            .read_shared_experience(consumer, &expected.0.policy_id, purpose)
            .await?;
        if current.readback()? != *expected {
            return Err(CognitiveStoreError::Conflict(
                "shared use binding changed".into(),
            ));
        }
        current.revalidate_time_window(now()?)?;
        Ok(current)
    }
}

// Hash the bounded owner record without retaining another copy of its content.
struct ObservationHasher(Sha256);

impl Write for ObservationHasher {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0.update(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
#[path = "shared_experience_readback_tests.rs"]
mod tests;
