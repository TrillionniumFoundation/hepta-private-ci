//! Bounded dual-space action-only fitting; no authority or interval certificate.
//! The existing <=64-feature primal profile keeps its original admission.
use super::*;

pub const CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-dual-ridge-native-f64-q24-v1";

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CellHeadDualActionOnlyFitReceiptV1<'a> {
    pub objective_profile: &'static str,
    pub fit: &'a CellHeadFitReceiptV1,
    /// Condition/residual diagnostics describe the n-by-n dual system.
    pub dual_system_width: usize,
    pub input_width: usize,
}

#[derive(Clone, Debug)]
pub struct CellHeadDualActionOnlyFitV1 {
    inner: CellHeadFitV1,
    input_width: usize,
}

impl CellHeadDualActionOnlyFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.inner.artifact()
    }

    pub fn receipt(&self) -> CellHeadDualActionOnlyFitReceiptV1<'_> {
        CellHeadDualActionOnlyFitReceiptV1 {
            objective_profile: CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1,
            fit: self.inner.receipt(),
            dual_system_width: self.inner.receipt.training_rows,
            input_width: self.input_width,
        }
    }

    /// Actual candidate-generation owner batches are required; renamed training
    /// inputs remain ineligible. This measurement creates no quality/adoption gate.
    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.inner
            .evaluate_for_targets(head, samples, TargetChannels::ActionOnlyOneHot)
    }
}

/// Z=[X,1], U=(Z Z^T + lambda I)^-1 (Y-Z B0), B=B0+Z^T U.
/// Same real-arithmetic SUM objective as primal, including regularized bias.
/// Only action rows train. Different FP64 paths may round differently in Q24.
pub fn fit_cell_head_action_only_dual_ridge(
    parent: &CellHeadV1,
    plan: &CellHeadRidgePlanV1,
    samples: &[CellHeadFitSampleV1],
) -> Result<CellHeadDualActionOnlyFitV1, CellHeadRidgeError> {
    let started = Instant::now();
    if parent.input_width() > crate::MAX_CELL_HEAD_INPUT_WIDTH_V1
        || !plan.ridge.is_finite()
        || plan.ridge <= 0.0
        || plan.ridge > 1e6
        || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&plan.maximum_parameter_delta_q24)
    {
        return Err(CellHeadRidgeError::Plan);
    }
    let channels = TargetChannels::ActionOnlyOneHot;
    validate_samples_for_targets(parent, samples, channels)?;
    let d = parent.input_width();
    let n = samples.len();
    let k = parent.action_width();
    let (nu, pu, ku) = (n as u64, (d + 1) as u64, k as u64);
    // Peak FP64 Gram/factor/RHS/solution/scratch, excluding Q24 input/artifact,
    // hashing, allocator metadata and total process RSS. No n-by-d FP64 copy.
    let payload = 8 * (2 * nu * nu + 2 * ku * nu + 4 * nu);
    // Conservative logical dot-product terms, not hardware FLOPs or time.
    let terms =
        nu * nu * pu + 2 * ku * nu * pu + (nu * nu * nu - nu) / 6 + (nu + ku) * nu * (2 * nu - 1);
    if payload > plan.maximum_solver_payload_bytes || terms > plan.maximum_solver_multiply_adds {
        return Err(CellHeadRidgeError::Budget);
    }
    let mut gram = vec![0.0; n * n];
    let mut rhs = vec![0.0; k * n];
    for (i, left) in samples.iter().enumerate() {
        let x = left.features.feature_vector_q24();
        for (j, right) in samples.iter().enumerate() {
            let mut product = 1.0;
            for (&a, &b) in x.iter().zip(right.features.feature_vector_q24()) {
                product += (a as f64 / Q24) * (b as f64 / Q24);
            }
            gram[i * n + j] = product + if i == j { plan.ridge } else { 0.0 };
        }
        for row in 0..k {
            let mut prior = parent.bias_q24()[row] as f64 / Q24;
            for (j, &feature) in x.iter().enumerate() {
                prior += (feature as f64 / Q24) * (parent.weights_q24()[row * d + j] as f64 / Q24);
            }
            rhs[row * n + i] = left.targets_q24[row] as f64 / Q24 - prior;
        }
    }
    let solver_started = Instant::now();
    let solution = cell_head_ridge_solver::solve(gram, rhs, n, k)?;
    let solver_elapsed_nanos = solver_started.elapsed().as_nanos();
    let freeze_started = Instant::now();
    let mut weights = parent.weights_q24().to_vec();
    let mut bias = parent.bias_q24().to_vec();
    let mut maximum_parameter_delta_q24 = 0;
    for row in 0..k {
        for j in 0..=d {
            let prior = if j == d {
                parent.bias_q24()[row]
            } else {
                parent.weights_q24()[row * d + j]
            };
            let mut coefficient = prior as f64 / Q24;
            for (i, sample) in samples.iter().enumerate() {
                let z = if j == d {
                    1.0
                } else {
                    sample.features.feature_vector_q24()[j] as f64 / Q24
                };
                coefficient += z * solution.coefficients[row * n + i];
            }
            let frozen = (coefficient * Q24).round();
            if !frozen.is_finite() || frozen.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err(CellHeadRidgeError::Parameter);
            }
            let delta = (frozen as i64 - prior).abs();
            if delta > plan.maximum_parameter_delta_q24 {
                return Err(CellHeadRidgeError::Delta);
            }
            maximum_parameter_delta_q24 = maximum_parameter_delta_q24.max(delta);
            if j == d {
                bias[row] = frozen as i64;
            } else {
                weights[row * d + j] = frozen as i64;
            }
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
        k,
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
        k,
        weights,
        bias,
        parent.abstain_threshold_q24(),
    )
    .map_err(CellHeadRidgeError::Head)?;
    let artifact = CellHeadArtifactV1::from_head(head);
    let freeze_elapsed_nanos = freeze_started.elapsed().as_nanos();
    let sample_digest = samples_digest(samples, channels);
    let training_digest = Digest32::of_parts(&[
        CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1.as_bytes(),
        sample_digest.as_array(),
    ]);
    let plan_digest = Digest32::of_parts(&[
        CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1.as_bytes(),
        &plan.ridge.to_bits().to_be_bytes(),
        &pu.to_be_bytes(),
        &nu.to_be_bytes(),
        &ku.to_be_bytes(),
        &plan.maximum_parameter_delta_q24.to_be_bytes(),
        &plan.maximum_solver_payload_bytes.to_be_bytes(),
        &plan.maximum_solver_multiply_adds.to_be_bytes(),
    ]);
    let receipt = CellHeadFitReceiptV1 {
        parent_head_digest: parent.head_digest(),
        candidate_head_digest: digest,
        training_digest,
        plan_digest,
        training_rows: n,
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
    Ok(CellHeadDualActionOnlyFitV1 {
        inner: CellHeadFitV1 {
            artifact,
            receipt,
            training_ids: samples.iter().map(|s| s.row_id).collect(),
            training_inputs: samples.iter().map(|s| s.features.input_digest()).collect(),
        },
        input_width: d,
    })
}
