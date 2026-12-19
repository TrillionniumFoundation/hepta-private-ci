//! Fixed-parent action-only moments under a validated declared interpretation.
//! No value target is synthesized and no source or use authority is conferred.

use super::RowIdentity;
use super::core;
use super::core::MomentData;
use super::core::MomentView;
use super::core::StatisticsObjective;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadEvaluationV1;
use crate::CellHeadFitReceiptV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadFitV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgePlanV1;
use crate::CellHeadV1;
use crate::CellScopeV1;
use crate::cell_head_ridge::TargetChannels;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "cell_head_action_only_certificate.rs"]
mod certificate;
pub use certificate::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1;
pub use certificate::CellHeadActionOnlyCertificateV1;

#[path = "cell_head_action_only_source_set.rs"]
mod source_set;
pub use source_set::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
pub use source_set::CellHeadActionOnlySourceSetFitReceiptV1;
pub use source_set::CellHeadActionOnlySourceSetFitV1;
pub use source_set::CellHeadActionOnlySourceSetV1;

pub const CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1: &str =
    "cell-head-action-only-onehot-statistics-i128-f64-q24-v1";

/// Unit-weight SUM-ridge data, bounded to 256 rows and 64 non-bias features.
/// The RHS contains exactly a action rows. The full parent and declared scope,
/// candidate order, route policy and target recipe must match when merging.
/// These are validated content bindings, not proof of label truth or consent.
/// Accumulation and merge costs are outside subsequent fit timing and budget.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyStatisticsV1 {
    parent: CellHeadV1,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    head_scope: CellScopeV1,
    context_digest: Digest32,
    rows: Vec<RowIdentity>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
}

impl CellHeadActionOnlyStatisticsV1 {
    /// Requires the actual canonical parent and genuine owner-produced batches.
    /// All borrowed samples are checked before moment allocation or retained
    /// context copies. Context validation separately hashes the bounded parent.
    /// Persisted feature vectors cannot mint batch authority.
    pub fn from_samples(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        head_scope: &CellScopeV1,
        parent: &CellHeadArtifactV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<Self, CellHeadRidgeError> {
        if head_scope.principal_digest.is_zero() {
            return Err(CellHeadRidgeError::Binding);
        }
        let context_digest = supervision
            .context_digest(
                binding,
                head_scope,
                parent,
                TargetChannels::ActionOnlyOneHot,
            )
            .map_err(|_| CellHeadRidgeError::Binding)?;
        let MomentData {
            rows,
            gram_q48,
            rhs_q48,
        } = core::accumulate(
            parent.head(),
            samples,
            StatisticsObjective::ActionOnlyOneHot { context_digest },
        )?;
        Ok(Self {
            parent: parent.head().clone(),
            binding: binding.clone(),
            supervision: supervision.clone(),
            head_scope: head_scope.clone(),
            context_digest,
            rows,
            gram_q48,
            rhs_q48,
        })
    }

    /// Validate all context, disjoint row IDs and bounded arithmetic before
    /// mutation. Failed merges preserve the complete original object.
    pub fn merge(&mut self, other: &Self) -> Result<(), CellHeadRidgeError> {
        if self.binding != other.binding
            || self.supervision != other.supervision
            || self.head_scope != other.head_scope
        {
            return Err(CellHeadRidgeError::Binding);
        }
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

    /// Subtract a complete matching contribution under the same fixed parent,
    /// declared source/head scopes and action interpretation. Full removal is
    /// None; every nonempty remainder retains the original one-hot objective.
    /// No input changes on success or failure. The host must independently
    /// authorize and persist withdrawal and invalidate affected published uses.
    pub fn subtract(&self, contribution: &Self) -> Result<Option<Self>, CellHeadRidgeError> {
        if self.binding != contribution.binding
            || self.supervision != contribution.supervision
            || self.head_scope != contribution.head_scope
        {
            return Err(CellHeadRidgeError::Binding);
        }
        Ok(self
            .moments()
            .subtract(contribution.moments())?
            .map(|data| Self {
                parent: self.parent.clone(),
                binding: self.binding.clone(),
                supervision: self.supervision.clone(),
                head_scope: self.head_scope.clone(),
                context_digest: self.context_digest,
                rows: data.rows,
                gram_q48: data.gram_q48,
                rhs_q48: data.rhs_q48,
            }))
    }

    pub fn context_digest(&self) -> Digest32 {
        self.context_digest
    }

    /// Bind already accumulated moments to the complete admitted row set without
    /// recomputing Gram/RHS. All fields were privately constructed from validated
    /// owner batches; equal caller-supplied summary digests are insufficient.
    pub(crate) fn validate_update_inputs(
        &self,
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        head_scope: &CellScopeV1,
        parent: &CellHeadArtifactV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<(), CellHeadRidgeError> {
        if self.parent != *parent.head()
            || self.binding != *binding
            || self.supervision != *supervision
            || self.head_scope != *head_scope
        {
            return Err(CellHeadRidgeError::Binding);
        }
        crate::cell_head_ridge::validate_samples_for_targets(
            parent.head(),
            samples,
            TargetChannels::ActionOnlyOneHot,
        )?;
        let mut rows: Vec<_> = samples
            .iter()
            .map(|sample| {
                RowIdentity::from_sample(sample, CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1)
            })
            .collect();
        rows.sort_by_key(|row| row.row_id.into_array());
        if self.rows != rows {
            return Err(CellHeadRidgeError::Samples);
        }
        Ok(())
    }

    pub fn digest(&self) -> Digest32 {
        self.moments().digest()
    }

    /// Add the fixed parent's prior once, solve only action rows, then freeze
    /// value/uncertainty/threshold bytes. FP64 solve and Q24 rounding remain
    /// numerical steps; arbitrary per-row fits need not round identically.
    pub fn fit(
        &self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
    ) -> Result<CellHeadActionOnlyStatisticsFitV1, CellHeadRidgeError> {
        let started = Instant::now();
        Ok(CellHeadActionOnlyStatisticsFitV1 {
            inner: self.moments().fit(parent, plan, started)?,
            context_digest: self.context_digest,
        })
    }

    fn moments(&self) -> MomentView<'_> {
        MomentView {
            parent: &self.parent,
            rows: &self.rows,
            gram_q48: &self.gram_q48,
            rhs_q48: &self.rhs_q48,
            objective: StatisticsObjective::ActionOnlyOneHot {
                context_digest: self.context_digest,
            },
        }
    }
}

/// A separate moments-fit profile, never the per-row ActionOnly profile.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CellHeadActionOnlyStatisticsFitReceiptV1<'a> {
    pub profile: &'static str,
    pub context_digest: Digest32,
    pub fit: &'a CellHeadFitReceiptV1,
}

/// No conversion into an all-channel fit or a per-row profile is exposed.
#[derive(Clone, Debug)]
pub struct CellHeadActionOnlyStatisticsFitV1 {
    inner: CellHeadFitV1,
    context_digest: Digest32,
}

impl CellHeadActionOnlyStatisticsFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.inner.artifact()
    }

    pub fn receipt(&self) -> CellHeadActionOnlyStatisticsFitReceiptV1<'_> {
        CellHeadActionOnlyStatisticsFitReceiptV1 {
            profile: CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1,
            context_digest: self.context_digest,
            fit: self.inner.receipt(),
        }
    }

    /// Scores genuine one-hot action labels. Actual inference still computes
    /// all a+2 channels; parameter freezing alone is not a retention proof.
    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.inner
            .evaluate_for_targets(head, samples, TargetChannels::ActionOnlyOneHot)
    }
}

#[cfg(test)]
#[path = "cell_head_action_only_statistics_tests.rs"]
mod tests;
