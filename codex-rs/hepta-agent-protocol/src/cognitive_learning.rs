//! Versioned retrieval commit facts inside the existing schema-2 control frame.
//! These data are neither context-use grants nor proof of provider/model delivery.
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use crate::CognitiveContextSnapshot;

/// Only the new V2 input fields require canonical digests during wire parsing.
/// Keep the global compatibility type and the independent State checks intact.
pub(crate) fn deserialize_retrieval_digest<'de, D>(
    deserializer: D,
) -> Result<Sha256Digest, D::Error>
where
    D: serde::Deserializer<'de>,
{
    let value = String::deserialize(deserializer)?;
    Sha256Digest::parse(value).map_err(serde::de::Error::custom)
}

/// Current access uses the envelope's spawn_generation and RPC correlation.
/// This lookup retains the original operation, body and exact input identity.
/// It must be retained before initial I/O; no operation is generated on recovery.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveRetrievalCommitQueryV2 {
    #[serde(deserialize_with = "deserialize_retrieval_digest")]
    pub ledger_binding_digest: Sha256Digest,
    pub original_body_generation: u64,
    pub operation_id: String,
    #[serde(deserialize_with = "deserialize_retrieval_digest")]
    pub request_digest: Sha256Digest,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetrievalCommitKeyV2 {
    pub owner_agent_id: AgentId,
    pub ledger_binding_digest: String,
    pub original_body_generation: u64,
    pub operation_id: String,
    pub request_digest: String,
    pub record_id: String,
    pub episode_id: String,
}

/// Exact canonical stored/prepared assignment. No missing query, body or lease
/// is reconstructed from these digests. The existing owner bounds candidates at 512.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetrievalAssignmentV2 {
    pub cue_digest: String,
    pub policy_digest: String,
    pub source_completeness_digest: String,
    pub candidate_union_digest: String,
    pub recall_packet_digest: String,
    pub enumerated_candidate_digests: Vec<String>,
    pub legal_candidate_indices: Vec<u32>,
    pub selected_candidate_indices: Vec<u32>,
    pub delivered_candidate_indices: Vec<u32>,
    pub context_exposed: bool,
    pub published_context_digest: Option<String>,
    pub omitted_by_policy_limits: u32,
    pub assignment_propensity_q32: u64,
    pub downstream_policy_digest: Option<String>,
    pub delivery_propensity_q32: u64,
    pub candidate_set_complete: bool,
    pub support_digest: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetrievalAppendReceiptV2 {
    pub sequence: u64,
    pub event_digest: String,
    pub chain_digest: String,
    pub idempotent_replay: bool,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetrievalWitnessV2 {
    pub sequence: u64,
    pub chain_digest: String,
    pub segment: Option<u64>,
    pub sealed: bool,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub enum RetrievalCommitEvidenceV2 {
    /// This invocation did not submit; older/concurrent work may still exist.
    NotSubmitted,
    /// No commit knowledge was obtained. Not an absent-record assertion.
    Unavailable,
    /// The original blocking worker may still finish.
    Unresolved {
        prepared_assignment: Option<RetrievalAssignmentV2>,
    },
    /// True means the original writer acknowledged; false means ACK unconfirmed.
    Committed {
        assignment: Option<RetrievalAssignmentV2>,
        append: RetrievalAppendReceiptV2,
        witness_acknowledged: bool,
    },
    /// Read-only observation through the original owner and independent witness.
    /// False acknowledgement here means validated historical one-record lag.
    Observed {
        assignment: RetrievalAssignmentV2,
        original_predecessor: String,
        append: RetrievalAppendReceiptV2,
        witness: RetrievalWitnessV2,
        witness_acknowledged: bool,
        /// Full prepared Assignment equality, including its plan/context digest.
        /// Raw operation/query/limit identity is separately bound by the key.
        /// False also covers a history-only read with no new prepared fact.
        prepared_assignment_matched: bool,
    },
    /// No record at this particular read. Never a cancellation/retry grant.
    NotObserved,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetrievalCommitObservationV2 {
    pub key: RetrievalCommitKeyV2,
    pub evidence: RetrievalCommitEvidenceV2,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum CognitiveLearningFailureV2 {
    InvalidRequest,
    CurrentPermission,
    OwnerUnavailable,
    ContextUnavailable,
    /// Full prepared Assignment conflict or reused initial-submit state.
    /// This does not by itself mean the raw operation/query/limit changed.
    IntentConflict,
    AssignmentRejected,
    WitnessUnacknowledged,
    SubmissionUnresolved,
    RecoveryUnavailable,
    /// Original commit is returned without reissuing its old Context lease.
    OriginalCommitObserved,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveContextWithLearningV2 {
    pub context: Option<CognitiveContextSnapshot>,
    pub learning: RetrievalCommitObservationV2,
    pub failure: Option<CognitiveLearningFailureV2>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveRetrievalCommitStatusV2 {
    pub learning: RetrievalCommitObservationV2,
    pub failure: Option<CognitiveLearningFailureV2>,
}

#[cfg(test)]
#[path = "cognitive_learning_tests.rs"]
mod tests;
