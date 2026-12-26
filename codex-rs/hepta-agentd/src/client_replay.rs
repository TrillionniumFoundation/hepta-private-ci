//! Explicit Replay control through the existing bounded owner socket.

use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::SharedReplayAcknowledgementV1;
use crate::SharedReplayGrantRequestV1;
use crate::SharedReplayMutationV1;
use crate::SharedReplayRevokeRequestV1;

impl AgentdClient {
    /// Explicit operator request; never called automatically by capture or tools.
    /// A transport error may follow a commit. Retry only the exact original
    /// request and CAS predecessor; do not extend expiry or invent a new grant.
    pub async fn memory_replay_grant(
        &self,
        request: SharedReplayGrantRequestV1,
    ) -> Result<SharedReplayAcknowledgementV1, AgentdError> {
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::MemoryReplayGrant { request },
            })
            .await?
            .payload
        {
            AgentdPayload::MemoryReplayAcknowledged(ack)
                if ack.mutation == SharedReplayMutationV1::Granted =>
            {
                Ok(ack)
            }
            payload => unexpected(payload),
        }
    }

    /// Cold withdrawal uses an explicit policy revision, never a reconstructed
    /// live use. Acknowledgement does not claim removal of learned parameters.
    pub async fn memory_replay_revoke(
        &self,
        request: SharedReplayRevokeRequestV1,
    ) -> Result<SharedReplayAcknowledgementV1, AgentdError> {
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::MemoryReplayRevoke { request },
            })
            .await?
            .payload
        {
            AgentdPayload::MemoryReplayAcknowledged(ack)
                if ack.mutation == SharedReplayMutationV1::Revoked =>
            {
                Ok(ack)
            }
            payload => unexpected(payload),
        }
    }
}
