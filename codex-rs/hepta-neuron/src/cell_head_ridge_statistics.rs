//! Conditional SUM-ridge research over one fixed Q24 feature space.
//! Integer data moments merge exactly; the parent prior is added only at fit.
//! IDs assert provenance, not consent, independent users, adoption or rewards.

use super::CellHeadFitSampleV1;
use super::CellHeadFitV1;
use super::CellHeadRidgeError;
use super::CellHeadRidgePlanV1;
use crate::CellHeadV1;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "cell_head_ridge_statistics_core.rs"]
mod core;
use self::core::MomentData;
use self::core::MomentView;
use self::core::StatisticsObjective;

#[path = "cell_head_action_only_statistics.rs"]
mod action_only;
pub use action_only::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1;
pub use action_only::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
pub use action_only::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
pub use action_only::CellHeadActionOnlyCertificateV1;
pub use action_only::CellHeadActionOnlySourceSetFitReceiptV1;
pub use action_only::CellHeadActionOnlySourceSetFitV1;
pub use action_only::CellHeadActionOnlySourceSetV1;
pub use action_only::CellHeadActionOnlyStatisticsFitReceiptV1;
pub use action_only::CellHeadActionOnlyStatisticsFitV1;
pub use action_only::CellHeadActionOnlyStatisticsV1;

#[path = "cell_head_ridge_certificate.rs"]
mod certificate;
pub use certificate::CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1;
pub use certificate::CellHeadRidgeCertificateV1;
pub use certificate::CellHeadRidgeGapUpperBoundV1;

#[path = "cell_head_ridge_interval.rs"]
mod interval;
pub use interval::CELL_HEAD_RIDGE_INTERVAL_STATISTICS_PROFILE_V1;
pub use interval::CellHeadRidgeIntervalFitReceiptV1;
pub use interval::CellHeadRidgeIntervalFitV1;
pub use interval::CellHeadRidgeQualificationV1;

pub const CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1: &str =
    "cell-head-affine-ridge-statistics-i128-f64-q24-v1";
const Q: i128 = 1 << 24;
const MAX_ROWS: usize = 256;

#[derive(Clone, Debug, Eq, PartialEq)]
struct RowIdentity {
    row_id: Digest32,
    input_digest: Digest32,
    content_digest: Digest32,
}

/// Bounded, unit-weight data statistics for the exact same immutable parent.
///
/// Includes affine bias in Q48 Gram/RHS, never a prior or fitted parameters.
/// No serialization, arbitrary weights, decay, anchors or source admission
/// is supplied. Construction and merge work happen before, and outside, fit's
/// timing/solver budget. Up to 256 rows and 64 non-bias features are admitted.
/// Private fields keep matrix values and row commitments inseparable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadRidgeStatisticsV1 {
    parent: CellHeadV1,
    rows: Vec<RowIdentity>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
}

impl CellHeadRidgeStatisticsV1 {
    /// Validate every borrowed row before allocating matrices or cloning data.
    pub fn from_samples(
        parent: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<Self, CellHeadRidgeError> {
        let MomentData {
            rows,
            gram_q48,
            rhs_q48,
        } = core::accumulate(parent, samples, StatisticsObjective::ActionAndValue)?;
        Ok(Self {
            parent: parent.clone(),
            rows,
            gram_q48,
            rhs_q48,
        })
    }

    /// Merge only disjoint event IDs from the same parent and feature ABI.
    /// Rejected binding, row budget, duplicates or arithmetic leave self intact.
    /// Equal inputs with distinct row IDs remain valid observations.
    pub fn merge(&mut self, other: &Self) -> Result<(), CellHeadRidgeError> {
        let MomentData {
            rows,
            gram_q48,
            rhs_q48,
        } = self.moments().merge(other.moments())?;
        self.rows = rows;
        self.gram_q48 = gram_q48;
        self.rhs_q48 = rhs_q48;
        Ok(())
    }

    /// Subtract an exact admitted subset without modifying either input.
    /// Full removal returns None; no empty-statistics fit is introduced.
    /// The fixed parent's prior is excluded from both data matrices and is
    /// still added once at fit. Unknown, repeated or changed rows are refused.
    /// This is numerical subtraction, not consent verification, durable ledger
    /// mutation, erasure of retained copies or revocation of published models.
    pub fn subtract(&self, contribution: &Self) -> Result<Option<Self>, CellHeadRidgeError> {
        Ok(self
            .moments()
            .subtract(contribution.moments())?
            .map(|data| Self {
                parent: self.parent.clone(),
                rows: data.rows,
                gram_q48: data.gram_q48,
                rhs_q48: data.rhs_q48,
            }))
    }

    /// Canonical content identity, independent of row, shard or merge order.
    /// A matching hash proves content identity, not truth of source assertions.
    pub fn digest(&self) -> Digest32 {
        self.moments().digest()
    }

    /// Reuse the qualified FP64 solver and Q24 artifact format under a distinct
    /// fitting profile. Integer moments are converted once, then lambda and the
    /// parent are added once. FP64 and final rounding remain numerical steps;
    /// equality with the older per-row FP64 profile is not promised at half ties.
    /// Receipt timing and multiply-add budget cover this fit only, not previously
    /// performed integer accumulation/merges. Every result has DENY_ALL authority.
    pub fn fit(
        &self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
    ) -> Result<CellHeadFitV1, CellHeadRidgeError> {
        let started = Instant::now();
        self.moments().fit(parent, plan, started)
    }

    fn moments(&self) -> MomentView<'_> {
        MomentView {
            parent: &self.parent,
            rows: &self.rows,
            gram_q48: &self.gram_q48,
            rhs_q48: &self.rhs_q48,
            objective: StatisticsObjective::ActionAndValue,
        }
    }
}

#[cfg(test)]
#[path = "cell_head_ridge_statistics_tests.rs"]
mod tests;
