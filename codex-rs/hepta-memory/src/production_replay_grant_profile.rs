//! Complete, authority-free proposals for a fresh Replay-grant operation.
//! A host issuer must approve these fields, not blindly sign their digest.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use sqlx::Row;

use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use crate::CognitiveScope;
use crate::CognitiveStoreError;
use crate::FederationConsumerAccess;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::StableMemoryId;
use crate::cognitive_store::unavailable;

pub(super) const DESTINATION: &str = "cognitive.store.replay-grant.v1";
pub(super) const PROFILE: &str = "hepta.cognitive.replay-grant.operation.v1";

/// Unsigned data. Owner/source fields are derived from the actual writer and
/// immutable Memory revision; the other fields describe the requested consent.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ReplayGrantProposalV1 {
    pub profile: String,
    pub owner_agent_id: AgentId,
    pub memory_id: String,
    pub memory_revision: u64,
    pub content_sha256: Sha256Digest,
    pub source_scope_kind: String,
    pub source_workspace_sha256: Option<Sha256Digest>,
    pub consumer_agent_id: AgentId,
    pub consumer_workspace_sha256: Sha256Digest,
    pub parameter_scope: String,
    pub artifact_consumer_id: AgentId,
    pub policy_expires_at_unix_seconds: i64,
    pub expected_policy_revision: u64,
}

impl ReplayGrantProposalV1 {
    /// Stable identity available before any operation/nonce is consumed.
    pub fn operation_id(&self) -> Result<String, CognitiveStoreError> {
        Ok(self.intent()?.operation_id().as_str().into())
    }

    pub(super) fn request(&self) -> Result<SharedExperienceGrantV1, CognitiveStoreError> {
        if self.profile != PROFILE
            || self.memory_revision == 0
            || self.expected_policy_revision >= 1024
            || self.policy_expires_at_unix_seconds <= 0
        {
            return Err(CognitiveStoreError::Invalid(
                "Replay proposal profile/bounds".into(),
            ));
        }
        self.source_scope()?;
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: self.parameter_scope.clone(),
            artifact_consumer: self.artifact_consumer_id.clone(),
        };
        purpose.parts()?;
        Ok(SharedExperienceGrantV1 {
            memory_id: StableMemoryId::parse(&self.memory_id)
                .map_err(CognitiveStoreError::Invalid)?,
            memory_revision: self.memory_revision,
            consumer: FederationConsumerAccess::new(
                self.consumer_agent_id.clone(),
                self.consumer_workspace_sha256.clone(),
            ),
            purpose,
            expires_at_unix_seconds: self.policy_expires_at_unix_seconds,
        })
    }

    pub(super) fn source_scope(&self) -> Result<CognitiveScope, CognitiveStoreError> {
        CognitiveScope::parse(
            &self.source_scope_kind,
            self.source_workspace_sha256
                .as_ref()
                .map(|v| v.as_str().into()),
        )
        .map_err(CognitiveStoreError::Invalid)
    }

    pub(super) fn intent(&self) -> Result<OperationIntentV1, CognitiveStoreError> {
        self.request()?;
        let payload = serde_json::to_vec(self).map_err(unavailable)?;
        if payload.len() > 4096 {
            return Err(CognitiveStoreError::Invalid(
                "Replay proposal exceeds 4096 bytes".into(),
            ));
        }
        let digest = Digest32::of_bytes(&payload);
        let mut scope = b"hepta.cognitive.replay-grant.scope.v1\0".to_vec();
        scope.extend_from_slice(&payload);
        OperationIntentV1::new(
            StableId::new(format!("replay-grant.{digest}")).map_err(unavailable)?,
            StableId::new(self.owner_agent_id.as_str()).map_err(unavailable)?,
            StableId::new(DESTINATION).map_err(unavailable)?,
            digest,
            Digest32::of_bytes(&scope),
            Generation::new(self.expected_policy_revision + 1).map_err(unavailable)?,
            /*expected_predecessor*/ None,
        )
        .map_err(unavailable)
    }

    pub(super) async fn from_owner(
        writer: &ProductionDurableWriter,
        request: &SharedExperienceGrantV1,
        expected_policy_revision: u64,
    ) -> Result<Self, CognitiveStoreError> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = &request.purpose
        else {
            return Err(CognitiveStoreError::Invalid(
                "Replay capability cannot issue Recall grants".into(),
            ));
        };
        let row = sqlx::query("SELECT scope_kind,workspace_sha256,content_sha256 FROM memory_revisions WHERE memory_id=? AND revision=? AND owner_agent_id=?")
            .bind(request.memory_id.as_str()).bind(i64::try_from(request.memory_revision).map_err(unavailable)?)
            .bind(writer.owner_agent_id().as_str()).fetch_optional(&writer.store.pool).await.map_err(unavailable)?
            .ok_or_else(|| CognitiveStoreError::AccessDenied("actual owner Memory revision unavailable".into()))?;
        let proposal = Self {
            profile: PROFILE.into(),
            owner_agent_id: writer.owner_agent_id().clone(),
            memory_id: request.memory_id.as_str().into(),
            memory_revision: request.memory_revision,
            content_sha256: Sha256Digest::parse(
                row.try_get::<String, _>("content_sha256")
                    .map_err(unavailable)?,
            )
            .map_err(CognitiveStoreError::Corrupt)?,
            source_scope_kind: row.try_get("scope_kind").map_err(unavailable)?,
            source_workspace_sha256: row
                .try_get::<Option<String>, _>("workspace_sha256")
                .map_err(unavailable)?
                .map(Sha256Digest::parse)
                .transpose()
                .map_err(CognitiveStoreError::Corrupt)?,
            consumer_agent_id: request.consumer.agent_id().clone(),
            consumer_workspace_sha256: request.consumer.workspace_sha256().clone(),
            parameter_scope: parameter_scope.clone(),
            artifact_consumer_id: artifact_consumer.clone(),
            policy_expires_at_unix_seconds: request.expires_at_unix_seconds,
            expected_policy_revision,
        };
        proposal.intent()?;
        Ok(proposal)
    }
}

pub(super) fn decode_request(
    writer: &ProductionDurableWriter,
    request: &ProductionDispatchRequest,
) -> Result<ReplayGrantProposalV1, CognitiveStoreError> {
    if request.payload_json.len() > 4096 {
        return Err(CognitiveStoreError::Invalid(
            "Replay payload capacity".into(),
        ));
    }
    let proposal: ReplayGrantProposalV1 =
        serde_json::from_str(&request.payload_json).map_err(unavailable)?;
    let intent = proposal.intent()?;
    if proposal.owner_agent_id != *writer.owner_agent_id()
        || request.topic != PROFILE
        || request.operation_destination_id != DESTINATION
        || request.operation_subject_id != writer.owner_agent_id().as_str()
        || request.idempotency_key != request.occurrence_key
        || intent.operation_id().as_str() != request.occurrence_key
        || intent.payload_digest().to_string() != request.payload_sha256.as_str()
        || intent.scope_digest().to_string() != request.operation_scope_sha256.as_str()
        || intent.semantic_digest().to_string() != request.operation_semantic_sha256.as_str()
        || intent.policy_generation().get() != request.operation_policy_generation
        || request.expected_predecessor_sha256.is_some()
        || serde_json::to_string(&proposal).map_err(unavailable)? != request.payload_json
    {
        return Err(CognitiveStoreError::Conflict(
            "Replay operation binding".into(),
        ));
    }
    Ok(proposal)
}
