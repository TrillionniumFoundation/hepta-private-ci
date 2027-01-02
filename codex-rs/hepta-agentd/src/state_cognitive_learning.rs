//! Versioned control consumers for typed retrieval facts; no additional owner.
use std::sync::Arc;

use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdResponse;
use crate::cognitive_context::CognitiveContextError;
use crate::cognitive_retrieval_learning::RetrievalCommitProgressV2;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::wire as projection;

use super::AgentdState;
use super::poisoned_state;
use super::require_cognitive_control_ready;

enum RetrievalPermission {
    NewContext,
    HistoricalRead,
}

impl AgentdState {
    fn retrieval_permission(
        &self,
        spawn_generation: u64,
        permission: RetrievalPermission,
    ) -> Result<u64, AgentdError> {
        if spawn_generation != self.identity.spawn_generation {
            return Err(AgentdError::GenerationFenced(
                "retrieval control spawn mismatch".into(),
            ));
        }
        // refresh_generation may mark_fenced/begin_drain; no runtime guard is held.
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        match permission {
            RetrievalPermission::NewContext => require_cognitive_control_ready(
                runtime.lifecycle,
                runtime.app_server_ready,
                runtime.critical_stores_ready,
                runtime.revocation_ready,
                runtime.required_ports_ready,
                runtime.admission_open,
                runtime.fenced,
            )?,
            RetrievalPermission::HistoricalRead => {
                if !matches!(
                    runtime.lifecycle,
                    AgentLifecycle::Running | AgentLifecycle::Draining
                ) || runtime.fenced
                    || !runtime.critical_stores_ready
                    || !runtime.revocation_ready
                {
                    return Err(AgentdError::GenerationFenced(
                        "retrieval history requires the current serving owner".into(),
                    ));
                }
            }
        }
        Ok(runtime.current_generation)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) async fn cognitive_context_with_learning_v2(
        &self,
        request_id: u64,
        spawn_generation: u64,
        operation_id: String,
        query: String,
        limit: u16,
        expected_binding: Sha256Digest,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        let binding: Digest32 = expected_binding
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid retrieval ledger binding".into()))?;
        let operation_id = StableId::new(operation_id)
            .map_err(|_| AgentdError::Invalid("invalid original retrieval operation".into()))?;
        let key = RetrievalCommitQueryV2::for_request(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            operation_id,
            binding,
            &query,
            limit,
        )
        .map_err(|_| AgentdError::Invalid("invalid bounded retrieval input".into()))?;
        let initial = RetrievalCommitProgressV2::new(key.clone(), request_id);
        let generation =
            match self.retrieval_permission(spawn_generation, RetrievalPermission::NewContext) {
                Ok(generation) => generation,
                Err(_) => {
                    return self.context_learning_response(
                        request_id,
                        self.retrieval_response_generation(self.identity.spawn_generation),
                        None,
                        &initial,
                        Some(wire::CognitiveLearningFailureV2::CurrentPermission),
                    );
                }
            };
        let store = self.cognitive.lock().map_err(poisoned_state)?.clone();
        let (Some(store), Some(provider), Some(sink)) = (
            store,
            self.cognitive_retrieval_context.get(),
            self.cognitive_retrieval_learning.get(),
        ) else {
            return self.context_learning_response(
                request_id,
                generation,
                None,
                &initial,
                Some(wire::CognitiveLearningFailureV2::OwnerUnavailable),
            );
        };
        let (result, progress, append_failure) =
            crate::cognitive_context::read_with_learning_receipt_and_execution(
                &self.context_plans,
                &store.read_store,
                key,
                request_id,
                &query,
                limit,
                self.cognitive_ranker.get(),
                provider,
                sink,
                execution,
            )
            .await
            .into_parts();
        let current = self.retrieval_permission(spawn_generation, RetrievalPermission::NewContext);
        let failure = match &current {
            Err(_) => Some(wire::CognitiveLearningFailureV2::CurrentPermission),
            Ok(_) => append_failure.as_ref().map(projection::failure),
        };
        let (context, failure) = match result {
            Ok(snapshot) if failure.is_none() => (Some(snapshot), None),
            Ok(_) => (None, failure),
            Err(error) => {
                if let CognitiveContextError::Store(error) = error {
                    // Preserve legacy invalidation/fencing. Its outer error must
                    // not erase the already-known original append facts.
                    let _ = self.cognitive_error_response(request_id, generation, error);
                }
                (
                    None,
                    failure.or(Some(wire::CognitiveLearningFailureV2::ContextUnavailable)),
                )
            }
        };
        self.context_learning_response(
            request_id,
            current.unwrap_or_else(|_| self.retrieval_response_generation(generation)),
            context,
            &progress,
            failure,
        )
    }

    pub(super) async fn cognitive_retrieval_commit_status_v2(
        &self,
        request_id: u64,
        spawn_generation: u64,
        query: wire::CognitiveRetrievalCommitQueryV2,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        let request_work = self.context_plans.begin_execution(execution);
        let key = self.retrieval_commit_key(
            query.original_body_generation,
            query.operation_id,
            query.ledger_binding_digest,
            query.request_digest,
        )?;
        let mut observation = wire::RetrievalCommitObservationV2 {
            key: projection::key(&key),
            evidence: wire::RetrievalCommitEvidenceV2::Unavailable,
        };
        let generation = match self
            .retrieval_permission(spawn_generation, RetrievalPermission::HistoricalRead)
        {
            Ok(generation) => generation,
            Err(_) => {
                return self.retrieval_status_response(
                    request_id,
                    self.retrieval_response_generation(self.identity.spawn_generation),
                    observation,
                    Some(wire::CognitiveLearningFailureV2::CurrentPermission),
                );
            }
        };
        let Some(sink) = self.cognitive_retrieval_learning.get().map(Arc::clone) else {
            return self.retrieval_status_response(
                request_id,
                generation,
                observation,
                Some(wire::CognitiveLearningFailureV2::OwnerUnavailable),
            );
        };
        // No constructor, append, retrieval, ranker, context lease or dispatch
        // is reachable from this read-only closure over the existing owner.
        let observed = sink
            .recover_retrieval_commit_with_work(&self.context_plans, &request_work, execution, &key)
            .await;
        let current =
            self.retrieval_permission(spawn_generation, RetrievalPermission::HistoricalRead);
        let failure = if current.is_err() {
            // A read cannot release newly inspected history after permission is
            // lost. The caller still retains its original query key.
            Some(wire::CognitiveLearningFailureV2::CurrentPermission)
        } else {
            match observed {
                Ok(Some(row)) => {
                    observation.evidence = projection::observed(&row, false);
                    None
                }
                Ok(None) => {
                    observation.evidence = wire::RetrievalCommitEvidenceV2::NotObserved;
                    None
                }
                Err(_) => Some(wire::CognitiveLearningFailureV2::RecoveryUnavailable),
            }
        };
        self.retrieval_status_response(
            request_id,
            current.unwrap_or_else(|_| self.retrieval_response_generation(generation)),
            observation,
            failure,
        )
    }

    // A response may report the last observed epoch with a denial; this read
    // neither refreshes authority nor converts a failed check into permission.
    fn retrieval_response_generation(&self, fallback: u64) -> u64 {
        self.runtime
            .lock()
            .map_or(fallback, |runtime| runtime.current_generation)
    }

    fn retrieval_commit_key(
        &self,
        body_generation: u64,
        operation_id: String,
        expected_binding: Sha256Digest,
        request_digest: Sha256Digest,
    ) -> Result<RetrievalCommitQueryV2, AgentdError> {
        let binding: Digest32 = expected_binding
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid retrieval ledger binding".into()))?;
        let operation_id = StableId::new(operation_id)
            .map_err(|_| AgentdError::Invalid("invalid original retrieval operation".into()))?;
        let request_digest = request_digest
            .as_str()
            .parse()
            .map_err(|_| AgentdError::Invalid("invalid original retrieval input digest".into()))?;
        RetrievalCommitQueryV2::new(
            self.identity.agent_id.clone(),
            body_generation,
            operation_id,
            binding,
            request_digest,
        )
        .map_err(|_| AgentdError::Invalid("invalid original retrieval identity".into()))
    }

    fn context_learning_response(
        &self,
        request_id: u64,
        generation: u64,
        context: Option<crate::CognitiveContextSnapshot>,
        progress: &RetrievalCommitProgressV2,
        failure: Option<wire::CognitiveLearningFailureV2>,
    ) -> Result<AgentdResponse, AgentdError> {
        self.response_with_payload(
            request_id,
            generation,
            AgentdPayload::CognitiveContextWithLearningV2(wire::CognitiveContextWithLearningV2 {
                context,
                learning: projection::progress(progress),
                failure,
            }),
        )
    }

    fn retrieval_status_response(
        &self,
        request_id: u64,
        generation: u64,
        learning: wire::RetrievalCommitObservationV2,
        failure: Option<wire::CognitiveLearningFailureV2>,
    ) -> Result<AgentdResponse, AgentdError> {
        self.response_with_payload(
            request_id,
            generation,
            AgentdPayload::CognitiveRetrievalCommitStatusV2(
                wire::CognitiveRetrievalCommitStatusV2 { learning, failure },
            ),
        )
    }
}
