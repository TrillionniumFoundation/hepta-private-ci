//! Explicit target domains; missing value labels are never synthesized.

use super::*;

pub const CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-ridge-native-f64-q24-v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum TargetChannels {
    ActionAndValue,
    ActionOnlyOneHot,
}

impl TargetChannels {
    pub(crate) fn count(self, action_width: usize) -> usize {
        action_width + usize::from(self == Self::ActionAndValue)
    }

    pub(crate) fn accepts(self, action_width: usize, targets: &[i64]) -> bool {
        if targets.len() != self.count(action_width)
            || targets
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
        {
            return false;
        }
        match self {
            Self::ActionAndValue => true,
            Self::ActionOnlyOneHot => {
                targets.iter().filter(|v| **v == 1 << 24).count() == 1
                    && targets.iter().all(|v| *v == 0 || *v == 1 << 24)
            }
        }
    }

    pub(crate) fn fit_profile(self) -> &'static str {
        match self {
            Self::ActionAndValue => CELL_HEAD_RIDGE_PROFILE_V1,
            Self::ActionOnlyOneHot => CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1,
        }
    }

    pub(super) fn samples_domain(self) -> &'static [u8] {
        match self {
            Self::ActionAndValue => b"hepta.cell-head-ridge.samples.v1",
            Self::ActionOnlyOneHot => b"hepta.cell-head-action-only-onehot-ridge.samples.v1",
        }
    }
}

/// Read-only view of a distinct objective's receipt. The fit's plan/training
/// digests also use this profile's domains. No stats/certificate is implied.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CellHeadActionOnlyFitReceiptV1<'a> {
    pub objective_profile: &'static str,
    pub fit: &'a CellHeadFitReceiptV1,
}

/// Action-only fit with no conversion into an all-channel training capability.
#[derive(Clone, Debug)]
pub struct CellHeadActionOnlyFitV1 {
    inner: CellHeadFitV1,
}

impl CellHeadActionOnlyFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.inner.artifact()
    }
    pub fn receipt(&self) -> CellHeadActionOnlyFitReceiptV1<'_> {
        CellHeadActionOnlyFitReceiptV1 {
            objective_profile: CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1,
            fit: self.inner.receipt(),
        }
    }
    /// Scores only one-hot action targets on fresh actual batches. Frozen value
    /// and uncertainty are still computed by the full integer inference kernel.
    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.inner
            .evaluate_for_targets(head, samples, TargetChannels::ActionOnlyOneHot)
    }
}

/// SUM action squared error plus parent regularization on action parameters
/// only, including bias. Exactly one action label is Q24 one; all others zero.
/// Value/uncertainty parameters and abstain threshold remain byte-for-byte frozen.
pub fn fit_cell_head_action_only_ridge(
    parent: &CellHeadV1,
    plan: &CellHeadRidgePlanV1,
    samples: &[CellHeadFitSampleV1],
) -> Result<CellHeadActionOnlyFitV1, CellHeadRidgeError> {
    Ok(CellHeadActionOnlyFitV1 {
        inner: fit_with_objective(
            parent,
            plan,
            samples,
            FitObjective::ActionOnlyOneHot,
            Instant::now(),
        )?,
    })
}
