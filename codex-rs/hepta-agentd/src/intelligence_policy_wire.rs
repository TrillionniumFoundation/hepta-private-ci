//! Policy provenance is separate from generic generator-only exact replay.
use super::super::AgentdIntelligenceDecisionAppendV1;
use super::super::Command;
use super::super::Error;
use super::DecisionWireV1;
use super::EvidenceWireV1;
use super::parse_digest;
use super::parse_id;
use super::parse_predecessor;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(in crate::intelligence_learning_host) struct PolicyDecisionWireV1 {
    prepared_digest: String,
    expected_predecessor: String,
    run_id: String,
    run_snapshot_digest: String,
    decision_digest: String,
    decision: DecisionWireV1,
    evidence: EvidenceWireV1,
}

impl From<(&AgentdIntelligenceDecisionAppendV1, Digest32)> for PolicyDecisionWireV1 {
    fn from((request, prepared_digest): (&AgentdIntelligenceDecisionAppendV1, Digest32)) -> Self {
        Self {
            prepared_digest: prepared_digest.to_string(),
            expected_predecessor: request.expected_predecessor.to_string(),
            run_id: request.run_id.to_string(),
            run_snapshot_digest: request.run_snapshot_digest.to_string(),
            decision_digest: request.decision_digest.to_string(),
            decision: DecisionWireV1::from(&request.decision),
            evidence: EvidenceWireV1::from(&request.evidence),
        }
    }
}

impl PolicyDecisionWireV1 {
    pub(super) fn into_command(self) -> Result<Command, Error> {
        Ok(Command::PolicyDecision {
            request: Box::new(AgentdIntelligenceDecisionAppendV1 {
                expected_predecessor: parse_predecessor(&self.expected_predecessor)?,
                run_id: parse_id(&self.run_id)?,
                run_snapshot_digest: parse_digest(&self.run_snapshot_digest)?,
                decision_digest: parse_digest(&self.decision_digest)?,
                decision: self.decision.try_into()?,
                evidence: self.evidence.try_into()?,
            }),
            prepared_digest: parse_digest(&self.prepared_digest)?,
        })
    }
}
