//! Replay consent at the existing authenticated local-operator control boundary.
//! No production writer lease, provider Allow, or Recall grant implies consent.

use super::AgentdState;
use crate::MemoryFederationScopeKind;
use crate::SharedReplayAcknowledgementV1;
use crate::SharedReplayGrantRequestV1;
use crate::SharedReplayMutationV1;
use crate::SharedReplayRevokeRequestV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_memory::workspace_binding_digest;

impl AgentdState {
    pub(super) async fn grant_shared_replay(
        &self,
        store: &CognitiveStore,
        request: SharedReplayGrantRequestV1,
        admitted_generation: u64,
    ) -> Result<SharedReplayAcknowledgementV1, CognitiveStoreError> {
        if !cfg!(unix) {
            return Err(CognitiveStoreError::Invalid(
                "Replay control requires an authenticated Unix peer".into(),
            ));
        }
        if store.owner_agent_id() != &self.identity.agent_id {
            return Err(CognitiveStoreError::AccessDenied(
                "Replay control owner mismatch".into(),
            ));
        }
        if request.artifact_consumer != request.consumer_agent_id {
            return Err(CognitiveStoreError::Invalid(
                "Replay profile requires the same source and artifact consumer".into(),
            ));
        }
        let consumer = self
            .registry
            .load_agent(&request.consumer_agent_id)
            .map_err(|_| {
                CognitiveStoreError::Invalid("Replay consumer is not currently registered".into())
            })?;
        let workspace = workspace_binding_digest(consumer.manifest.workspace.as_path());
        if workspace != request.consumer_workspace_sha256 {
            return Err(CognitiveStoreError::Invalid(
                "Replay consumer workspace changed".into(),
            ));
        }
        let access = match request.owner_scope {
            MemoryFederationScopeKind::AgentPrivate => {
                CognitiveAccess::agent_private(self.identity.agent_id.clone())
            }
            MemoryFederationScopeKind::WorkspacePrivate => CognitiveAccess::workspace_private(
                self.identity.agent_id.clone(),
                workspace_binding_digest(&self.identity.workspace),
            ),
        };
        let memory_id =
            StableMemoryId::parse(request.memory_id).map_err(CognitiveStoreError::Invalid)?;
        let memory = store.latest_memory(&access, &memory_id).await?;
        let expected_scope = match request.owner_scope {
            MemoryFederationScopeKind::AgentPrivate => CognitiveScope::AgentPrivate,
            MemoryFederationScopeKind::WorkspacePrivate => CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace_binding_digest(&self.identity.workspace),
            },
        };
        if memory.scope != expected_scope {
            return Err(CognitiveStoreError::Conflict(
                "Replay source scope differs from consent".into(),
            ));
        }
        if memory.id.revision != request.memory_revision
            || memory.content_sha256 != request.content_sha256
        {
            return Err(CognitiveStoreError::Conflict(
                "Replay source revision/content differs from consent".into(),
            ));
        }
        // grant_shared_experience rereads the source in its own BEGIN IMMEDIATE
        // transaction. Memory revision content and scope are immutable.
        let admitted = store
            .grant_shared_experience(
                &access,
                &SharedExperienceGrantV1 {
                    memory_id,
                    memory_revision: request.memory_revision,
                    consumer: FederationConsumerAccess::new(request.consumer_agent_id, workspace),
                    purpose: SharedExperiencePurposeV1::Replay {
                        parameter_scope: request.parameter_scope,
                        artifact_consumer: request.artifact_consumer,
                    },
                    expires_at_unix_seconds: request.expires_at_unix_seconds,
                },
                request.expected_policy_revision,
            )
            .await?;
        Ok(self.replay_acknowledgement(
            admitted.policy_id().clone(),
            admitted.policy_revision(),
            SharedReplayMutationV1::Granted,
            admitted_generation,
        ))
    }

    pub(super) async fn revoke_shared_replay(
        &self,
        store: &CognitiveStore,
        request: SharedReplayRevokeRequestV1,
        admitted_generation: u64,
    ) -> Result<SharedReplayAcknowledgementV1, CognitiveStoreError> {
        if !cfg!(unix) {
            return Err(CognitiveStoreError::Invalid(
                "Replay control requires an authenticated Unix peer".into(),
            ));
        }
        if store.owner_agent_id() != &self.identity.agent_id {
            return Err(CognitiveStoreError::AccessDenied(
                "Replay control owner mismatch".into(),
            ));
        }
        let access = match request.owner_scope {
            MemoryFederationScopeKind::AgentPrivate => {
                CognitiveAccess::agent_private(self.identity.agent_id.clone())
            }
            MemoryFederationScopeKind::WorkspacePrivate => CognitiveAccess::workspace_private(
                self.identity.agent_id.clone(),
                workspace_binding_digest(&self.identity.workspace),
            ),
        };
        let revision = store
            .revoke_shared_replay_policy(
                &access,
                &request.policy_id,
                request.expected_policy_revision,
            )
            .await?;
        Ok(self.replay_acknowledgement(
            request.policy_id,
            revision,
            SharedReplayMutationV1::Revoked,
            admitted_generation,
        ))
    }

    fn replay_acknowledgement(
        &self,
        policy_id: Sha256Digest,
        revision: u64,
        mutation: SharedReplayMutationV1,
        admitted_generation: u64,
    ) -> SharedReplayAcknowledgementV1 {
        // Preserve the known commit even if a later generation/readiness cut
        // fails. This acknowledgement never substitutes for a current use.
        let current = self.fence_after_durable_change().is_ok()
            && self.runtime.lock().is_ok_and(|runtime| {
                runtime.current_generation == admitted_generation
                    && runtime.admission_open
                    && !runtime.fenced
            });
        SharedReplayAcknowledgementV1 {
            policy_id,
            policy_revision: revision,
            mutation,
            owner_generation_current: current,
        }
    }
}

#[cfg(all(test, unix))]
#[path = "state_replay_control_tests.rs"]
mod tests;
