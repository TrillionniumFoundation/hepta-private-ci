//! Parent-regularized dense-head fitting, isolated from consensus and adoption.
//! SUM squared error + lambda * SUM squared distance to the parent, including
//! bias. Only action/value rows train; uncertainty and abstention stay frozen.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::CellHeadArtifactV1;
use crate::CellHeadError;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_head_ridge_solver;

#[path = "cell_head_dual_ridge.rs"]
mod dual_ridge;
pub use dual_ridge::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use dual_ridge::CellHeadDualActionOnlyFitReceiptV1;
pub use dual_ridge::CellHeadDualActionOnlyFitV1;
pub use dual_ridge::fit_cell_head_action_only_dual_ridge;

#[path = "cell_head_ridge_targets.rs"]
mod targets;
pub use targets::CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1;
pub use targets::CellHeadActionOnlyFitReceiptV1;
pub use targets::CellHeadActionOnlyFitV1;
pub(crate) use targets::TargetChannels;
pub use targets::fit_cell_head_action_only_ridge;

#[path = "cell_head_dual.rs"]
mod dual;
#[path = "cell_head_ridge_statistics.rs"]
mod statistics;
pub use dual::CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1;
pub use dual::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1;
pub use dual::CellHeadActionOnlyDualBudgetV1;
pub use dual::CellHeadActionOnlyDualCostV1;
pub use dual::CellHeadActionOnlyDualFitV1;
pub use dual::CellHeadActionOnlyDualPlanV1;
pub use dual::CellHeadActionOnlyDualReceiptV1;
pub use dual::CellHeadDualGapThresholdV1;
pub use dual::fit_cell_head_action_only_dual;
pub use statistics::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1;
pub use statistics::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
pub use statistics::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
pub use statistics::CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1;
pub use statistics::CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1;
pub use statistics::CellHeadActionOnlyCertificateV1;
pub use statistics::CellHeadActionOnlySourceSetFitReceiptV1;
pub use statistics::CellHeadActionOnlySourceSetFitV1;
pub use statistics::CellHeadActionOnlySourceSetV1;
pub use statistics::CellHeadActionOnlyStatisticsFitReceiptV1;
pub use statistics::CellHeadActionOnlyStatisticsFitV1;
pub use statistics::CellHeadActionOnlyStatisticsV1;
pub use statistics::CellHeadRidgeCertificateV1;
pub use statistics::CellHeadRidgeGapUpperBoundV1;
pub use statistics::CellHeadRidgeStatisticsV1;
pub(crate) use statistics::HistoricalDualRow;
pub(crate) use statistics::verify_dual_history;

pub const CELL_HEAD_RIDGE_PROFILE_V1: &str = "cell-head-affine-ridge-native-f64-q24-v1";
const Q24: f64 = 16_777_216.0;

#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadRidgePlanV1 {
    pub ridge: f64,
    pub maximum_parameter_delta_q24: i64,
    /// FP64 matrix/vector payload only; excludes inputs, Q24 artifacts, hashing,
    /// allocator metadata and process RSS. Admission precedes solver allocation.
    pub maximum_solver_payload_bytes: u64,
    /// Dot-product terms and prior multiply-adds; not total FLOPs or wall time.
    pub maximum_solver_multiply_adds: u64,
}

/// IDs and source digests are caller assertions, not authorization or consent.
#[derive(Clone, Debug)]
pub struct CellHeadFitSampleV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub features: SharedFeatureBatchV1,
    /// Legacy fits require action logits followed by value. The explicitly
    /// named ActionOnly profile requires only one-hot action labels. Neither
    /// profile accepts an uncertainty training label.
    pub targets_q24: Vec<i64>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadFitReceiptV1 {
    pub parent_head_digest: Digest32,
    pub candidate_head_digest: Digest32,
    pub training_digest: Digest32,
    pub plan_digest: Digest32,
    pub training_rows: usize,
    pub solver_payload_bytes_bound: u64,
    pub solver_multiply_adds: u64,
    pub condition_estimate: f64,
    pub maximum_relative_residual: f64,
    pub maximum_parameter_delta_q24: i64,
    /// Local time inside fit, including validation/freeze; excludes encoding/eval.
    pub fit_elapsed_nanos: u128,
    pub solver_elapsed_nanos: u128,
    pub freeze_elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug)]
pub struct CellHeadFitV1 {
    artifact: CellHeadArtifactV1,
    receipt: CellHeadFitReceiptV1,
    training_ids: Vec<Digest32>,
    training_inputs: Vec<Digest32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadEvaluationV1 {
    pub head_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub rows: usize,
    pub target_values: usize,
    pub squared_error_q48: u128,
    pub maximum_absolute_error_q24: u64,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

impl CellHeadFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        &self.artifact
    }
    pub fn receipt(&self) -> &CellHeadFitReceiptV1 {
        &self.receipt
    }

    /// Evaluates the supplied, possibly cold-loaded head using the original
    /// integer kernel. Fresh candidate-generation batches must come from an
    /// encoder owner; no feature generation is relabeled here. No quality gate
    /// or adoption is inferred from these descriptive held-out measurements.
    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.evaluate_for_targets(head, samples, TargetChannels::ActionAndValue)
    }

    fn evaluate_for_targets(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
        channels: TargetChannels,
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        let started = Instant::now();
        if head.head_digest() != self.receipt.candidate_head_digest {
            return Err(CellHeadRidgeError::Binding);
        }
        validate_samples_for_targets(head, samples, channels)?;
        let mut squared_error_q48 = 0;
        let mut maximum_absolute_error_q24 = 0;
        for sample in samples {
            if self.training_ids.contains(&sample.row_id)
                || self
                    .training_inputs
                    .contains(&sample.features.input_digest())
            {
                return Err(CellHeadRidgeError::SplitOverlap);
            }
            let output = head
                .evaluate(&sample.features)
                .map_err(CellHeadRidgeError::Head)?;
            for (predicted, target) in output
                .action_logits_q24
                .iter()
                .chain(std::iter::once(&output.value_q24))
                .zip(&sample.targets_q24)
            {
                let error = (i128::from(*predicted) - i128::from(*target)).unsigned_abs();
                squared_error_q48 += error * error;
                maximum_absolute_error_q24 = maximum_absolute_error_q24.max(error as u64);
            }
        }
        let evaluation_digest = samples_digest(samples, channels);
        Ok(CellHeadEvaluationV1 {
            head_digest: head.head_digest(),
            evaluation_digest,
            rows: samples.len(),
            target_values: samples.len() * channels.count(head.action_width()),
            squared_error_q48,
            maximum_absolute_error_q24,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

pub fn fit_cell_head_ridge(
    parent: &CellHeadV1,
    plan: &CellHeadRidgePlanV1,
    samples: &[CellHeadFitSampleV1],
) -> Result<CellHeadFitV1, CellHeadRidgeError> {
    fit_with_objective(parent, plan, samples, FitObjective::Parent, Instant::now())
}

#[derive(Clone, Copy)]
pub(crate) enum FitObjective {
    Parent,
    ActionOnlyOneHot,
    Retained {
        training_rows: usize,
        anchor_weight: f64,
    },
}

pub(crate) fn validate_plan(
    parent: &CellHeadV1,
    plan: &CellHeadRidgePlanV1,
) -> Result<(), CellHeadRidgeError> {
    if parent.input_width() > 64
        || !plan.ridge.is_finite()
        || plan.ridge <= 0.0
        || plan.ridge > 1e6
        || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&plan.maximum_parameter_delta_q24)
    {
        return Err(CellHeadRidgeError::Plan);
    }
    Ok(())
}

pub(crate) fn fit_with_objective(
    parent: &CellHeadV1,
    plan: &CellHeadRidgePlanV1,
    samples: &[CellHeadFitSampleV1],
    objective: FitObjective,
    started: Instant,
) -> Result<CellHeadFitV1, CellHeadRidgeError> {
    validate_plan(parent, plan)?;
    let channels = match objective {
        FitObjective::ActionOnlyOneHot => TargetChannels::ActionOnlyOneHot,
        FitObjective::Parent | FitObjective::Retained { .. } => TargetChannels::ActionAndValue,
    };
    validate_samples_for_targets(parent, samples, channels)?;
    let d = parent.input_width();
    let p = d + 1;
    let k = channels.count(parent.action_width());
    let n = samples.len() as u64;
    let pu = p as u64;
    let ku = k as u64;
    let payload = 8 * (2 * pu * pu + 2 * ku * pu + 4 * pu);
    // Full Gram/RHS + prior, Cholesky inner products, p inverse-column and k
    // RHS triangular solves, and their full p-by-p residual products.
    let mut terms =
        n * pu * (pu + ku) + ku * pu + (pu * pu * pu - pu) / 6 + (pu + ku) * pu * (2 * pu - 1);
    if let FitObjective::Retained { training_rows, .. } = objective {
        // Each retained product also multiplies by its objective weight.
        terms += (samples.len() - training_rows) as u64 * pu * (pu + ku);
    }
    if payload > plan.maximum_solver_payload_bytes || terms > plan.maximum_solver_multiply_adds {
        return Err(CellHeadRidgeError::Budget);
    }
    let mut gram = vec![0.0; p * p];
    let mut rhs = vec![0.0; k * p];
    for (index, sample) in samples.iter().enumerate() {
        let weight = match objective {
            FitObjective::Retained {
                training_rows,
                anchor_weight,
            } if index >= training_rows => anchor_weight,
            FitObjective::Parent
            | FitObjective::ActionOnlyOneHot
            | FitObjective::Retained { .. } => 1.0,
        };
        let mut z: Vec<f64> = sample
            .features
            .feature_vector_q24()
            .iter()
            .map(|v| *v as f64 / Q24)
            .collect();
        z.push(1.0);
        for i in 0..p {
            for j in 0..p {
                gram[i * p + j] += weight * z[i] * z[j];
            }
        }
        for (row, target) in sample.targets_q24.iter().enumerate() {
            for j in 0..p {
                rhs[row * p + j] += weight * z[j] * (*target as f64 / Q24);
            }
        }
    }
    for j in 0..p {
        gram[j * p + j] += plan.ridge;
    }
    for row in 0..k {
        for j in 0..p {
            let prior = if j == d {
                parent.bias_q24()[row]
            } else {
                parent.weights_q24()[row * d + j]
            };
            rhs[row * p + j] += plan.ridge * (prior as f64 / Q24);
        }
    }
    let solver_started = Instant::now();
    let solution = cell_head_ridge_solver::solve(gram, rhs, p, k)?;
    let solver_elapsed_nanos = solver_started.elapsed().as_nanos();
    let freeze_started = Instant::now();
    let mut weights = parent.weights_q24().to_vec();
    let mut bias = parent.bias_q24().to_vec();
    let mut maximum_parameter_delta_q24 = 0;
    for row in 0..k {
        for j in 0..p {
            let frozen = (solution.coefficients[row * p + j] * Q24).round();
            if !frozen.is_finite() || frozen.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err(CellHeadRidgeError::Parameter);
            }
            let target = if j == d {
                &mut bias[row]
            } else {
                &mut weights[row * d + j]
            };
            let delta = (frozen as i64 - *target).abs();
            if delta > plan.maximum_parameter_delta_q24 {
                return Err(CellHeadRidgeError::Delta);
            }
            maximum_parameter_delta_q24 = maximum_parameter_delta_q24.max(delta);
            *target = frozen as i64;
        }
    }
    let generation = parent
        .generation()
        .next()
        .map_err(|_| CellHeadRidgeError::Generation)?;
    let digest = canonical_cell_head_digest_v1(
        parent.cell_id(),
        generation,
        parent.encoder_digest(),
        d,
        parent.action_width(),
        &weights,
        &bias,
        parent.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        parent.cell_id().clone(),
        generation,
        parent.encoder_digest(),
        digest,
        d,
        parent.action_width(),
        weights,
        bias,
        parent.abstain_threshold_q24(),
    )
    .map_err(CellHeadRidgeError::Head)?;
    let artifact = CellHeadArtifactV1::from_head(head);
    let freeze_elapsed_nanos = freeze_started.elapsed().as_nanos();
    let training_digest = samples_digest(samples, channels);
    let base_plan_digest = Digest32::of_parts(&[
        channels.fit_profile().as_bytes(),
        &plan.ridge.to_bits().to_be_bytes(),
        &plan.maximum_parameter_delta_q24.to_be_bytes(),
        &plan.maximum_solver_payload_bytes.to_be_bytes(),
        &plan.maximum_solver_multiply_adds.to_be_bytes(),
    ]);
    let plan_digest = match objective {
        FitObjective::Parent | FitObjective::ActionOnlyOneHot => base_plan_digest,
        FitObjective::Retained {
            training_rows,
            anchor_weight,
        } => Digest32::of_parts(&[
            crate::cell_head_retention::CELL_HEAD_RETENTION_PROFILE_V1.as_bytes(),
            base_plan_digest.as_array(),
            &(training_rows as u64).to_be_bytes(),
            &anchor_weight.to_bits().to_be_bytes(),
        ]),
    };
    let training_ids = samples.iter().map(|s| s.row_id).collect();
    let training_inputs = samples.iter().map(|s| s.features.input_digest()).collect();
    let receipt = CellHeadFitReceiptV1 {
        parent_head_digest: parent.head_digest(),
        candidate_head_digest: digest,
        training_digest,
        plan_digest,
        training_rows: samples.len(),
        solver_payload_bytes_bound: payload,
        solver_multiply_adds: terms,
        condition_estimate: solution.condition_estimate,
        maximum_relative_residual: solution.maximum_relative_residual,
        maximum_parameter_delta_q24,
        fit_elapsed_nanos: started.elapsed().as_nanos(),
        solver_elapsed_nanos,
        freeze_elapsed_nanos,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(CellHeadFitV1 {
        artifact,
        receipt,
        training_ids,
        training_inputs,
    })
}

pub(crate) fn validate_samples(
    head: &CellHeadV1,
    samples: &[CellHeadFitSampleV1],
) -> Result<(), CellHeadRidgeError> {
    validate_samples_for_targets(head, samples, TargetChannels::ActionAndValue)
}

pub(crate) fn validate_samples_for_targets(
    head: &CellHeadV1,
    samples: &[CellHeadFitSampleV1],
    channels: TargetChannels,
) -> Result<(), CellHeadRidgeError> {
    if samples.is_empty() || samples.len() > 256 {
        return Err(CellHeadRidgeError::Samples);
    }
    for (index, sample) in samples.iter().enumerate() {
        if sample.row_id.is_zero()
            || sample.source_digest.is_zero()
            || !channels.accepts(head.action_width(), &sample.targets_q24)
            || samples[..index]
                .iter()
                .any(|prior| prior.row_id == sample.row_id)
        {
            return Err(CellHeadRidgeError::Samples);
        }
        if sample.features.encoder_digest() != head.encoder_digest()
            || sample.features.generation() != head.generation()
            || sample
                .features
                .features_for_cell(head.cell_id())
                .is_none_or(|x| x.len() != head.input_width())
        {
            return Err(CellHeadRidgeError::Binding);
        }
    }
    Ok(())
}

fn samples_digest(samples: &[CellHeadFitSampleV1], channels: TargetChannels) -> Digest32 {
    let mut digest = Digest32::of_parts(&[
        channels.samples_domain(),
        &(samples.len() as u64).to_be_bytes(),
    ]);
    for sample in samples {
        let targets: Vec<u8> = sample
            .targets_q24
            .iter()
            .flat_map(|value| value.to_be_bytes())
            .collect();
        digest = Digest32::of_parts(&[
            digest.as_array(),
            sample.row_id.as_array(),
            sample.source_digest.as_array(),
            sample.features.input_digest().as_array(),
            sample.features.feature_digest().as_array(),
            &sample.features.generation().get().to_be_bytes(),
            &(sample.targets_q24.len() as u64).to_be_bytes(),
            &targets,
        ]);
    }
    digest
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadRidgeError {
    Plan,
    Samples,
    Binding,
    Budget,
    Numerical,
    Condition,
    Parameter,
    Delta,
    Generation,
    SplitOverlap,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadRidgeError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellHeadRidgeError {}

#[cfg(test)]
#[path = "cell_head_ridge_tests.rs"]
mod tests;
