// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! A closed terminal-word permutation and its nonnegative normalized-law Delta.
//!
//! This module authenticates no external model or State by itself. Its only
//! production caller must already own an admitted unchanged checkpoint, the
//! native legal mask and the same State's NormalizedLaw::endpoint closure.
//! No wire input may construct a Decision, a posterior band or a Delta witness.

use super::b49;
use super::policy_interval::Band;
use anyhow::{bail, ensure, Result};
use serde::Serialize;

pub const PROFILE: &str =
    "hepta.joint-renewal.analytic-terminal-permutation.normalized-policy-delta-guard.v1";
pub const ARITHMETIC: &str = "hepta.terminal-score-word-permutation.nonnegative-delta.f64.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum KeepReason {
    StopOrContinuationWinner,
    EqualTerminalScores,
    UnresolvedPosterior,
    CertifiedBaselineDirection,
}

/// Fields are private: only the checked lazy operator can create this witness.
#[derive(Clone, Copy, Debug)]
pub(super) struct PermutationDecision {
    scores: [f64; 6],
    baseline_action: usize,
    candidate_action: usize,
    endpoint_band: Option<Band>,
    keep_reason: Option<KeepReason>,
}

impl PermutationDecision {
    pub(super) fn scores(self) -> [f64; 6] {
        self.scores
    }

    pub(super) fn baseline_action(self) -> usize {
        self.baseline_action
    }

    pub(super) fn candidate_action(self) -> usize {
        self.candidate_action
    }

    pub(super) fn endpoint_band(self) -> Option<Band> {
        self.endpoint_band
    }

    pub(super) fn keep_reason(self) -> Option<KeepReason> {
        self.keep_reason
    }

    /// Counts successful actual endpoint closure calls in this returned decision.
    /// A callback error returns Err, not a fabricated successful zero-call row.
    pub(super) fn policy_gate_calls(self) -> usize {
        usize::from(self.endpoint_band.is_some())
    }

    pub(super) fn swapped(self) -> bool {
        self.baseline_action != self.candidate_action
    }
}

fn normalized_probability_band(band: Band) -> Result<Band> {
    let checked = Band::checked(band.lo, band.hi)?;
    ensure!(
        checked.lo >= 0. && checked.hi <= 1.,
        "terminal permutation requires an admitted normalized probability band"
    );
    Ok(checked)
}

/// Copy the old terminal pair; call the admitted endpoint only at a distinct
/// old terminal winner. No arithmetic is performed on any policy score.
pub(super) fn permute_terminal_scores(
    before: [f64; 6],
    legal: [bool; 6],
    endpoint: impl FnOnce() -> Result<Band>,
) -> Result<PermutationDecision> {
    ensure!(
        before.iter().all(|value| value.is_finite())
            && before[0] == 0.
            && legal[0]
            && legal[4]
            && legal[5],
        "terminal permutation requires finite scores, zero STOP and legal terminal pair"
    );
    let baseline_action = b49::chosen(&before, &legal);
    let mut decision = PermutationDecision {
        scores: before,
        baseline_action,
        candidate_action: baseline_action,
        endpoint_band: None,
        keep_reason: Some(KeepReason::StopOrContinuationWinner),
    };
    if !matches!(baseline_action, 4 | 5) {
        return Ok(decision);
    }
    // Numeric equality intentionally includes +0 == -0.
    if before[4] == before[5] {
        decision.keep_reason = Some(KeepReason::EqualTerminalScores);
        return Ok(decision);
    }
    let band = normalized_probability_band(endpoint()?)?;
    decision.endpoint_band = Some(band);
    let desired = if band.lo > 0.5 {
        5
    } else if band.hi < 0.5 {
        4
    } else {
        decision.keep_reason = Some(KeepReason::UnresolvedPosterior);
        return Ok(decision);
    };
    if desired == baseline_action {
        decision.keep_reason = Some(KeepReason::CertifiedBaselineDirection);
        return Ok(decision);
    }
    // Explicit word moves preserve signed zero and the complete old multiset.
    decision.scores[4] = f64::from_bits(before[5].to_bits());
    decision.scores[5] = f64::from_bits(before[4].to_bits());
    decision.candidate_action = b49::chosen(&decision.scores, &legal);
    decision.keep_reason = None;
    ensure!(
        decision.candidate_action == desired
            && before[..4]
                .iter()
                .zip(&decision.scores[..4])
                .all(|(old, new)| old.to_bits() == new.to_bits())
            && decision.scores[4].to_bits() == before[5].to_bits()
            && decision.scores[5].to_bits() == before[4].to_bits(),
        "terminal permutation violates its word or first-index action witness"
    );
    Ok(decision)
}

/// An enclosure whose exact target is additionally proved nonnegative.
///
/// There is deliberately no public Band-to-witness conversion. The closed
/// constructors cover unchanged terminal actions, certified direction swaps,
/// nonnegative normalized probability products, sums and independent
/// intersections. The caller must separately prove the same continuation
/// action/fee/DAG law before interpreting a weighted sum as policy Delta.
#[derive(Clone, Copy, Debug)]
pub(super) struct NonNegativeDeltaBand {
    inner: Band,
}

impl NonNegativeDeltaBand {
    pub(super) fn zero() -> Self {
        Self {
            inner: Band::point(0.),
        }
    }

    /// Only terminal decisions can supply an immediate Delta. In particular,
    /// an unchanged continuation action may have a positive future Delta and
    /// cannot be replaced by zero through this constructor.
    pub(super) fn from_decision(decision: &PermutationDecision) -> Result<Self> {
        let old = decision.baseline_action;
        let new = decision.candidate_action;
        ensure!(
            matches!(old, 0 | 4 | 5) && matches!(new, 0 | 4 | 5),
            "nonnegative terminal Delta requires terminal actions"
        );
        if old == new {
            return Ok(Self::zero());
        }
        let endpoint = decision
            .endpoint_band
            .ok_or_else(|| anyhow::anyhow!("swapped terminal lacks its endpoint witness"))?;
        let endpoint = normalized_probability_band(endpoint)?;
        // Subtract one half before scaling. 2*P-1 followed by another
        // scale can erase the positive lower bound at next_up(0.5).
        let gap = match (old, new) {
            (4, 5) => {
                ensure!(
                    endpoint.lo > 0.5,
                    "positive-channel direction is not certified"
                );
                endpoint.sub(Band::point(0.5))?
            }
            (5, 4) => {
                ensure!(
                    endpoint.hi < 0.5,
                    "negative-channel direction is not certified"
                );
                Band::point(0.5).sub(endpoint)?
            }
            _ => bail!("a terminal permutation cannot change STOP"),
        };
        let gain = gap.scale(4.)?;
        // The adjacent binary64 neighbors of one half are normal, so this
        // stable local construction must retain a strictly positive lower end.
        ensure!(
            gain.lo > 0.,
            "certified terminal direction lost its stable positive lower bound"
        );
        Self::close_proven_nonnegative(gain)
    }

    pub(super) fn band(self) -> Band {
        self.inner
    }

    /// The supplied band must be the admitted same-law normalized edge band.
    /// This check rejects negative, super-unit, unordered and nonfinite input;
    /// it does not turn an arbitrary caller's number into an authenticated law.
    pub(super) fn weighted(self, probability: Band) -> Result<Self> {
        let probability = normalized_probability_band(probability)?;
        if self.inner.hi == 0. || probability.hi == 0. {
            return Ok(Self::zero());
        }
        let product = self.inner.multiply(probability)?;
        // Both exact factors are nonnegative. Directed rounding may produce
        // -MIN_SUBNORMAL from an exact/rounded zero; intersecting with [0,+inf)
        // uses this constructor's established sign proof.
        Self::close_proven_nonnegative(product)
    }

    pub(super) fn add(self, other: Self) -> Result<Self> {
        let sum = self.inner.add(other.inner)?;
        Self::close_proven_nonnegative(sum)
    }

    /// Both bands must enclose the same exact policy Delta. Negative or empty
    /// contradictions are errors; no arbitrary sign clamp replaces this check.
    pub(super) fn intersect_independent(self, independent: Band) -> Result<Self> {
        let independent = Band::checked(independent.lo, independent.hi)?;
        let joint = self.inner.intersect(independent)?;
        ensure!(joint.lo >= 0., "nonnegative Delta invariant was lost");
        Ok(Self { inner: joint })
    }

    /// Private and used only after a local direction or nonnegative algebra
    /// proof. In particular, independent candidate-minus-baseline intervals
    /// never enter through this method.
    fn close_proven_nonnegative(enclosure: Band) -> Result<Self> {
        let checked = Band::checked(enclosure.lo, enclosure.hi)?;
        ensure!(
            checked.hi >= 0.,
            "nonnegative Delta proof contradicts its enclosure"
        );
        Ok(Self {
            inner: Band::checked(checked.lo.max(0.), checked.hi)?,
        })
    }
}

#[cfg(test)]
#[path = "terminal_permutation_tests.rs"]
mod tests;
