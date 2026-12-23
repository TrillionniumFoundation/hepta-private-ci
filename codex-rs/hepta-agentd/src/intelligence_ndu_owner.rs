//! Canonical readback of an evaluation made by the existing NDU owner.
//!
//! The host supplies real organ contributions to that owner's frozen policy.
//! This handle carries neither a policy override nor a writer. The original
//! owner must remain alive through the final canonical handoff.

use std::collections::BTreeSet;
use std::time::Instant;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::NduAuthenticatedOwnerV1;
use codex_hepta_ndu::NduCurrentEvaluationV1;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_ndu::NduOwnerError;
use codex_hepta_ndu::NduOwnerContextV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Debug)]
pub enum AgentdNduOwnerErrorV1 {
    Owner(NduOwnerError),
    RunBinding,
    CandidateSet,
    Deadline,
    Clock,
    Budget,
    MissingObservation,
    CandidateMissing,
    CandidateRejected,
    ScalarScoreMissing,
    ScalarScoreOutOfRange,
    CandidateValueBinding,
}

impl std::fmt::Display for AgentdNduOwnerErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for AgentdNduOwnerErrorV1 {}

/// An actual NDU evaluation, bound to one canonical run. Its private receipt
/// comes only from the live owner; callers cannot install a numerical result.
pub struct AgentdCurrentNduEvaluationV1 {
    current: NduCurrentEvaluationV1,
    owner_context: NduOwnerContextV1,
    production_policy_digest: Digest32,
    run_id: StableId,
    snapshot_digest: Digest32,
    candidate_set_digest: Digest32,
    deadline_ms: u64,
    evaluation_micros: u64,
}

impl AgentdCurrentNduEvaluationV1 {
    /// Evaluate the host's real contributions using the original owner's
    /// immutable policy. `deadline_ms` is the existing admitted cutoff, including
    /// queue and provider time. This does not authenticate contributions, select
    /// a projection, or grant authority to the resulting advice.
    pub fn evaluate(
        owner: &NduAuthenticatedOwnerV1,
        request: &CanonicalIntelligenceRunRequestV1,
        contributions: ContributionSet,
        deadline_ms: u64,
    ) -> Result<Self, AgentdNduOwnerErrorV1> {
        let started = Instant::now();
        check_deadline(deadline_ms)?;
        let context = owner.context();
        let binding = request
            .snapshot
            .binding("utility.ndu")
            .map_err(|_| AgentdNduOwnerErrorV1::RunBinding)?;
        if context.owner_id != binding.owner_id
            || context.host_generation != binding.generation.get()
            || context.revocation_frontier_digest != request.snapshot.revocation_frontier_digest()
            || contributions.objective_digest != request.snapshot.objective_digest()
            || request.legal_candidates.state_digest != request.snapshot.objective_digest()
        {
            return Err(AgentdNduOwnerErrorV1::RunBinding);
        }
        let legal = build_legal_candidates(request.legal_candidates.clone())
            .map_err(|_| AgentdNduOwnerErrorV1::CandidateSet)?;
        let expected: BTreeSet<_> = legal
            .candidates
            .iter()
            .map(|candidate| &candidate.candidate_id)
            .collect();
        let actual: BTreeSet<_> = contributions
            .contributions
            .iter()
            .map(|contribution| &contribution.candidate_id)
            .collect();
        if actual != expected {
            return Err(AgentdNduOwnerErrorV1::CandidateSet);
        }
        let allowed = request
            .budget
            .utility_micros
            .min(request.budget.total_micros);
        if allowed == 0 {
            return Err(AgentdNduOwnerErrorV1::Budget);
        }
        let current = owner
            .evaluate_current(contributions)
            .map_err(AgentdNduOwnerErrorV1::Owner)?;
        let evaluation_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        if evaluation_micros > allowed {
            return Err(AgentdNduOwnerErrorV1::Budget);
        }
        check_deadline(deadline_ms)?;
        Ok(Self {
            current,
            owner_context: context.clone(),
            production_policy_digest: owner.production_policy_digest(),
            run_id: request.run_id.clone(),
            snapshot_digest: request.snapshot.digest(),
            candidate_set_digest: legal.candidate_set_digest,
            deadline_ms,
            evaluation_micros,
        })
    }

    /// Read the actual result to supply its digest to the existing Neuron tick.
    /// The canonical stage and its final handoff perform their own fresh checks.
    pub fn receipt(&self) -> Result<&NduEvaluationReceiptV2, AgentdNduOwnerErrorV1> {
        self.revalidate()?;
        Ok(self.current.receipt())
    }

    pub(super) fn observe(
        mut self,
        input: &CanonicalPortInputV1,
        deadline_ms: u64,
    ) -> Result<(Self, Digest32), AgentdNduOwnerErrorV1> {
        let started = Instant::now();
        self.deadline_ms = self.deadline_ms.min(deadline_ms);
        if input.stage != CanonicalStageV1::UtilityEvaluated
            || input.run_id != self.run_id
            || input.snapshot_digest != self.snapshot_digest
            || input.candidate_set_digest != self.candidate_set_digest
            || input.objective_digest != self.current.receipt().base.objective_digest
            || input.predecessor_digest != input.objective_digest
        {
            return Err(AgentdNduOwnerErrorV1::RunBinding);
        }
        self.revalidate()?;
        let read_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        if input.budget_micros == 0
            || self.evaluation_micros.saturating_add(read_micros) > input.budget_micros
        {
            return Err(AgentdNduOwnerErrorV1::Budget);
        }
        let output_digest = self.current.receipt().evaluation_digest_v2;
        Ok((self, output_digest))
    }

    pub(super) fn revalidate(&self) -> Result<(), AgentdNduOwnerErrorV1> {
        check_deadline(self.deadline_ms)?;
        self.current
            .require_current()
            .map_err(AgentdNduOwnerErrorV1::Owner)
    }
}

fn check_deadline(deadline_ms: u64) -> Result<(), AgentdNduOwnerErrorV1> {
    let now = super::wall_clock_ms().map_err(|_| AgentdNduOwnerErrorV1::Clock)?;
    if now >= deadline_ms {
        return Err(AgentdNduOwnerErrorV1::Deadline);
    }
    Ok(())
}

#[path = "intelligence_ndu_value.rs"]
mod candidate_value;
pub use candidate_value::AgentdNduCandidateValueBindingV1;
pub use candidate_value::AgentdNduCandidateValueObservationV1;
pub use candidate_value::AgentdNduCandidateValueV1;
