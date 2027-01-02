//! A read capability from the actual signed publication to its original daemon.
//! It invokes the existing first Objective candidate route. No run, future
//! Context, approved-context digest, ACK or learning exposure is manufactured.

use std::sync::Weak;

use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdObservedObjectiveInputV1;
use crate::AgentdPayload;
use crate::ObjectiveMemoryCandidatesV1;

use super::AgentdState;

#[path = "objective_memory_classification.rs"]
mod classification;
pub use classification::AgentdMemoryClassificationBindingV1;
pub use classification::AgentdMemoryClassificationObservationV1;
pub use classification::AgentdMemoryClassificationOwnerV1;
pub use classification::AgentdMemoryClassificationRecordV1;
pub use classification::AgentdMemoryClassificationV1;
pub use classification::issue_memory_classification_record_v1;

#[path = "objective_memory_canonical_policy.rs"]
mod canonical_policy;
pub use canonical_policy::AgentdCanonicalMemoryPolicyConfigurationV1;
pub use canonical_policy::AgentdCanonicalMemoryPolicyObservationV1;
pub use canonical_policy::AgentdCanonicalMemoryPolicyV1;

#[path = "objective_memory_current_cut.rs"]
mod current_cut;

#[path = "objective_memory_context.rs"]
mod context;
pub use context::AgentdCompiledMemoryContextV1;
pub use context::AgentdMemoryContextAdmissionV1;
pub use context::AgentdMemoryContextRevalidationV1;
pub use context::AgentdMemoryPhysicalAdaptersV1;
pub use context::AgentdMemoryPhysicalEvidenceV1;
pub use context::AgentdMemoryPhysicalInputV1;
pub use context::AgentdMemoryPhysicalMaterialsV1;
pub use context::AgentdMemoryPhysicalReadV1;
pub use context::AgentdMemoryPhysicalScopeV1;
pub use context::AgentdSerializedMemoryContextV1;

#[path = "objective_memory_rank_predictions.rs"]
mod rank_predictions;
pub use rank_predictions::AgentdMemoryContextValuesV1;
pub use rank_predictions::AgentdMemoryRankPredictionsV1;

/// Only the published Objective view constructs this original-owner capability.
/// Keeping it cannot keep a daemon or writer alive, renew a deadline, choose a
/// different publication, or resolve an ambient/latest run.
#[derive(Clone)]
pub struct AgentdInitialMemorySourceV1 {
    owner: Weak<AgentdState>,
    expected: AgentdObservedObjectiveInputV1,
    objective_id: String,
    objective_revision: u64,
}

/// Exact owner-produced candidate bytes. This immutable observation remains
/// advisory; retained bytes alone grant no current Context or final-use right.
pub struct AgentdOwnedMemoryCandidatesV1 {
    source: AgentdInitialMemorySourceV1,
    query: String,
    response: ObjectiveMemoryCandidatesV1,
}

impl AgentdInitialMemorySourceV1 {
    pub(crate) fn from_publication(
        owner: Weak<AgentdState>,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
    ) -> Result<Self, AgentdError> {
        let state = owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        let observations = state
            .objective_input_owner
            .get()
            .ok_or_else(|| unavailable("the original observation owner is unavailable"))?;
        observations.require_identity(state.identity())?;
        let expected = observations
            .get_by_publication(publication.record_digest)?
            .ok_or_else(|| unavailable("the signed publication is not retained"))?;
        if expected.record() != record
            || expected.publication_sequence() != publication.sequence
            || expected.chain_digest() != publication.chain_digest
        {
            return Err(unavailable("the signed publication and its owner differ"));
        }
        let decoded = decode_objective_function_v1(&record.objective_function_v1_bytes)
            .map_err(|error| unavailable(&format!("canonical Objective: {error}")))?;
        if decoded.protocol_digest() != record.objective_function_v1_digest {
            return Err(unavailable("the canonical Objective protocol differs"));
        }
        let source = Self {
            owner,
            expected,
            objective_id: decoded.objective_id().to_string(),
            objective_revision: decoded.revision(),
        };
        source.require_current(&state)?;
        Ok(source)
    }

    fn require_current(&self, state: &AgentdState) -> Result<(), AgentdError> {
        state.refresh_generation()?;
        let observations = state
            .objective_input_owner
            .get()
            .ok_or_else(|| unavailable("the original observation owner is unavailable"))?;
        observations.require_identity(state.identity())?;
        if observations
            .get_by_publication(self.expected.record_digest())?
            .as_ref()
            != Some(&self.expected)
        {
            return Err(unavailable(
                "the original signed publication was withdrawn or changed",
            ));
        }
        let now = state.require_current_run_start(self.expected.record())?;
        let deadline = self
            .expected
            .record()
            .admission
            .deadline_unix_micros
            .checked_add(999)
            .map(|value| value / 1_000)
            .ok_or_else(|| unavailable("the original signed Objective deadline overflowed"))?;
        if deadline <= now {
            return Err(unavailable(
                "the original signed Objective deadline elapsed",
            ));
        }
        Ok(())
    }

    /// Resolve the principal only through this original signed publication.
    /// This read does not keep the daemon alive or create a new observation.
    pub(crate) fn current_admission_principal(&self) -> Result<StableId, AgentdError> {
        let state = self
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        self.require_current(&state)?;
        StableId::new(self.expected.owner().as_str())
            .map_err(|error| unavailable(&format!("original admission principal: {error}")))
    }

    pub(crate) fn require_admission_memory(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
    ) -> Result<StableId, AgentdError> {
        if !Weak::ptr_eq(&self.owner, &memory.source.owner)
            || self.expected != memory.source.expected
            || self.objective_id != memory.source.objective_id
            || self.objective_revision != memory.source.objective_revision
        {
            return Err(unavailable(
                "admission material names another original Memory source",
            ));
        }
        let principal = self.current_admission_principal()?;
        if memory.response.input.owner_agent_id != principal.as_str() {
            return Err(unavailable(
                "admission material changed the original Memory principal",
            ));
        }
        Ok(principal)
    }

    pub(crate) fn current_admission_publication_digest(
        &self,
    ) -> Result<codex_hepta_types::Digest32, AgentdError> {
        self.current_admission_principal()?;
        Ok(self.expected.record_digest())
    }

    pub(crate) fn admission_deadline_for_memory(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
    ) -> Result<u64, AgentdError> {
        self.require_admission_memory(memory)?;
        Ok(memory
            .response
            .input
            .deadline_unix_ms
            .min(self.expected.record().authentication.expires_at_ms))
    }

    /// Execute the unchanged bounded query, live authority, Objective, ranker,
    /// SQLite/KG materialization and delivery checks on the original owner.
    /// The canonical provider can await this from its existing bounded worker.
    pub async fn read_candidates(
        &self,
        query: &str,
        limit: u16,
    ) -> Result<AgentdOwnedMemoryCandidatesV1, AgentdError> {
        let state = self
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        // Bound this in-process API before it allocates an owned wire method.
        // The original route repeats the same shape check at its own boundary.
        if query.is_empty() || query.len() > 2048 || !(1..=4).contains(&limit) {
            return Err(AgentdError::Invalid(
                "context requires a 1..2048 byte query and a 1..4 result limit".to_string(),
            ));
        }
        let response = state
            .response_with_execution(
                /*internal_request_id*/ 0,
                self.expected.generation(),
                AgentdMethod::CognitiveCandidatesForObjectiveV1 {
                    objective_id: self.objective_id.clone(),
                    objective_revision: self.objective_revision,
                    publication_digest: Some(self.expected.record_digest().to_string()),
                    query: query.to_string(),
                    limit,
                },
                &crate::NeuralCognitiveExecutionV1::bounded_read(),
            )
            .await?;
        let candidates = match response.payload {
            AgentdPayload::ObjectiveMemoryCandidatesV1(candidates) => candidates,
            AgentdPayload::Error { code, message } => {
                return Err(unavailable(&format!("{code}: {message}")));
            }
            _ => {
                return Err(unavailable(
                    "the original candidate route returned another payload",
                ));
            }
        };
        // The public wire value is accepted only from this invocation of the
        // actual owner; no deserializer or public observation factory exists.
        self.require_current(&state)?;
        if response.agent_id != *self.expected.owner()
            || response.spawn_generation != self.expected.generation()
            || response.current_generation != self.expected.record().snapshot.generation
            || candidates.input.publication_digest != self.expected.record_digest().to_string()
            || candidates.input.publication_sequence != self.expected.publication_sequence()
            || candidates.input.publication_chain_digest != self.expected.chain_digest().to_string()
            || candidates.input.observation_digest != self.expected.observation_digest().to_string()
        {
            return Err(unavailable(
                "the original candidate response changed publication",
            ));
        }
        Ok(AgentdOwnedMemoryCandidatesV1 {
            source: self.clone(),
            query: query.to_string(),
            response: candidates,
        })
    }
}

impl AgentdOwnedMemoryCandidatesV1 {
    /// Historical, immutable payload and all original owner/read receipts.
    /// A consumer must obtain its own Context admission and final-use checks.
    pub fn observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        &self.response
    }

    /// Repeat the original live read with exactly this publication/query/limit.
    /// The new observation does not renew the signed Objective deadline.
    pub async fn refresh(&self) -> Result<Self, AgentdError> {
        self.source
            .read_candidates(&self.query, self.response.requested_limit)
            .await
    }

    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

fn unavailable(message: &str) -> AgentdError {
    AgentdError::Protocol(format!("initial Memory source unavailable: {message}"))
}
