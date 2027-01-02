//! Opt-in typed retrieval transport. Recovery always makes a separate read-only call.
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::wire as projection;
use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdClient;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;

/// Binds an existing caller operation and allocates only transport correlation.
/// Not Clone and sent at most once. This token does not prove caller durability.
/// Retain recovery_query() before awaiting send if the future itself can be dropped.
pub struct PreparedCognitiveContextLearningRequestV2<'a> {
    client: &'a AgentdClient,
    request: AgentdRequest,
    recovery_query: wire::CognitiveRetrievalCommitQueryV2,
}

impl PreparedCognitiveContextLearningRequestV2<'_> {
    pub fn request(&self) -> &AgentdRequest {
        &self.request
    }
    pub fn recovery_query(&self) -> &wire::CognitiveRetrievalCommitQueryV2 {
        &self.recovery_query
    }

    /// Typed server failures remain Ok data carrying the original receipt.
    /// A transport failure retains the original request and recovery identity.
    pub async fn send(
        self,
    ) -> Result<wire::CognitiveContextWithLearningV2, CognitiveContextLearningTransportErrorV2>
    {
        let sent = self.client.send(self.request.clone()).await;
        let (result, unmatched_payload) = match sent {
            Ok(response) => match response.payload {
                AgentdPayload::CognitiveContextWithLearningV2(value)
                    if self.client.retrieval_response_key_matches(
                        &value.learning.key,
                        &self.recovery_query,
                    ) =>
                {
                    (Ok(value), None)
                }
                payload => (
                    Err(AgentdError::Protocol(
                        "typed retrieval reply did not match the original request".into(),
                    )),
                    Some(payload),
                ),
            },
            Err(error) => (Err(error), None),
        };
        result.map_err(|cause| CognitiveContextLearningTransportErrorV2 {
            cause,
            original_request: self.request,
            recovery_query: self.recovery_query,
            unmatched_payload,
        })
    }
}

/// No transport error is translated into absent/failed/not-dispatched.
#[derive(Debug)]
pub struct CognitiveContextLearningTransportErrorV2 {
    cause: AgentdError,
    original_request: AgentdRequest,
    recovery_query: wire::CognitiveRetrievalCommitQueryV2,
    unmatched_payload: Option<AgentdPayload>,
}

impl CognitiveContextLearningTransportErrorV2 {
    pub fn cause(&self) -> &AgentdError {
        &self.cause
    }
    pub fn original_request(&self) -> &AgentdRequest {
        &self.original_request
    }
    /// Unmatched data are retained as data, never authenticated as this request.
    pub fn unmatched_payload(&self) -> Option<&AgentdPayload> {
        self.unmatched_payload.as_ref()
    }
    pub fn recovery_query(&self) -> &wire::CognitiveRetrievalCommitQueryV2 {
        &self.recovery_query
    }
}

impl std::fmt::Display for CognitiveContextLearningTransportErrorV2 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "retrieval transport unresolved: {}", self.cause)
    }
}

impl std::error::Error for CognitiveContextLearningTransportErrorV2 {}

impl AgentdClient {
    /// The operation must come from the original caller intent and be retained.
    /// A new RPC/client, current head, clock or random recovery ID is not an operation.
    /// Caller attempt admission is separate; this method is not a recovery retry.
    pub fn prepare_cognitive_context_with_learning_v2(
        &self,
        operation_id: StableId,
        query: String,
        limit: u16,
        expected_ledger_binding_digest: Sha256Digest,
    ) -> Result<PreparedCognitiveContextLearningRequestV2<'_>, AgentdError> {
        let binding: Digest32 = expected_ledger_binding_digest
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid original retrieval ledger pin".into()))?;
        let key = RetrievalCommitQueryV2::for_request(
            self.expected_agent_id.clone(),
            self.spawn_generation,
            operation_id,
            binding,
            &query,
            limit,
        )
        .map_err(|_| AgentdError::Invalid("invalid bounded retrieval operation input".into()))?;
        let original_request_id = self.request_id();
        let recovery_query = wire::CognitiveRetrievalCommitQueryV2 {
            ledger_binding_digest: expected_ledger_binding_digest.clone(),
            original_body_generation: self.spawn_generation,
            operation_id: key.operation_id().to_string(),
            request_digest: Sha256Digest::parse(key.request_digest().to_string())
                .map_err(AgentdError::Invalid)?,
        };
        Ok(PreparedCognitiveContextLearningRequestV2 {
            client: self,
            request: AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: original_request_id,
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::CognitiveContextWithLearningV2 {
                    operation_id: key.operation_id().to_string(),
                    query,
                    limit,
                    expected_ledger_binding_digest,
                },
            },
            recovery_query,
        })
    }

    /// This never issues a context request, even when the owner reports NotObserved.
    /// The caller must already possess the original pin/body/operation/input identity.
    pub async fn cognitive_retrieval_commit_status_v2(
        &self,
        query: wire::CognitiveRetrievalCommitQueryV2,
    ) -> Result<wire::CognitiveRetrievalCommitStatusV2, AgentdError> {
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::CognitiveRetrievalCommitStatusV2 {
                    query: query.clone(),
                },
            })
            .await?;
        match response.payload {
            AgentdPayload::CognitiveRetrievalCommitStatusV2(value)
                if self.retrieval_response_key_matches(&value.learning.key, &query) =>
            {
                Ok(value)
            }
            _ => Err(AgentdError::Protocol(
                "typed retrieval history reply identity mismatch".into(),
            )),
        }
    }

    fn retrieval_response_key_matches(
        &self,
        key: &wire::RetrievalCommitKeyV2,
        query: &wire::CognitiveRetrievalCommitQueryV2,
    ) -> bool {
        let Ok(operation) = StableId::new(query.operation_id.clone()) else {
            return false;
        };
        let Ok(binding) = query.ledger_binding_digest.as_str().parse::<Digest32>() else {
            return false;
        };
        let Ok(request_digest) = query.request_digest.as_str().parse::<Digest32>() else {
            return false;
        };
        let Ok(expected) = RetrievalCommitQueryV2::new(
            self.expected_agent_id.clone(),
            query.original_body_generation,
            operation,
            binding,
            request_digest,
        ) else {
            return false;
        };
        *key == projection::key(&expected)
    }
}

#[cfg(test)]
#[path = "client_retrieval_identity_tests.rs"]
mod tests;

#[path = "client_retrieval_status.rs"]
mod status;
pub use status::PreparedCognitiveRetrievalCommitStatusV2;
