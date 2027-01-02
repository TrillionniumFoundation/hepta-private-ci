//! Explicit run selection for subsequent Memory reads. The old control route
//! and startup provider are unchanged; no "latest run" or ambient input exists.

use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdObservedObjectiveInputV1;
use crate::AgentdResponse;
use crate::CurrentMemoryRequestSourceV1;
use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalRequestV1;
use crate::cognitive_request_context::RequestBoundRetrievalContext;

use super::AgentdState;
use super::poisoned_state;
use super::run_error;

impl AgentdState {
    pub(super) fn observed_prepared_memory_input(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<Option<AgentdObservedObjectiveInputV1>, AgentdError> {
        let Some(owner) = self.objective_input_owner.get() else {
            return Ok(None);
        };
        owner.require_identity(&self.identity)?;
        let observed = owner.get(&record.snapshot.run_id)?;
        if observed
            .as_ref()
            .is_some_and(|value| value.record() != record)
        {
            return Err(unavailable(
                "prepared input differs from the published ObjectiveStart",
            ));
        }
        // Observation is optional and bounded. A capacity refusal cannot change
        // ordinary startup/admission, but supplies no approved Memory input.
        Ok(observed)
    }

    pub(crate) fn read_approved_memory_request(
        &self,
        run_id: &str,
        expected_revision: u64,
    ) -> Result<MemoryRetrievalRequestV1, AgentdError> {
        let run_id = StableId::new(run_id).map_err(|error| unavailable(&error.to_string()))?;
        let owner = self
            .objective_input_owner
            .get()
            .ok_or_else(|| unavailable("no ObjectiveStart observation owner is attached"))?;
        owner.require_identity(&self.identity)?;
        let observed = owner
            .get(&run_id)?
            .ok_or_else(|| unavailable("the exact ObjectiveStart observation is unavailable"))?;
        let now_ms = self.require_current_run_start(observed.record())?;
        // Match the existing durable RunStart -> runtime projection exactly.
        let objective_deadline_ms = observed
            .record()
            .admission
            .deadline_unix_micros
            .checked_add(999)
            .map(|value| value / 1_000)
            .ok_or_else(|| unavailable("the published objective deadline overflowed"))?;
        if objective_deadline_ms <= now_ms {
            return Err(unavailable("the published objective deadline elapsed"));
        }
        let input = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .current_memory_input(now_ms, run_id.as_str(), expected_revision)
            .map_err(run_error)?;
        let published = &observed.record().snapshot;
        if observed.owner() != &self.identity.agent_id
            || observed.generation() != self.identity.spawn_generation
            || input.snapshot.run_id != published.run_id.as_str()
            || input.snapshot.objective_digest != published.objective_digest.to_string()
            || input.snapshot.authority_epoch != published.authority_epoch
            || input.snapshot.generation != published.generation
            || input.snapshot.fence_digest != published.fence_digest.to_string()
            || input.approval.publication_sequence != observed.publication_sequence()
            || input.approval.record_digest != observed.record_digest()
            || input.approval.chain_digest != observed.chain_digest()
            || input.approval.observation_digest != observed.observation_digest()
        {
            return Err(unavailable(
                "run input and durable ObjectiveStart are not the same publication",
            ));
        }
        // Do not hold either owner mutex while reading another authority. A
        // removed observation, changed revision, expired grant or reused run ID
        // cannot survive this second read or a later asynchronous revalidation.
        let observed_after = owner.get(&run_id)?;
        let final_now = self
            .require_current_run_start(observed.record())?
            .max(now_ms);
        if observed_after.as_ref() != Some(&observed) || objective_deadline_ms <= final_now {
            return Err(unavailable("approved ObjectiveStart is no longer current"));
        }
        let after = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .current_memory_input(final_now, run_id.as_str(), expected_revision)
            .map_err(run_error)?;
        if after != input {
            return Err(unavailable(
                "approved run input changed while reading its owners",
            ));
        }
        MemoryRetrievalRequestV1::new(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)
    }

    /// This is the real control-listener entry. Normalizing only the new wire
    /// variants reuses every original readiness/query/limit/publication check.
    /// The owner is read lazily inside the original blocking provider call.
    /// The actual listener passes its original execution budget through both routes.
    pub(crate) async fn response_with_memory_request(
        self: &Arc<Self>,
        request_id: u64,
        spawn_generation: u64,
        method: AgentdMethod,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        // Retain only a weak reference from this actual Arc-owned listener.
        // Published Objective work can read the same daemon without owning it.
        self.objective_candidate_state
            .get_or_init(|| Arc::downgrade(self));
        let (run_id, expected_revision, method) = match method {
            AgentdMethod::CognitiveContextForRunV1 {
                run_id,
                expected_revision,
                query,
                limit,
            } => (
                run_id,
                expected_revision,
                AgentdMethod::CognitiveContext { query, limit },
            ),
            AgentdMethod::CognitiveContextAcknowledgeForRunV1 {
                run_id,
                expected_revision,
                snapshot_digest,
                read_digest,
                omitted_records,
                items,
                plan,
            } => (
                run_id,
                expected_revision,
                AgentdMethod::CognitiveContextAcknowledgeV1 {
                    snapshot_digest,
                    read_digest,
                    omitted_records,
                    items,
                    plan,
                },
            ),
            method => {
                return self
                    .response_with_execution(request_id, spawn_generation, method, execution)
                    .await;
            }
        };
        let source = Arc::new(CurrentMemoryRequestSourceV1::new(
            self,
            run_id,
            expected_revision,
        ));
        let current: Arc<dyn CurrentMemoryRetrievalContext> =
            Arc::new(RequestBoundRetrievalContext::new(
                self.cognitive_retrieval_context.get().cloned(),
                source,
            ));
        self.response_with_retrieval_context_and_execution(
            request_id,
            spawn_generation,
            method,
            Some(&current),
            execution,
        )
        .await
    }
}

fn unavailable(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("approved Memory request input: {message}"))
}
