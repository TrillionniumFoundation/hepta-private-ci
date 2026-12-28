//! Small-K proposals followed by the original exact, quantized-candidate bound.
//! This is a new acceptance domain, never the V1 primal condition diagnostic.

use super::CellHeadRidgeError;
use super::TargetChannels;
use super::validate_samples_for_targets;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellHeadActionOnlyCertificateV1;
use crate::CellHeadActionOnlyStatisticsV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadV1;
use crate::CellScopeV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_head_ridge_solver;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "cell_head_dual_types.rs"]
mod types;
pub use types::*;

const Q: f64 = 16_777_216.0;

#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadActionOnlyDualReceiptV1 {
    pub profile: &'static str,
    pub context_digest: Digest32,
    pub plan_digest: Digest32,
    pub parent_head_digest: Digest32,
    pub candidate_head_digest: Digest32,
    pub cost: CellHeadActionOnlyDualCostV1,
    /// Diagnostics of K=XX^T+lambda I only, not of the old primal matrix A.
    pub kernel_condition_estimate: f64,
    pub kernel_maximum_relative_residual: f64,
    pub certificate: CellHeadActionOnlyCertificateV1,
    pub fp_proposal_elapsed_nanos: u128,
    pub statistics_elapsed_nanos: u128,
    pub certificate_elapsed_nanos: u128,
    /// Includes validation/binding and every stage above; not CPU time or fees.
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug)]
pub struct CellHeadActionOnlyDualFitV1 {
    artifact: CellHeadArtifactV1,
    receipt: CellHeadActionOnlyDualReceiptV1,
}

impl CellHeadActionOnlyDualFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        &self.artifact
    }
    pub fn receipt(&self) -> &CellHeadActionOnlyDualReceiptV1 {
        &self.receipt
    }
}

/// Consume the same borrowed live row set for proposal and private statistics.
/// Numeric binding, batches and labels do not confer source or update authority.
/// No synthetic value target, saturation, adaptive ridge, or fit retry occurs.
pub fn fit_cell_head_action_only_dual(
    binding: &CellActionHeadBindingV1,
    supervision: &CellActionHeadTrainingSpecV1,
    head_scope: &CellScopeV1,
    parent: &CellHeadArtifactV1,
    plan: &CellHeadActionOnlyDualPlanV1,
    samples: &[CellHeadFitSampleV1],
) -> Result<CellHeadActionOnlyDualFitV1, CellHeadRidgeError> {
    let started = Instant::now();
    plan.validate()?;
    let head = parent.head();
    let cost = CellHeadActionOnlyDualCostV1::for_shape(
        samples.len(),
        head.input_width(),
        head.action_width(),
    )?;
    plan.budget.admit(cost)?;
    let generation = head
        .generation()
        .next()
        .map_err(|_| CellHeadRidgeError::Generation)?;
    if head_scope.principal_digest.is_zero()
        || binding
            .input_recipe()
            .map_err(|_| CellHeadRidgeError::Binding)?
            != CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
    {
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
    validate_samples_for_targets(head, samples, TargetChannels::ActionOnlyOneHot)?;
    let plan_digest = plan.digest()?;
    let fp_started = Instant::now();
    let n = samples.len();
    let d = head.input_width();
    let p = d + 1;
    let k = head.action_width();
    let mut x = Vec::with_capacity(n * p);
    for sample in samples {
        x.extend(
            sample
                .features
                .feature_vector_q24()
                .iter()
                .map(|v| *v as f64 / Q),
        );
        x.push(/*value*/ 1.0);
    }
    let prior = |row: usize, column: usize| -> f64 {
        if column == d {
            head.bias_q24()[row] as f64 / Q
        } else {
            head.weights_q24()[row * d + column] as f64 / Q
        }
    };
    let mut kernel = vec![0.0; n * n];
    for i in 0..n {
        for j in 0..=i {
            let dot: f64 = (0..p).map(|c| x[i * p + c] * x[j * p + c]).sum();
            kernel[i * n + j] = dot;
            kernel[j * n + i] = dot;
        }
        // L<2^44; this power-of-two division represents the exact stated lambda.
        kernel[i * n + i] += plan.ridge_q24 as f64 / Q;
    }
    let mut rhs = vec![0.0; k * n];
    for row in 0..k {
        for s in 0..n {
            let prediction: f64 = (0..p).map(|c| x[s * p + c] * prior(row, c)).sum();
            rhs[row * n + s] = samples[s].targets_q24[row] as f64 / Q - prediction;
        }
    }
    let solution = cell_head_ridge_solver::solve(kernel, rhs, n, k)?;
    let mut weights = head.weights_q24().to_vec();
    let mut bias = head.bias_q24().to_vec();
    for row in 0..k {
        for c in 0..p {
            let correction: f64 = (0..n)
                .map(|s| x[s * p + c] * solution.coefficients[row * n + s])
                .sum();
            let frozen = ((prior(row, c) + correction) * Q).round();
            if !frozen.is_finite() || frozen.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err(CellHeadRidgeError::Parameter);
            }
            let value = if c == d {
                &mut bias[row]
            } else {
                &mut weights[row * d + c]
            };
            if (frozen as i64 - *value).abs() > plan.maximum_parameter_delta_q24 {
                return Err(CellHeadRidgeError::Delta);
            }
            *value = frozen as i64;
        }
    }
    let kernel_condition_estimate = solution.condition_estimate;
    let kernel_maximum_relative_residual = solution.maximum_relative_residual;
    // Neither X nor the small-solver coefficient buffer overlaps the moment
    // arrays. No feature batch is retagged or manufactured during this release.
    drop(solution);
    drop(x);
    let digest = canonical_cell_head_digest_v1(
        head.cell_id(),
        generation,
        head.encoder_digest(),
        d,
        k,
        &weights,
        &bias,
        head.abstain_threshold_q24(),
    );
    let candidate = CellHeadV1::new(
        head.cell_id().clone(),
        generation,
        head.encoder_digest(),
        digest,
        d,
        k,
        weights,
        bias,
        head.abstain_threshold_q24(),
    )
    .map_err(CellHeadRidgeError::Head)?;
    let artifact = CellHeadArtifactV1::from_head(candidate);
    let fp_proposal_elapsed_nanos = fp_started.elapsed().as_nanos();
    let stats_started = Instant::now();
    let statistics = CellHeadActionOnlyStatisticsV1::from_samples(
        binding,
        supervision,
        head_scope,
        parent,
        samples,
    )?;
    let statistics_elapsed_nanos = stats_started.elapsed().as_nanos();
    let certificate_started = Instant::now();
    let certificate = statistics.certify_affine_gap(&artifact, plan.ridge_q24)?;
    if !certificate.gap_upper_bound.is_at_most(
        plan.maximum_gap.mantissa(),
        plan.maximum_gap.binary_exponent(),
    ) {
        return Err(CellHeadRidgeError::Numerical);
    }
    let certificate_elapsed_nanos = certificate_started.elapsed().as_nanos();
    Ok(CellHeadActionOnlyDualFitV1 {
        receipt: CellHeadActionOnlyDualReceiptV1 {
            profile: CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1,
            context_digest,
            plan_digest,
            parent_head_digest: head.head_digest(),
            candidate_head_digest: artifact.head().head_digest(),
            cost,
            kernel_condition_estimate,
            kernel_maximum_relative_residual,
            certificate,
            fp_proposal_elapsed_nanos,
            statistics_elapsed_nanos,
            certificate_elapsed_nanos,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        },
        artifact,
    })
}

#[cfg(test)]
#[path = "cell_head_dual_tests.rs"]
mod tests;
