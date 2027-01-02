//! First Objective-to-Memory reads, without a future run or ContextPlan.

use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdObjectiveInputOwnerV1;
use crate::AgentdObservedObjectiveInputV1;
use crate::AgentdPayload;
use crate::AgentdResponse;
use crate::ObjectiveMemoryInputIdentityV1;
use crate::cognitive_authority_context::VerifiedProductionAuthority;
use crate::cognitive_context::CandidateReadBoundary;
use crate::cognitive_context::CandidateReadError;
use crate::cognitive_context::CognitiveContextError;

use super::AgentdState;
use super::control::require_cognitive_control_ready;
use super::poisoned_state;

struct ObjectiveCandidateGuard<'a> {
    state: &'a AgentdState,
    store: &'a CognitiveStore,
    owner: &'a Arc<AgentdObjectiveInputOwnerV1>,
    expected: AgentdObservedObjectiveInputV1,
    deadline_ms: u64,
    authority: Option<VerifiedProductionAuthority>,
}

impl ObjectiveCandidateGuard<'_> {
    fn require_objective(&self) -> Result<(), AgentdError> {
        self.state.refresh_generation()?;
        self.state.require_objective_candidate_readiness()?;
        let attached = self
            .state
            .objective_input_owner
            .get()
            .ok_or_else(|| unavailable("observation owner is unavailable"))?;
        if !Arc::ptr_eq(attached, self.owner) {
            return Err(unavailable("observation owner was replaced"));
        }
        self.owner.require_identity(&self.state.identity)?;
        let current = self
            .owner
            .get_by_publication(self.expected.record_digest())?;
        if current.as_ref() != Some(&self.expected) {
            return Err(unavailable("publication was withdrawn or changed"));
        }
        let now = self
            .state
            .require_current_run_start(self.expected.record())?;
        if self.deadline_ms <= now {
            return Err(unavailable("published objective deadline elapsed"));
        }
        Ok(())
    }

    async fn check(&self, boundary: CandidateReadBoundary) -> Result<(), CandidateReadError> {
        #[cfg(test)]
        if boundary == CandidateReadBoundary::Observation {
            let hook = self
                .state
                .objective_candidates_after_observation
                .lock()
                .map_err(|error| CandidateReadError::Owner(poisoned_state(error)))?
                .take();
            if let Some(hook) = hook {
                hook();
            }
        }
        #[cfg(test)]
        if boundary == CandidateReadBoundary::Delivery {
            let hook = self
                .state
                .objective_candidates_after_delivery
                .lock()
                .map_err(|error| CandidateReadError::Owner(poisoned_state(error)))?
                .take();
            if let Some(hook) = hook {
                hook();
            }
        }
        #[cfg(not(test))]
        let _ = boundary;
        // Store errors precede this callback. A typed live authority failure
        // takes priority over an input withdrawn across the awaited operation.
        if let Some(authority) = &self.authority {
            authority
                .revalidate(
                    self.store,
                    &self.state.identity.agent_id,
                    self.state.identity.spawn_generation,
                )
                .await?;
            if authority.authority_epoch != self.expected.record().snapshot.authority_epoch {
                return Err(CognitiveContextError::ProductionAuthority(
                    codex_hepta_memory::ProductionWriterError::AuthorityRejected(
                        "Objective and live production authority epochs differ".to_string(),
                    ),
                )
                .into());
            }
        }
        self.require_objective().map_err(CandidateReadError::Owner)
    }
}

impl AgentdState {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn objective_candidates_response(
        &self,
        request_id: u64,
        store: &CognitiveStore,
        objective_id: &str,
        objective_revision: u64,
        publication_digest: Option<&str>,
        query: &str,
        limit: u16,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        // The original readiness/store boundary has already run. Keep query
        // validation ahead of resolving any new Objective selector.
        if query.is_empty() || query.len() > 2048 || !(1..=4).contains(&limit) {
            return Err(AgentdError::Invalid(
                "context requires a 1..2048 byte query and a 1..4 result limit".to_string(),
            ));
        }
        StableId::new(objective_id).map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if objective_revision == 0 {
            return Err(AgentdError::Invalid(
                "Objective revision must be nonzero".to_string(),
            ));
        }
        let publication: Option<Digest32> = publication_digest
            .map(str::parse)
            .transpose()
            .map_err(|_| {
                AgentdError::Invalid("Objective publication digest is invalid".to_string())
            })?;
        let owner = self
            .objective_input_owner
            .get()
            .ok_or_else(|| unavailable("observation owner is unavailable"))?;
        owner.require_identity(&self.identity)?;
        let authority = match self.production_writer.get() {
            Some(host) => match VerifiedProductionAuthority::acquire(
                Arc::clone(host),
                store,
                &self.identity.agent_id,
                self.identity.spawn_generation,
            )
            .await
            {
                Ok(value) => Some(value),
                Err(error) => return self.objective_candidate_error_response(request_id, error),
            },
            None => None,
        };
        let query_owner = Arc::clone(owner);
        let query_objective = objective_id.to_string();
        let resolved = tokio::task::spawn_blocking(move || {
            query_owner.get_for_objective(&query_objective, objective_revision, publication)
        })
        .await
        .map_err(|_| unavailable("Objective owner read did not complete"))
        .and_then(|result| result);
        // Recheck the actual attached verifier after the blocking owner lookup,
        // before resolving a missing/ambiguous/new input at this boundary.
        if let Some(authority) = &authority
            && let Err(error) = authority
                .revalidate(
                    store,
                    &self.identity.agent_id,
                    self.identity.spawn_generation,
                )
                .await
        {
            return self.objective_candidate_error_response(request_id, error);
        }
        let observed = resolved?
            .ok_or_else(|| unavailable("Objective publication is not held by this owner"))?;
        let record = observed.record();
        let now = self.require_current_run_start(record)?;
        if record.disposition != RunStartObjectiveDispositionV1::Compiled {
            return Err(unavailable("published objective is not compiled"));
        }
        let decoded = decode_objective_function_v1(&record.objective_function_v1_bytes)
            .map_err(|error| unavailable(&format!("canonical Objective protocol: {error}")))?;
        if decoded.protocol_digest() != record.objective_function_v1_digest
            || decoded.objective_id() != objective_id
            || decoded.revision() != objective_revision
        {
            return Err(unavailable(
                "Objective ID, revision or protocol binding differs",
            ));
        }
        let deadline_ms = record
            .admission
            .deadline_unix_micros
            .checked_add(999)
            .map(|value| value / 1000)
            .ok_or_else(|| unavailable("published deadline overflowed"))?;
        if deadline_ms <= now {
            return Err(unavailable("published objective deadline elapsed"));
        }
        let input = ObjectiveMemoryInputIdentityV1 {
            owner_agent_id: self.identity.agent_id.to_string(),
            spawn_generation: self.identity.spawn_generation,
            objective_id: decoded.objective_id().to_string(),
            objective_revision: decoded.revision(),
            objective_digest: record.snapshot.objective_digest.to_string(),
            objective_protocol_digest: record.objective_function_v1_digest.to_string(),
            publication_digest: observed.record_digest().to_string(),
            publication_sequence: observed.publication_sequence(),
            publication_chain_digest: observed.chain_digest().to_string(),
            observation_digest: observed.observation_digest().to_string(),
            admission_profile_id: record.admission.profile_id.to_string(),
            admission_profile_revision: record.admission.profile_revision,
            admission_profile_digest: record.admission.profile_digest.to_string(),
            authority_epoch: record.snapshot.authority_epoch,
            deadline_unix_ms: deadline_ms,
        };
        let result = async {
            let guard = ObjectiveCandidateGuard {
                state: self,
                store,
                owner,
                expected: observed,
                deadline_ms,
                authority,
            };
            guard.check(CandidateReadBoundary::InitialPolicy).await?;
            let response = crate::cognitive_context::read_objective_candidates(
                &self.context_plans,
                store,
                &self.identity.agent_id,
                self.identity.spawn_generation,
                input,
                query,
                limit,
                self.cognitive_ranker.get(),
                guard.authority.as_ref().map(|authority| authority.digest),
                execution,
                |boundary| guard.check(boundary),
            )
            .await?;
            // The delivery planner is advisory. Re-read actual live authority
            // and Objective ownership before consuming its immutable result.
            guard.check(CandidateReadBoundary::Delivery).await?;
            // No await follows this final actual input/generation/readiness read.
            guard
                .require_objective()
                .map_err(CandidateReadError::Owner)?;
            let response = response
                .into_response()
                .map_err(CandidateReadError::Cognitive)?;
            Ok::<_, CandidateReadError>(response)
        }
        .await;
        let generation = self.current_generation()?;
        match result {
            Ok(response) => self.response_with_payload(
                request_id,
                generation,
                AgentdPayload::ObjectiveMemoryCandidatesV1(response),
            ),
            Err(CandidateReadError::Owner(error)) => Err(error),
            Err(CandidateReadError::Cognitive(error)) => {
                self.objective_candidate_error_response(request_id, error)
            }
        }
    }

    fn objective_candidate_error_response(
        &self,
        request_id: u64,
        error: CognitiveContextError,
    ) -> Result<AgentdResponse, AgentdError> {
        let generation = self.current_generation()?;
        match error {
            CognitiveContextError::Store(error) => {
                self.cognitive_error_response(request_id, generation, error)
            }
            CognitiveContextError::ProductionAuthority(error) => Err(error.into()),
            CognitiveContextError::ReadUnavailable(message) => self.response_with_payload(
                request_id,
                generation,
                AgentdPayload::Error {
                    code: "cognitive_read_unavailable".to_string(),
                    message,
                },
            ),
            CognitiveContextError::RankerUnavailable => self.response_with_payload(
                request_id,
                generation,
                AgentdPayload::Error {
                    code: "cognitive_ranker_unavailable".to_string(),
                    message: "selected ranker is unavailable; explicit reload required".to_string(),
                },
            ),
            CognitiveContextError::RetrievalContextUnavailable
            | CognitiveContextError::RetrievalLearningUnavailable => Err(unavailable(
                "candidate reader unexpectedly required a final context",
            )),
        }
    }

    pub(super) fn require_objective_candidate_readiness(&self) -> Result<(), AgentdError> {
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        require_cognitive_control_ready(
            runtime.lifecycle,
            runtime.app_server_ready,
            runtime.critical_stores_ready,
            runtime.revocation_ready,
            runtime.required_ports_ready,
            runtime.admission_open,
            runtime.fenced,
        )
    }
}

fn unavailable(message: &str) -> AgentdError {
    AgentdError::Protocol(format!("Objective candidate input unavailable: {message}"))
}
