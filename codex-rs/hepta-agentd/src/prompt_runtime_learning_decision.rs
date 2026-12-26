//! Exact original Decision persistence; Ledger admission remains authoritative.
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use serde::Deserialize;
use serde::Serialize;

use super::super::AgentdPromptRuntimeError as Error;
use super::super::parse_id;
use super::signed::StoredEvidence;
use crate::NativeTerminalDecisionV1;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredCompleteness {
    set_id: String,
    state_digest: [u8; 32],
    generator_id: String,
    generator_code_digest: [u8; 32],
    grammar_digest: [u8; 32],
    hard_filter_digest: [u8; 32],
    truncation_digest: [u8; 32],
    candidates_digest: [u8; 32],
    candidate_count: u32,
    omitted_count_bound: u32,
    canonical_order_digest: [u8; 32],
    complete_for_generator: bool,
}

impl From<&CandidateSetCompletenessReceiptV1> for StoredCompleteness {
    fn from(v: &CandidateSetCompletenessReceiptV1) -> Self {
        Self {
            set_id: v.set_id.to_string(),
            state_digest: v.state_digest.into_array(),
            generator_id: v.generator_id.to_string(),
            generator_code_digest: v.generator_code_digest.into_array(),
            grammar_digest: v.grammar_digest.into_array(),
            hard_filter_digest: v.hard_filter_digest.into_array(),
            truncation_digest: v.truncation_digest.into_array(),
            candidates_digest: v.candidates_digest.into_array(),
            candidate_count: v.candidate_count,
            omitted_count_bound: v.omitted_count_bound,
            canonical_order_digest: v.canonical_order_digest.into_array(),
            complete_for_generator: v.complete_for_generator,
        }
    }
}

impl StoredCompleteness {
    fn restore(&self) -> Result<CandidateSetCompletenessReceiptV1, Error> {
        Ok(CandidateSetCompletenessReceiptV1 {
            set_id: parse_id(self.set_id.clone())?,
            state_digest: Digest32::from_array(self.state_digest),
            generator_id: parse_id(self.generator_id.clone())?,
            generator_code_digest: Digest32::from_array(self.generator_code_digest),
            grammar_digest: Digest32::from_array(self.grammar_digest),
            hard_filter_digest: Digest32::from_array(self.hard_filter_digest),
            truncation_digest: Digest32::from_array(self.truncation_digest),
            candidates_digest: Digest32::from_array(self.candidates_digest),
            candidate_count: self.candidate_count,
            omitted_count_bound: self.omitted_count_bound,
            canonical_order_digest: Digest32::from_array(self.canonical_order_digest),
            complete_for_generator: self.complete_for_generator,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredDecision {
    predecessor: [u8; 32],
    record_id: String,
    episode_id: String,
    run_snapshot_digest: [u8; 32],
    objective_digest: [u8; 32],
    policy_digest: [u8; 32],
    candidate_ids: Vec<String>,
    selected_candidate_id: String,
    selected_propensity_raw: u64,
    completeness: StoredCompleteness,
    support_digest: [u8; 32],
    evidence: StoredEvidence,
}

impl From<&NativeTerminalDecisionV1> for StoredDecision {
    fn from(original: &NativeTerminalDecisionV1) -> Self {
        let v = &original.decision;
        Self {
            predecessor: original.predecessor.into_array(),
            record_id: v.record_id.to_string(),
            episode_id: v.episode_id.to_string(),
            run_snapshot_digest: v.run_snapshot_digest.into_array(),
            objective_digest: v.objective_digest.into_array(),
            policy_digest: v.policy_digest.into_array(),
            candidate_ids: v.candidate_ids.iter().map(ToString::to_string).collect(),
            selected_candidate_id: v.selected_candidate_id.to_string(),
            selected_propensity_raw: v.selected_propensity.raw(),
            completeness: (&v.completeness).into(),
            support_digest: v.support_digest.into_array(),
            evidence: (&original.evidence).into(),
        }
    }
}

impl StoredDecision {
    pub(super) fn restore(&self) -> Result<NativeTerminalDecisionV1, Error> {
        if !(1..=128).contains(&self.candidate_ids.len()) {
            return Err(Error::CorruptState);
        }
        let decision = ProductionDecisionV2 {
            record_id: parse_id(self.record_id.clone())?,
            episode_id: parse_id(self.episode_id.clone())?,
            run_snapshot_digest: Digest32::from_array(self.run_snapshot_digest),
            objective_digest: Digest32::from_array(self.objective_digest),
            policy_digest: Digest32::from_array(self.policy_digest),
            candidate_ids: self
                .candidate_ids
                .iter()
                .cloned()
                .map(parse_id)
                .collect::<Result<Vec<_>, _>>()?,
            selected_candidate_id: parse_id(self.selected_candidate_id.clone())?,
            selected_propensity: ProbabilityQ32::from_raw(self.selected_propensity_raw)
                .map_err(|_| Error::CorruptState)?,
            completeness: self.completeness.restore()?,
            support_digest: Digest32::from_array(self.support_digest),
        };
        let evidence = self.evidence.restore()?;
        let payload = decision_signing_payload_v2(&decision).map_err(|_| Error::CorruptState)?;
        if evidence.role != codex_hepta_learning_ledger::LearningEvidenceRoleV1::Generator
            || evidence.payload_digest != Digest32::of_bytes(&payload)
            || evidence.principal_id != decision.completeness.generator_id
        {
            return Err(Error::CorruptState);
        }
        Ok(NativeTerminalDecisionV1 {
            predecessor: Digest32::from_array(self.predecessor),
            decision,
            evidence,
        })
    }
}
