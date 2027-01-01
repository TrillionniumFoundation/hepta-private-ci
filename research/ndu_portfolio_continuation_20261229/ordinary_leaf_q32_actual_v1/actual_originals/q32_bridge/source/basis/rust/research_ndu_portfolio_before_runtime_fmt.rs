//! Opt-in conditional NDU enclosures for the existing MP1 owner.
//! Caller-declared bounds are not calibration evidence or a complete-policy
//! regret proof. Net utility is not charged again; physical acknowledgements
//! remain separate. This module installs no dispatcher and grants no authority.

use std::error::Error;
use std::fmt;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_ndu::Mp1ActionV1;
use codex_hepta_ndu::Mp1ActionValueV1;
use codex_hepta_ndu::Mp1ModalityV1;
use codex_hepta_ndu::Mp1PortfolioError;
use codex_hepta_ndu::Mp1SessionV1;
use codex_hepta_ndu::Mp1SnapshotV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use crate::research_joint_portfolio::ResearchPortfolioAckV1;
use crate::research_joint_portfolio::ResearchPortfolioContextV1;

const SCALE: f64 = 4_294_967_296.0;
const MIN_RAW: i64 = -9 * (1_i64 << 32);
const ACTIONS: [Mp1ActionV1; 5] = [
    Mp1ActionV1::Emit,
    Mp1ActionV1::Refine(Mp1ModalityV1::Text),
    Mp1ActionV1::Refine(Mp1ModalityV1::Audio),
    Mp1ActionV1::Refine(Mp1ModalityV1::Image),
    Mp1ActionV1::Refine(Mp1ModalityV1::Video),
];

/// Outward endpoints in units of 2^-32, restricted to the declared [-9,0] box.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NduIntervalQ32V1 {
    lower: i64,
    upper: i64,
}
impl NduIntervalQ32V1 {
    pub fn new(lower: i64, upper: i64) -> Result<Self, ResearchNduPortfolioErrorV1> {
        if lower < MIN_RAW || lower > upper || upper > 0 {
            return Err(ResearchNduPortfolioErrorV1::InvalidInterval);
        }
        Ok(Self { lower, upper })
    }
    pub fn endpoints(self) -> (i64, i64) {
        (self.lower, self.upper)
    }
}

/// Six fixed declarations, not authenticated model or observation claims.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchNduPortfolioContractV1 {
    digests: [Digest32; 6],
}
impl ResearchNduPortfolioContractV1 {
    pub fn new(
        objective: Digest32,
        model: Digest32,
        state_encoding: Digest32,
        utility_units: Digest32,
        net_cost_contract: Digest32,
        evaluator_source: Digest32,
    ) -> Result<Self, ResearchNduPortfolioErrorV1> {
        let digests = [objective, model, state_encoding, utility_units,
            net_cost_contract, evaluator_source];
        if digests.into_iter().any(Digest32::is_zero) {
            return Err(ResearchNduPortfolioErrorV1::EmptyBinding);
        }
        Ok(Self { digests })
    }
    /// Order: objective, model, state encoding, utility units, net cost, source.
    pub fn declarations(&self) -> [Digest32; 6] {
        self.digests
    }
}

/// All five slots: emit/text/audio/image/video. None is required precisely for
/// ineligible actions; a missing legal enclosure rejects the entire table.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchNduActionBoundsV1 {
    context: ResearchPortfolioContextV1,
    source_digest: Digest32,
    intervals: [Option<NduIntervalQ32V1>; 5],
}
impl ResearchNduActionBoundsV1 {
    pub fn new(
        context: ResearchPortfolioContextV1,
        source_digest: Digest32,
        intervals: [Option<NduIntervalQ32V1>; 5],
    ) -> Result<Self, ResearchNduPortfolioErrorV1> {
        if source_digest.is_zero() {
            return Err(ResearchNduPortfolioErrorV1::MissingSource);
        }
        Ok(Self { context, source_digest, intervals })
    }
    pub fn context(&self) -> &ResearchPortfolioContextV1 {
        &self.context
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn intervals(&self) -> &[Option<NduIntervalQ32V1>; 5] {
        &self.intervals
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct ResearchNduPortfolioDecisionV1 {
    contract: ResearchNduPortfolioContractV1,
    bounds: ResearchNduActionBoundsV1,
    after: Mp1SnapshotV1,
    selected: Mp1ActionValueV1,
    action_gap_q32: u64,
    allowed_gap_q32: u64,
}
impl ResearchNduPortfolioDecisionV1 {
    pub fn contract(&self) -> &ResearchNduPortfolioContractV1 { &self.contract }
    pub fn bounds(&self) -> &ResearchNduActionBoundsV1 { &self.bounds }
    pub fn after(&self) -> Mp1SnapshotV1 { self.after }
    pub fn selected(&self) -> Mp1ActionValueV1 { self.selected }
    /// Conditional one-decision catalog loss; not a full-policy regret bound.
    pub fn action_gap_q32(&self) -> u64 { self.action_gap_q32 }
    pub fn allowed_gap_q32(&self) -> u64 { self.allowed_gap_q32 }
    /// Five catalog row visits, not global cumulative work or model-evaluation cost.
    pub fn structural_rows(&self) -> u64 { 5 }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResearchNduPortfolioErrorV1 {
    EmptyBinding,
    InvalidInterval,
    InvalidTolerance,
    BindingMismatch,
    MissingSource,
    MissingLegalBounds(Mp1ActionV1),
    IneligibleBounds(Mp1ActionV1),
    GapExceeded { required_q32: u64, allowed_q32: u64 },
    OwnerSelectionMismatch,
    Owner(Mp1PortfolioError),
    Work(WorkControlError),
}
impl fmt::Display for ResearchNduPortfolioErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}
impl Error for ResearchNduPortfolioErrorV1 {}

/// Takes ownership of the existing MP1 session, preserving all spent work and
/// pending state. A declaration digest does not attest to true NDU calibration.
pub struct ResearchNduPortfolioV1 {
    owner: Mp1SessionV1,
    contract: ResearchNduPortfolioContractV1,
    binding_digest: Digest32,
}
impl ResearchNduPortfolioV1 {
    pub fn new(owner: Mp1SessionV1, contract: ResearchNduPortfolioContractV1) -> Self {
        let profile = owner.profile_digest();
        let d = contract.declarations();
        let binding_digest = Digest32::of_parts(&[
            b"hepta.agentd.research-ndu-portfolio.binding.v1\0",
            profile.as_array(), d[0].as_array(), d[1].as_array(), d[2].as_array(),
            d[3].as_array(), d[4].as_array(), d[5].as_array(),
        ]);
        Self { owner, contract, binding_digest }
    }
    pub fn snapshot(&self) -> Mp1SnapshotV1 { self.owner.snapshot() }
    pub fn binding_digest(&self) -> Digest32 { self.binding_digest }
    pub fn output_digests(&self) -> Option<[Digest32; 4]> { self.owner.output_digests() }

    /// Validates the entire legal catalog before the sole live-owner mutation.
    /// Q32 endpoints convert exactly; no midpoint or synthetic utility is used.
    pub fn decide(
        &mut self,
        bounds: &ResearchNduActionBoundsV1,
        allowed_gap_q32: u64,
        control: &WorkControlV1,
    ) -> Result<ResearchNduPortfolioDecisionV1, ResearchNduPortfolioErrorV1> {
        control.checkpoint(/*completed_operations*/ 0).map_err(ResearchNduPortfolioErrorV1::Work)?;
        let before = self.snapshot();
        if bounds.context.snapshot != before
            || bounds.context.binding_digest != self.binding_digest
        {
            return Err(ResearchNduPortfolioErrorV1::BindingMismatch);
        }
        if allowed_gap_q32 > (-MIN_RAW) as u64 {
            return Err(ResearchNduPortfolioErrorV1::InvalidTolerance);
        }
        let eligible = self.owner.eligible_actions().map_err(ResearchNduPortfolioErrorV1::Owner)?;
        let mut values = ACTIONS.map(|action| Mp1ActionValueV1 {
            action, value: 0.0, cost_macs: self.owner.action_cost(action),
        });
        let mut best: Option<(usize, i64)> = None;
        let mut maximum_upper = MIN_RAW;
        for (index, interval) in bounds.intervals.iter().enumerate() {
            control.checkpoint((index + 1) as u64).map_err(ResearchNduPortfolioErrorV1::Work)?;
            let action = ACTIONS[index];
            let legal = eligible.contains(&(action, values[index].cost_macs));
            match (legal, interval) {
                (true, Some(interval)) => {
                    values[index].value = interval.lower as f64 / SCALE;
                    maximum_upper = maximum_upper.max(interval.upper);
                    if best.is_none_or(|(_, lower)| interval.lower > lower) {
                        best = Some((index, interval.lower));
                    }
                }
                (true, None) => return Err(ResearchNduPortfolioErrorV1::MissingLegalBounds(action)),
                (false, Some(_)) => return Err(ResearchNduPortfolioErrorV1::IneligibleBounds(action)),
                (false, None) => {}
            }
        }
        let (index, lower) = best.ok_or(ResearchNduPortfolioErrorV1::Owner(
            Mp1PortfolioError::InvalidTable,
        ))?;
        let action_gap_q32 = (maximum_upper - lower) as u64;
        if action_gap_q32 > allowed_gap_q32 {
            return Err(ResearchNduPortfolioErrorV1::GapExceeded {
                required_q32: action_gap_q32, allowed_q32: allowed_gap_q32,
            });
        }
        let mut staged = self.owner.clone();
        let selected = staged.choose(
            before.session_id, before.version, before.joint_digest(), &values,
        ).map_err(ResearchNduPortfolioErrorV1::Owner)?;
        if selected != values[index] {
            return Err(ResearchNduPortfolioErrorV1::OwnerSelectionMismatch);
        }
        let decision = ResearchNduPortfolioDecisionV1 {
            contract: self.contract.clone(), bounds: bounds.clone(), after: staged.snapshot(),
            selected, action_gap_q32, allowed_gap_q32,
        };
        control.checkpoint(/*completed_operations*/ 5).map_err(ResearchNduPortfolioErrorV1::Work)?;
        self.owner = staged;
        Ok(decision)
    }

    pub fn confirm_refinement(
        &mut self,
        before: Mp1SnapshotV1,
        modality: Mp1ModalityV1,
        latents: [Digest32; 4],
        execution_source_digest: Digest32,
    ) -> Result<ResearchPortfolioAckV1, ResearchNduPortfolioErrorV1> {
        self.check_execution(before, execution_source_digest)?;
        self.owner.confirm_refinement(before.session_id, before.version, modality, latents)
            .map_err(ResearchNduPortfolioErrorV1::Owner)?;
        Ok(ResearchPortfolioAckV1 { before, after: self.snapshot(), execution_source_digest })
    }
    pub fn confirm_emission(
        &mut self,
        before: Mp1SnapshotV1,
        outputs: [Digest32; 4],
        execution_source_digest: Digest32,
    ) -> Result<ResearchPortfolioAckV1, ResearchNduPortfolioErrorV1> {
        self.check_execution(before, execution_source_digest)?;
        self.owner.confirm_emission(before.session_id, before.version, before.joint_digest(), outputs)
            .map_err(ResearchNduPortfolioErrorV1::Owner)?;
        Ok(ResearchPortfolioAckV1 { before, after: self.snapshot(), execution_source_digest })
    }
    fn check_execution(
        &self, before: Mp1SnapshotV1, source: Digest32,
    ) -> Result<(), ResearchNduPortfolioErrorV1> {
        if source.is_zero() {
            return Err(ResearchNduPortfolioErrorV1::MissingSource);
        }
        if before != self.snapshot() {
            return Err(ResearchNduPortfolioErrorV1::BindingMismatch);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "research_ndu_portfolio_tests.rs"]
mod tests;
