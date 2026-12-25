//! Exact probability construction for a bounded paired-policy difference.
//!
//! The inputs describe one complete context and one common action ordering.
//! A caller claiming a bound for all contexts must deploy this construction for
//! every context using the frozen behavior, baseline and proposal policies.
//! This module does not sample actions, establish real propensities, evaluate
//! outcomes, consume a holdout, or authorize policy adoption.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::ProbabilityQ32;

const SCALE: u64 = 1_u64 << 32;
const MAX_ACTIONS: usize = 128;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PairedPolicyProjectionErrorV1 {
    ActionLimit,
    MismatchedActions,
    InvalidDistribution,
    UnsupportedBaseline,
    Arithmetic,
}

impl fmt::Display for PairedPolicyProjectionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for PairedPolicyProjectionErrorV1 {}

/// Return an exactly normalized Q32 distribution with minimum L1 distance to
/// `proposal` among the distributions satisfying the paired difference bound.
///
/// For each action, the returned probability `c` obeys the exact inequality
/// `abs(c.raw() - baseline.raw()) * 2^32 <= maximum_ratio_change.raw() *
/// behavior.raw()`. Zero behavior support therefore remains zero. The baseline
/// must already have behavior support. All three distributions must sum to
/// exactly one, including the final raw unit; no renormalization is performed.
///
/// Input order resolves ties during mass repair. The caller must bind that
/// complete common order to its action identities. All products use u128; the
/// valid endpoint `ONE.raw() * ONE.raw()` is 2^64 and does not fit in u64.
/// Time and allocation are O(number of actions), with at most 128 actions.
pub fn project_paired_policy_v1(
    behavior: &[ProbabilityQ32],
    baseline: &[ProbabilityQ32],
    proposal: &[ProbabilityQ32],
    maximum_ratio_change: ProbabilityQ32,
) -> Result<Vec<ProbabilityQ32>, PairedPolicyProjectionErrorV1> {
    if behavior.is_empty() || behavior.len() > MAX_ACTIONS {
        return Err(PairedPolicyProjectionErrorV1::ActionLimit);
    }
    if behavior.len() != baseline.len() || baseline.len() != proposal.len() {
        return Err(PairedPolicyProjectionErrorV1::MismatchedActions);
    }
    for values in [behavior, baseline, proposal] {
        validate_distribution(values)?;
    }
    let mut bounds = Vec::with_capacity(behavior.len());
    let mut result = Vec::with_capacity(behavior.len());
    let mut total = 0_u64;
    for ((mu, old), proposed) in behavior.iter().zip(baseline).zip(proposal) {
        if mu.raw() == 0 && old.raw() != 0 {
            return Err(PairedPolicyProjectionErrorV1::UnsupportedBaseline);
        }
        let product = u128::from(maximum_ratio_change.raw())
            .checked_mul(u128::from(mu.raw()))
            .ok_or(PairedPolicyProjectionErrorV1::Arithmetic)?;
        let cap =
            u64::try_from(product >> 32).map_err(|_| PairedPolicyProjectionErrorV1::Arithmetic)?;
        let lower = old.raw().saturating_sub(cap);
        let upper = old
            .raw()
            .checked_add(cap)
            .ok_or(PairedPolicyProjectionErrorV1::Arithmetic)?
            .min(SCALE);
        let value = proposed.raw().clamp(lower, upper);
        total = total
            .checked_add(value)
            .ok_or(PairedPolicyProjectionErrorV1::Arithmetic)?;
        bounds.push((lower, upper));
        result.push(value);
    }
    if total < SCALE {
        let mut deficit = SCALE - total;
        for (value, (_, upper)) in result.iter_mut().zip(&bounds) {
            let increase = deficit.min(upper - *value);
            *value += increase;
            deficit -= increase;
        }
        if deficit != 0 {
            return Err(PairedPolicyProjectionErrorV1::Arithmetic);
        }
    } else if total > SCALE {
        let mut excess = total - SCALE;
        for (value, (lower, _)) in result.iter_mut().zip(&bounds) {
            let decrease = excess.min(*value - lower);
            *value -= decrease;
            excess -= decrease;
        }
        if excess != 0 {
            return Err(PairedPolicyProjectionErrorV1::Arithmetic);
        }
    }
    result
        .into_iter()
        .map(|raw| {
            ProbabilityQ32::from_raw(raw).map_err(|_| PairedPolicyProjectionErrorV1::Arithmetic)
        })
        .collect()
}

fn validate_distribution(values: &[ProbabilityQ32]) -> Result<(), PairedPolicyProjectionErrorV1> {
    let total = values.iter().try_fold(0_u64, |sum, value| {
        sum.checked_add(value.raw())
            .ok_or(PairedPolicyProjectionErrorV1::Arithmetic)
    })?;
    if total != SCALE {
        return Err(PairedPolicyProjectionErrorV1::InvalidDistribution);
    }
    Ok(())
}

#[cfg(test)]
#[path = "paired_policy_projection_tests.rs"]
mod tests;
