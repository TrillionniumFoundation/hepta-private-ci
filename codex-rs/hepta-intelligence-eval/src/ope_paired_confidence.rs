//! A fixed-horizon paired IPS interval for the same finalized observations.
//! Real independent clusters, genuine logging propensities, a population-wide
//! prespecified difference bound and independent policy fitting are external
//! assumptions. This numeric output selects no model and grants no authority.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::super::MAX_ROWS;
use super::super::OpeError;
use super::super::OpeEstimate;
use super::super::OpePlan;
use super::super::OpeRow;
use super::super::SCALE;
use super::super::estimate_ope;
use super::super::fixed;
use super::super::round_ratio;
use super::ClusterAssignment;
use super::ClusterConfidenceError;
use super::ClusterConfidencePlan;
use super::OpeInterval;
use crate::push_id;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PairedClusterIpsPlanV1 {
    /// Budget for this paired family; absolute-quality gates need allocation too.
    pub confidence: ClusterConfidencePlan,
    /// For every legal action: abs(candidate-baseline)*Q <= bound*behavior.
    pub maximum_policy_shift: ProbabilityQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PairedClusterIpsEstimateV1 {
    pub candidate: OpeEstimate,
    pub baseline: OpeEstimate,
    /// Directly rounded signed row differences, not subtraction of two reports.
    pub paired_difference: FixedQ32,
    pub difference_interval: OpeInterval,
    pub cluster_count: usize,
    pub largest_cluster_rows: usize,
    pub maximum_policy_shift: ProbabilityQ32,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PairedClusterIpsErrorV1 {
    InvalidPlan,
    Pairing,
    ExactDistribution,
    PolicyDifference,
    Point(OpeError),
    Confidence(ClusterConfidenceError),
    Arithmetic,
}

impl fmt::Display for PairedClusterIpsErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for PairedClusterIpsErrorV1 {}

impl From<OpeError> for PairedClusterIpsErrorV1 {
    fn from(error: OpeError) -> Self {
        Self::Point(error)
    }
}
impl From<ClusterConfidenceError> for PairedClusterIpsErrorV1 {
    fn from(error: ClusterConfidenceError) -> Self {
        Self::Confidence(error)
    }
}

/// Retain existing point-core checks for both policies and use one paired
/// cluster range for their reward difference. This is IPS only; it neither
/// replaces an absolute quality floor nor supports optional stopping. Exact
/// distributions and the frozen bound are checked on unchosen actions too.
pub fn estimate_paired_cluster_ips_v1(
    ope_plan: &OpePlan,
    plan: &PairedClusterIpsPlanV1,
    candidate_rows: &[OpeRow],
    baseline_rows: &[OpeRow],
    assignments: &[ClusterAssignment],
) -> Result<PairedClusterIpsEstimateV1, PairedClusterIpsErrorV1> {
    let confidence = &plan.confidence;
    if confidence.plan_digest.is_zero()
        || confidence.assumptions_digest.is_zero()
        || !(1..=100_000).contains(&confidence.family_alpha_ppm)
        || !(1..=1024).contains(&confidence.simultaneous_comparisons)
        || !(2..=MAX_ROWS).contains(&confidence.minimum_clusters)
    {
        return Err(PairedClusterIpsErrorV1::InvalidPlan);
    }
    if candidate_rows.len() != baseline_rows.len() {
        return Err(PairedClusterIpsErrorV1::Pairing);
    }
    if assignments.len() != candidate_rows.len() || assignments.len() > MAX_ROWS {
        return Err(ClusterConfidenceError::AssignmentMismatch.into());
    }
    let candidate = estimate_ope(ope_plan, candidate_rows)?;
    let baseline = estimate_ope(ope_plan, baseline_rows)?;
    let mut assignment_map = BTreeMap::new();
    for assignment in assignments {
        if assignment_map
            .insert(&assignment.decision_id, &assignment.cluster_id)
            .is_some()
        {
            return Err(ClusterConfidenceError::DuplicateAssignment.into());
        }
    }
    let mut left: Vec<_> = candidate_rows.iter().collect();
    let mut right: Vec<_> = baseline_rows.iter().collect();
    left.sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    right.sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    let mut sizes: BTreeMap<&StableId, usize> = BTreeMap::new();
    let mut sum = 0_i128;
    let bound = i128::from(plan.maximum_policy_shift.raw());
    for (left, right) in left.into_iter().zip(right) {
        if left.decision_id != right.decision_id
            || left.chosen_action != right.chosen_action
            || left.complete_candidates != right.complete_candidates
            || left.finalized_outcome != right.finalized_outcome
            || left.outcome_observed_at != right.outcome_observed_at
            || left.outcome_evidence != right.outcome_evidence
            || left.actions.len() != right.actions.len()
        {
            return Err(PairedClusterIpsErrorV1::Pairing);
        }
        let cluster = assignment_map
            .get(&left.decision_id)
            .copied()
            .ok_or(ClusterConfidenceError::AssignmentMismatch)?;
        *sizes.entry(cluster).or_default() += 1;
        let mut a: Vec<_> = left.actions.iter().collect();
        let mut b: Vec<_> = right.actions.iter().collect();
        a.sort_by(|a, b| a.action_id.cmp(&b.action_id));
        b.sort_by(|a, b| a.action_id.cmp(&b.action_id));
        let mut totals = [0_i128; 3];
        let mut contribution = None;
        for (a, b) in a.into_iter().zip(b) {
            if a.action_id != b.action_id || a.behavior_probability != b.behavior_probability {
                return Err(PairedClusterIpsErrorV1::Pairing);
            }
            let m = i128::from(a.behavior_probability.raw());
            let c = i128::from(a.evaluation_probability.raw());
            let b = i128::from(b.evaluation_probability.raw());
            for (total, value) in totals.iter_mut().zip([m, c, b]) {
                *total = total
                    .checked_add(value)
                    .ok_or(PairedClusterIpsErrorV1::Arithmetic)?;
            }
            let delta = c - b;
            if delta.abs() * SCALE > bound * m {
                return Err(PairedClusterIpsErrorV1::PolicyDifference);
            }
            if a.action_id == left.chosen_action {
                let reward = left.finalized_outcome.ok_or(OpeError::PendingOutcome)?;
                let numerator = delta
                    .checked_mul(i128::from(reward.raw()))
                    .ok_or(PairedClusterIpsErrorV1::Arithmetic)?;
                contribution = Some(round_ratio(numerator, m)?);
            }
        }
        if totals != [SCALE; 3] {
            return Err(PairedClusterIpsErrorV1::ExactDistribution);
        }
        sum = sum
            .checked_add(contribution.ok_or(OpeError::UnknownChosenAction)?)
            .ok_or(PairedClusterIpsErrorV1::Arithmetic)?;
    }
    if sizes.len() < confidence.minimum_clusters {
        return Err(ClusterConfidenceError::InsufficientClusters.into());
    }
    let count = candidate_rows.len() as u128;
    let mut sum_squares = 0_u128;
    let mut largest_cluster_rows = 0;
    for size in sizes.values().copied() {
        largest_cluster_rows = largest_cluster_rows.max(size);
        let size = size as u128;
        sum_squares = sum_squares
            .checked_add(size * size)
            .ok_or(PairedClusterIpsErrorV1::Arithmetic)?;
    }
    let ratio = (2_000_000_u128 * u128::from(confidence.simultaneous_comparisons))
        .div_ceil(u128::from(confidence.family_alpha_ppm));
    let log_upper = u128::from((ratio - 1).ilog2() + 1);
    let radius = if bound == 0 {
        0
    } else {
        super::radius(2 * bound as u128, log_upper, sum_squares, count)?
    };
    let paired_difference = fixed(round_ratio(sum, count as i128)?)?;
    let difference_interval = super::interval(paired_difference, radius)?;
    let mut bytes = b"hepta.ope.paired-cluster-ips.v1".to_vec();
    for digest in [
        candidate.evidence_digest,
        baseline.evidence_digest,
        confidence.plan_digest,
        confidence.assumptions_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&confidence.family_alpha_ppm.to_be_bytes());
    bytes.extend_from_slice(&confidence.simultaneous_comparisons.to_be_bytes());
    bytes.extend_from_slice(&(confidence.minimum_clusters as u64).to_be_bytes());
    bytes.extend_from_slice(&plan.maximum_policy_shift.raw().to_be_bytes());
    for (decision, cluster) in assignment_map {
        push_id(&mut bytes, decision);
        push_id(&mut bytes, cluster);
    }
    for value in [
        paired_difference,
        difference_interval.lower,
        difference_interval.upper,
    ] {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    Ok(PairedClusterIpsEstimateV1 {
        candidate,
        baseline,
        paired_difference,
        difference_interval,
        cluster_count: sizes.len(),
        largest_cluster_rows,
        maximum_policy_shift: plan.maximum_policy_shift,
        evidence_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "ope_paired_confidence_tests.rs"]
mod tests;
