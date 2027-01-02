//! Prepare the exact read-only history request before transport I/O.
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::super::AgentdClient;
use super::CognitiveContextLearningTransportErrorV2;
use super::wire;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;

/// Non-cloneable transport correlation for an already-retained original
/// operation. The host may persist request() before its one read-only send.
pub struct PreparedCognitiveRetrievalCommitStatusV2<'a> {
    client: &'a AgentdClient,
    request: AgentdRequest,
    query: wire::CognitiveRetrievalCommitQueryV2,
}

impl PreparedCognitiveRetrievalCommitStatusV2<'_> {
    pub fn request(&self) -> &AgentdRequest {
        &self.request
    }
    pub fn recovery_query(&self) -> &wire::CognitiveRetrievalCommitQueryV2 {
        &self.query
    }

    pub async fn send(
        self,
    ) -> Result<wire::CognitiveRetrievalCommitStatusV2, CognitiveContextLearningTransportErrorV2>
    {
        let result = self.client.send(self.request.clone()).await;
        let (cause, unmatched_payload) = match result {
            Ok(response) => match response.payload {
                AgentdPayload::CognitiveRetrievalCommitStatusV2(value)
                    if self
                        .client
                        .retrieval_response_key_matches(&value.learning.key, &self.query) =>
                {
                    return Ok(value);
                }
                payload => (
                    AgentdError::Protocol(
                        "typed retrieval status did not match the original operation".into(),
                    ),
                    Some(payload),
                ),
            },
            Err(error) => (error, None),
        };
        Err(CognitiveContextLearningTransportErrorV2 {
            cause,
            original_request: self.request,
            recovery_query: self.query,
            unmatched_payload,
        })
    }
}

impl AgentdClient {
    /// Allocate only the current RPC correlation. The original pin, body,
    /// operation and input digest are retained unchanged; no retrieval occurs.
    pub fn prepare_cognitive_retrieval_commit_status_v2(
        &self,
        query: wire::CognitiveRetrievalCommitQueryV2,
    ) -> Result<PreparedCognitiveRetrievalCommitStatusV2<'_>, AgentdError> {
        let operation = StableId::new(query.operation_id.clone())
            .map_err(|_| AgentdError::Invalid("invalid original retrieval operation".into()))?;
        let binding: Digest32 = query
            .ledger_binding_digest
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid original retrieval ledger".into()))?;
        let request_digest: Digest32 = query
            .request_digest
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid original retrieval input".into()))?;
        RetrievalCommitQueryV2::new(
            self.expected_agent_id.clone(),
            query.original_body_generation,
            operation,
            binding,
            request_digest,
        )
        .map_err(|_| AgentdError::Invalid("invalid original retrieval identity".into()))?;
        Ok(PreparedCognitiveRetrievalCommitStatusV2 {
            client: self,
            request: AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::CognitiveRetrievalCommitStatusV2 {
                    query: query.clone(),
                },
            },
            query,
        })
    }
}
