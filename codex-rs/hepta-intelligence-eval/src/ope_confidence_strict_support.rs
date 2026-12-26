//! Strict-support cluster estimator using the original complete interval pipeline.

use std::collections::BTreeMap;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use crate::push_id;
use super::ClusterAssignment;
use super::ClusterConfidenceError;
use super::ClusterConfidencePlan;
use super::ClusterOpeEstimate;
use super::MAX_ROWS;
use super::OpeInterval;
use super::OpePlan;
use super::OpeRow;
use super::SCALE;
use super::cluster_estimate_receipt_seal;
use super::fixed;
use super::interval;
use super::radius;
use super::round_ratio;
use super::super::strict_support::estimate_ope;
use super::super::strict_support::estimate_row;

/// Compute prespecified fixed-horizon intervals without approving a candidate.
///
/// Each decision must have exactly one cluster assignment. The caller must
/// cluster all dependent observations together; IDs alone cannot prove this.
/// Bounds use the PLAN'S weight ceiling, never a fitted or observed ceiling.
/// The ceiling is checked on unchosen legal actions too. A future-state ceiling
/// still needs external justification. An unresolved SNIPS denominator yields
/// [0, 1], not a discarded resample.
pub fn estimate_cluster_intervals(
    ope_plan: &OpePlan,
    plan: &ClusterConfidencePlan,
    rows: &[OpeRow],
    assignments: &[ClusterAssignment],
) -> Result<ClusterOpeEstimate, ClusterConfidenceError> {
    if plan.plan_digest.is_zero()
        || plan.assumptions_digest.is_zero()
        || !(1..=100_000).contains(&plan.family_alpha_ppm)
        || !(1..=1024).contains(&plan.simultaneous_comparisons)
        || !(2..=MAX_ROWS).contains(&plan.minimum_clusters)
        || ope_plan.maximum_weight < FixedQ32::ONE
    {
        return Err(ClusterConfidenceError::InvalidPlan);
    }
    if assignments.len() != rows.len() || assignments.len() > MAX_ROWS {
        return Err(ClusterConfidenceError::AssignmentMismatch);
    }
    let point = estimate_ope(ope_plan, rows)?;
    let mut assignment_map = BTreeMap::new();
    for assignment in assignments {
        if assignment_map
            .insert(&assignment.decision_id, &assignment.cluster_id)
            .is_some()
        {
            return Err(ClusterConfidenceError::DuplicateAssignment);
        }
    }
    let mut sizes: BTreeMap<&StableId, usize> = BTreeMap::new();
    let mut weight_sum = 0_i128;
    for row in rows {
        let cluster = assignment_map
            .get(&row.decision_id)
            .ok_or(ClusterConfidenceError::AssignmentMismatch)?;
        *sizes.entry(cluster).or_default() += 1;
        for action in &row.actions {
            let target = i128::from(action.evaluation_probability.raw()) * SCALE;
            let limit = i128::from(action.behavior_probability.raw())
                * i128::from(ope_plan.maximum_weight.raw());
            if target > limit {
                return Err(ClusterConfidenceError::WeightEnvelope);
            }
        }
        let (weight, _, _, _) = estimate_row(ope_plan, row)?;
        weight_sum = weight_sum
            .checked_add(weight)
            .ok_or(ClusterConfidenceError::Arithmetic)?;
    }
    if sizes.len() < plan.minimum_clusters {
        return Err(ClusterConfidenceError::InsufficientClusters);
    }
    let count = u128::try_from(rows.len()).map_err(|_| ClusterConfidenceError::Arithmetic)?;
    let mut sum_squares = 0_u128;
    let mut largest_cluster_rows = 0;
    for size in sizes.values().copied() {
        largest_cluster_rows = largest_cluster_rows.max(size);
        let size = u128::try_from(size).map_err(|_| ClusterConfidenceError::Arithmetic)?;
        sum_squares += size * size;
    }
    let probability_ratio = (6_000_000_u128 * u128::from(plan.simultaneous_comparisons))
        .div_ceil(u128::from(plan.family_alpha_ppm));
    let log_upper = u128::from((probability_ratio - 1).ilog2() + 1);
    let weight_range = u128::try_from(ope_plan.maximum_weight.raw())
        .map_err(|_| ClusterConfidenceError::Arithmetic)?;
    let weight_radius = radius(weight_range, log_upper, sum_squares, count)?;
    // Distribution normalization tolerates one Q32 unit; retain a range guard.
    let dr_range = (1_u128 << 32) + 2 * weight_range + 2;
    let dr_radius = radius(dr_range, log_upper, sum_squares, count)?;
    let count = i128::try_from(count).map_err(|_| ClusterConfidenceError::Arithmetic)?;
    let ips = interval(point.ips, weight_radius)?;
    let doubly_robust = interval(point.doubly_robust, dr_radius)?;
    let weight_mean = interval(fixed(round_ratio(weight_sum, count)?)?, weight_radius)?;
    let snips = if weight_mean.lower <= FixedQ32::ZERO {
        OpeInterval {
            lower: FixedQ32::ZERO,
            upper: FixedQ32::ONE,
        }
    } else {
        let numerator_low = u128::try_from(ips.lower.raw().max(0))
            .map_err(|_| ClusterConfidenceError::Arithmetic)?;
        let numerator_high = u128::try_from(ips.upper.raw().max(0))
            .map_err(|_| ClusterConfidenceError::Arithmetic)?;
        let denominator_low = u128::try_from(weight_mean.lower.raw())
            .map_err(|_| ClusterConfidenceError::Arithmetic)?;
        let denominator_high = u128::try_from(weight_mean.upper.raw())
            .map_err(|_| ClusterConfidenceError::Arithmetic)?;
        let lower = ((numerator_low << 32) / denominator_high).min(1_u128 << 32);
        let upper = (numerator_high << 32)
            .div_ceil(denominator_low)
            .min(1_u128 << 32);
        OpeInterval {
            lower: fixed(i128::try_from(lower).map_err(|_| ClusterConfidenceError::Arithmetic)?)?,
            upper: fixed(i128::try_from(upper).map_err(|_| ClusterConfidenceError::Arithmetic)?)?,
        }
    };
    let mut bytes = b"hepta.ope.cluster-hoeffding.v1".to_vec();
    bytes.extend_from_slice(point.evidence_digest.as_array());
    bytes.extend_from_slice(plan.plan_digest.as_array());
    bytes.extend_from_slice(plan.assumptions_digest.as_array());
    bytes.extend_from_slice(&plan.family_alpha_ppm.to_be_bytes());
    bytes.extend_from_slice(&plan.simultaneous_comparisons.to_be_bytes());
    bytes.extend_from_slice(
        &u64::try_from(plan.minimum_clusters)
            .map_err(|_| ClusterConfidenceError::Arithmetic)?
            .to_be_bytes(),
    );
    for (decision, cluster) in assignment_map {
        push_id(&mut bytes, decision);
        push_id(&mut bytes, cluster);
    }
    for bounds in [ips, snips, doubly_robust, weight_mean] {
        bytes.extend_from_slice(&bounds.lower.raw().to_be_bytes());
        bytes.extend_from_slice(&bounds.upper.raw().to_be_bytes());
    }
    let mut receipt = ClusterOpeEstimate {
        point,
        cluster_count: sizes.len(),
        largest_cluster_rows,
        ips,
        snips,
        doubly_robust,
        weight_mean,
        evidence_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
        receipt_seal: Digest32::ZERO,
    };
    receipt.receipt_seal = cluster_estimate_receipt_seal(&receipt)?;
    Ok(receipt)
}

