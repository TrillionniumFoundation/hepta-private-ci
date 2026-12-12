//! Behavioural anchoring for the existing bounded native dense fitter.
//! Anchor targets come from the immutable parent's integer evaluation. They
//! are optimization inputs, never held-out evidence or an adoption permission.

use std::time::Instant;

use codex_hepta_types::Digest32;

use crate::CellHeadFitSampleV1;
use crate::CellHeadFitV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgePlanV1;
use crate::CellHeadV1;
use crate::SharedFeatureBatchV1;
use crate::cell_head_ridge::FitObjective;
use crate::cell_head_ridge::fit_with_objective;
use crate::cell_head_ridge::validate_plan;
use crate::cell_head_ridge::validate_samples;

pub const CELL_HEAD_RETENTION_PROFILE_V1: &str = "cell-head-parent-output-retention-f64-q24-v1";

#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadRetentionPlanV1 {
    pub ridge: CellHeadRidgePlanV1,
    /// Coefficient of SUM squared error against native parent predictions.
    /// This is not a bound on unseen old-task error.
    pub anchor_weight: f64,
}

/// Caller-supplied provenance and parent-generation features. The caller
/// cannot supply anchor targets: they are evaluated from the pinned parent.
#[derive(Clone, Debug)]
pub struct CellHeadRetentionAnchorV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub features: SharedFeatureBatchV1,
}

/// Fit new targets while penalizing changes on a supplied anchor set.
///
/// The objective is SUM new error + lambda * SUM parameter drift + mu * SUM
/// anchor error. Both errors are affine FP64 predictions against Q24 targets;
/// anchor targets use the actual parent's integer predictions, including its
/// truncation. The final artifact and holdout evaluation use the existing Q24
/// path. All training and anchor identities are excluded from heldout scoring.
/// At most 256 combined rows and 64 features are admitted. No encoder, old-task
/// labels, uncertainty parameters, activation or authorization are learned.
pub fn fit_cell_head_ridge_retained(
    parent: &CellHeadV1,
    plan: &CellHeadRetentionPlanV1,
    samples: &[CellHeadFitSampleV1],
    anchors: &[CellHeadRetentionAnchorV1],
) -> Result<CellHeadFitV1, CellHeadRidgeError> {
    let started = Instant::now();
    validate_plan(parent, &plan.ridge)?;
    if !plan.anchor_weight.is_finite() || !(1e-6..=1e6).contains(&plan.anchor_weight) {
        return Err(CellHeadRidgeError::Plan);
    }
    if samples.is_empty()
        || anchors.is_empty()
        || samples.len() > 256
        || anchors.len() > 256 - samples.len()
    {
        return Err(CellHeadRidgeError::Samples);
    }
    // Validate caller-sized target vectors before cloning any training payload.
    validate_samples(parent, samples)?;
    let mut combined = samples.to_vec();
    for anchor in anchors {
        let output = parent
            .evaluate(&anchor.features)
            .map_err(CellHeadRidgeError::Head)?;
        let mut targets_q24 = output.action_logits_q24.to_vec();
        targets_q24.push(output.value_q24);
        combined.push(CellHeadFitSampleV1 {
            row_id: anchor.row_id,
            source_digest: anchor.source_digest,
            features: anchor.features.clone(),
            targets_q24,
        });
    }
    fit_with_objective(
        parent,
        &plan.ridge,
        &combined,
        FitObjective::Retained {
            training_rows: samples.len(),
            anchor_weight: plan.anchor_weight,
        },
        started,
    )
}

#[cfg(test)]
#[path = "cell_head_retention_tests.rs"]
mod tests;
