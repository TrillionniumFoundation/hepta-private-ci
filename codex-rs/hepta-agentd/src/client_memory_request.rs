//! Explicit run/revision routing on the existing bounded control client.

use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;

impl AgentdClient {
    /// Read using one already-approved run input. The full external CURRENT
    /// provider is still required; this does not bootstrap a first retrieval.
    pub async fn cognitive_context_for_run_v1(
        &self,
        run_id: String,
        expected_revision: u64,
        query: String,
        limit: u16,
    ) -> Result<crate::CognitiveContextSnapshot, AgentdError> {
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::CognitiveContextForRunV1 {
                    run_id,
                    expected_revision,
                    query,
                    limit,
                },
            })
            .await?
            .payload
        {
            AgentdPayload::CognitiveContext(snapshot) => Ok(snapshot),
            payload => unexpected(payload),
        }
    }

    /// Negotiated extension of final-use revalidation. The historical selector
    /// never replaces a later freshness check or a current Ledger-owner query.
    pub async fn acknowledge_cognitive_context_for_run_v1(
        &self,
        run_id: String,
        expected_revision: u64,
        snapshot: &crate::CognitiveContextSnapshot,
    ) -> Result<crate::CognitiveContextAcknowledgmentV1, AgentdError> {
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::CognitiveContextAcknowledgeForRunV1 {
                    run_id,
                    expected_revision,
                    snapshot_digest: snapshot.snapshot_digest.clone(),
                    read_digest: snapshot.read_digest.clone(),
                    omitted_records: snapshot.omitted_records,
                    items: snapshot.items.clone(),
                    plan: snapshot.plan.clone(),
                },
            })
            .await?;
        match response.payload {
            AgentdPayload::CognitiveContextAcknowledgedV1(acknowledgment) => {
                acknowledgment.validate().map_err(AgentdError::Protocol)?;
                if acknowledgment
                    .retrieval_assignment
                    .as_ref()
                    .is_some_and(|selector| {
                        selector.owner_agent_id != self.expected_agent_id
                            || selector.owner_generation != self.spawn_generation
                    })
                {
                    return Err(AgentdError::Protocol(
                        "retrieval ACK came from another Agent generation".to_string(),
                    ));
                }
                Ok(acknowledgment)
            }
            payload => unexpected(payload),
        }
    }
}
