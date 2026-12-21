//! An explicit first-stage Objective publication and bounded Memory read.
//!
//! The Objective retains its original AuthBus signature. The separate query is
//! an exact, local-control read request; it is not a signed Objective field or
//! an approved Context input. This request does not start a run or grant final
//! use. The publication retains the original RunStart recovery contract; this
//! is not a new durable candidate-only execution mode.

use serde::Deserialize;
use serde::Serialize;

use crate::ObjectiveMemoryCandidatesV1;

pub const OBJECTIVE_MEMORY_SUBMIT_CAPABILITY_V1: &str = "objective.submit-with-candidates.v1";

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryQueryV1 {
    pub query: String,
    pub limit: u16,
}

/// Facts from the original durable publication, even if the later read fails.
/// The run ID names a RunStart journal fact, not an admitted runtime run.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryPublicationV1 {
    pub owner_agent_id: String,
    pub spawn_generation: u64,
    pub generation: u64,
    pub run_id: String,
    pub objective_digest: String,
    pub objective_protocol_digest: String,
    pub signed_body_digest: String,
    pub publication_digest: String,
    pub publication_sequence: u64,
    pub publication_chain_digest: String,
    pub idempotent: bool,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum ObjectiveMemoryReadResultV1 {
    Candidates {
        observation: Box<ObjectiveMemoryCandidatesV1>,
    },
    /// The publication is retained. Retrying a read must use its exact identity;
    /// this result does not ask the client to publish or start a run again.
    Refused {
        code: String,
        message: String,
    },
    ExplicitAbstain,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemorySubmissionV1 {
    pub publication: ObjectiveMemoryPublicationV1,
    pub query_sha256: String,
    pub requested_limit: u16,
    pub read: ObjectiveMemoryReadResultV1,
    pub submission_digest: String,
}

impl ObjectiveMemorySubmissionV1 {
    /// Exact observation binding; this does not mint authority or a ContextPlan.
    pub fn recompute_digest(&self) -> Result<String, serde_json::Error> {
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.objective-memory-submission.v1",
            &self.publication,
            &self.query_sha256,
            self.requested_limit,
            &self.read,
        ))?;
        Ok(codex_hepta_contracts::Sha256Digest::for_bytes(&bytes)
            .as_str()
            .to_string())
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum ObjectiveMemorySubmitOutcomeV1 {
    Published {
        observation: ObjectiveMemorySubmissionV1,
    },
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}

#[cfg(test)]
#[path = "objective_memory_submit_tests.rs"]
mod tests;
