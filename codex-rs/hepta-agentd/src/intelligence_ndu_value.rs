//! Read one existing legal candidate's actual scalar. This does not identify a
//! Memory row, authenticate organ contributions or manufacture a Context value.
//! The original evaluator scalarizes only a multi-item Pareto frontier under
//! an explicit scalarization policy. Missing scores remain missing.

use codex_hepta_ndu::CandidateUtility;
use codex_hepta_ndu::NduOwnerContextV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::AgentdCurrentNduEvaluationV1;
use super::AgentdNduOwnerErrorV1;

/// The consumer's exact expected canonical input and original evaluation.
/// These public bytes are a comparison input, never a currentness capability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdNduCandidateValueBindingV1 {
    pub run_id: StableId,
    pub snapshot_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub candidate_id: StableId,
}

/// Historical readback with the exact original owner and policy provenance.
/// A retained observation grants no fresh read, selection or final-use right.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdNduCandidateValueObservationV1 {
    pub binding: AgentdNduCandidateValueBindingV1,
    pub owner_context: NduOwnerContextV1,
    pub production_policy_digest: Digest32,
    pub objective_digest: Digest32,
    pub candidate_support_digest: Digest32,
    pub deadline_ms: u64,
    pub value: FixedQ32,
}

/// A borrow of the original evaluation, which itself keeps only a weak owner
/// incarnation. It cannot be built from receipt bytes or keep a writer alive.
pub struct AgentdNduCandidateValueV1<'a> {
    evaluation: &'a AgentdCurrentNduEvaluationV1,
    candidate: &'a CandidateUtility,
}

impl AgentdCurrentNduEvaluationV1 {
    /// Observe an existing scalar exactly as produced. Rejected, missing,
    /// dominated, unscalarized and out-of-range values fail explicitly. No
    /// score is computed, normalized, clamped or copied to another candidate.
    pub fn candidate_value(
        &self,
        candidate_id: &StableId,
    ) -> Result<AgentdNduCandidateValueV1<'_>, AgentdNduOwnerErrorV1> {
        self.revalidate()?;
        let receipt = &self.current.receipt().base;
        if receipt
            .rejected_candidates
            .iter()
            .any(|item| &item.candidate_id == candidate_id)
        {
            return Err(AgentdNduOwnerErrorV1::CandidateRejected);
        }
        if !receipt
            .evaluated_candidates
            .iter()
            .any(|item| &item.candidate_id == candidate_id)
        {
            return Err(AgentdNduOwnerErrorV1::CandidateMissing);
        }
        let candidate = receipt
            .pareto_frontier
            .iter()
            .find(|item| &item.candidate_id == candidate_id)
            .ok_or(AgentdNduOwnerErrorV1::ScalarScoreMissing)?;
        exact_unit_value(candidate)?;
        self.revalidate()?;
        Ok(AgentdNduCandidateValueV1 {
            evaluation: self,
            candidate,
        })
    }
}

impl AgentdNduCandidateValueV1<'_> {
    /// Immutable identity of the original evaluation; this alone grants no use.
    pub fn binding(&self) -> AgentdNduCandidateValueBindingV1 {
        AgentdNduCandidateValueBindingV1 {
            run_id: self.evaluation.run_id.clone(),
            snapshot_digest: self.evaluation.snapshot_digest,
            candidate_set_digest: self.evaluation.candidate_set_digest,
            evaluation_digest: self.evaluation.current.receipt().evaluation_digest_v2,
            candidate_id: self.candidate.candidate_id.clone(),
        }
    }

    /// Require the original weak owner, original deadline and exact consumer
    /// binding on every read. The unit interval is a range check, not a claim
    /// that this action score is calibrated probability or per-Memory utility.
    pub fn read(
        &self,
        expected: &AgentdNduCandidateValueBindingV1,
    ) -> Result<AgentdNduCandidateValueObservationV1, AgentdNduOwnerErrorV1> {
        self.evaluation.revalidate()?;
        let binding = self.binding();
        if &binding != expected {
            return Err(AgentdNduOwnerErrorV1::CandidateValueBinding);
        }
        let observation = AgentdNduCandidateValueObservationV1 {
            binding,
            owner_context: self.evaluation.owner_context.clone(),
            production_policy_digest: self.evaluation.production_policy_digest,
            objective_digest: self.evaluation.current.receipt().base.objective_digest,
            candidate_support_digest: self.candidate.support_digest,
            deadline_ms: self.evaluation.deadline_ms,
            value: exact_unit_value(self.candidate)?,
        };
        self.evaluation.revalidate()?;
        Ok(observation)
    }
}

fn exact_unit_value(candidate: &CandidateUtility) -> Result<FixedQ32, AgentdNduOwnerErrorV1> {
    let value = candidate
        .scalar_score
        .ok_or(AgentdNduOwnerErrorV1::ScalarScoreMissing)?;
    if !(FixedQ32::ZERO..=FixedQ32::ONE).contains(&value) {
        return Err(AgentdNduOwnerErrorV1::ScalarScoreOutOfRange);
    }
    Ok(value)
}
