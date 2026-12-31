//! Read-only candidate observations before ContextCompiler and final-use ACK.
//!
//! These fields identify actual owner reads. They grant no model, tool,
//! learning, context-publication or final-use authority.

use serde::Deserialize;
use serde::Serialize;

pub const OBJECTIVE_MEMORY_CANDIDATES_CAPABILITY_V1: &str = "cognitive.objective.candidates.v1";

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ObjectiveMemoryCandidateStageV1 {
    Candidates,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryInputIdentityV1 {
    pub owner_agent_id: String,
    pub spawn_generation: u64,
    pub objective_id: String,
    pub objective_revision: u64,
    pub objective_digest: String,
    pub objective_protocol_digest: String,
    pub publication_digest: String,
    pub publication_sequence: u64,
    pub publication_chain_digest: String,
    pub observation_digest: String,
    pub admission_profile_id: String,
    pub admission_profile_revision: u64,
    pub admission_profile_digest: String,
    pub authority_epoch: u64,
    pub deadline_unix_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryFrontiersV1 {
    pub memory: u64,
    pub source: u64,
    pub tombstone: u64,
    pub knowledge_facts: u64,
    pub knowledge_graph_generation: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryCandidateV1 {
    pub memory_id: String,
    pub revision: u64,
    pub content: String,
    pub content_sha256: String,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ObjectiveMemoryCandidatesV1 {
    pub stage: ObjectiveMemoryCandidateStageV1,
    pub input: ObjectiveMemoryInputIdentityV1,
    pub request_digest: String,
    pub query_sha256: String,
    pub requested_limit: u16,
    pub maximum_response_bytes: u32,
    pub observed_at_unix_seconds: i64,
    pub memory_cut_digest: String,
    pub memory_snapshot_digest: String,
    pub memory_read_receipt_digest: String,
    pub frontiers: ObjectiveMemoryFrontiersV1,
    pub generator_observation_digest: String,
    pub generator_profile_digest: String,
    /// A bounded channel reached its limit; uninspected rows are not counted.
    pub generator_limit_reached: bool,
    pub selected_rank_policy_digest: Option<String>,
    pub selected_rank_policy_applied: bool,
    pub live_authority_binding_digest: Option<String>,
    /// Generator outputs observed by this bounded read, not a global count.
    pub observed_candidates: u16,
    /// Exact local observation outputs absent from this returned candidate set.
    pub omitted_observed_candidates: u16,
    pub candidates: Vec<ObjectiveMemoryCandidateV1>,
    pub candidate_receipt_digest: String,
}

impl ObjectiveMemoryCandidatesV1 {
    /// Recompute a content binding; this digest grants no use authority.
    pub fn recompute_request_digest(&self) -> Result<String, serde_json::Error> {
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.objective-memory-request.v1",
            &self.input,
            &self.query_sha256,
            self.requested_limit,
            self.maximum_response_bytes,
        ))?;
        Ok(codex_hepta_contracts::Sha256Digest::for_bytes(&bytes)
            .as_str()
            .to_string())
    }

    /// Bind every field of the candidate observation except this digest itself.
    pub fn recompute_candidate_receipt(&self) -> Result<String, serde_json::Error> {
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.objective-memory-candidates.v1",
            (
                &self.stage,
                &self.input,
                &self.request_digest,
                &self.query_sha256,
                self.requested_limit,
                self.maximum_response_bytes,
            ),
            (
                self.observed_at_unix_seconds,
                &self.memory_cut_digest,
                &self.memory_snapshot_digest,
                &self.memory_read_receipt_digest,
                &self.frontiers,
            ),
            (
                &self.generator_observation_digest,
                &self.generator_profile_digest,
                self.generator_limit_reached,
                &self.selected_rank_policy_digest,
                self.selected_rank_policy_applied,
                &self.live_authority_binding_digest,
            ),
            (
                self.observed_candidates,
                self.omitted_observed_candidates,
                &self.candidates,
            ),
        ))?;
        Ok(codex_hepta_contracts::Sha256Digest::for_bytes(&bytes)
            .as_str()
            .to_string())
    }
}
