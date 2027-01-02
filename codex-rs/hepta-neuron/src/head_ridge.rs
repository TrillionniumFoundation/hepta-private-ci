//! Offline research fitting for the existing bounded Q24 Cell head.
//!
//! Exact integer moments are combined before a single regularized solve. Only
//! action rows change; the encoder, value/uncertainty rows and permissions do not.
//! Floating-point fitting is not a consensus primitive or an efficacy decision.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::HeadLearningErrorV1;
use crate::HeadStatisticsV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;

pub use crate::head_ridge_compile::HeadRidgeConfigV1;
pub use crate::head_ridge_compile::HeadRidgeSolutionV1;
pub use crate::head_ridge_compile::compile_head_charpoly_psd_ridge_v1;
pub use crate::head_ridge_compile::compile_head_congruence_ridge_v1;
pub use crate::head_ridge_compile::compile_head_exact_psd_ridge_v1;
pub use crate::head_ridge_compile::compile_head_psd_sum_ridge_v1;
pub use crate::head_ridge_compile::compile_head_ridge_v1;
pub use crate::head_ridge_compile::compile_head_sdd_ridge_v1;
pub use crate::head_ridge_compile::head_ridge_objective_digest_v1;
pub use crate::head_ridge_compile::head_ridge_prior_digest_v1;

const Q24: f64 = (1_u64 << 24) as f64;
const Q48: f64 = (1_u64 << 48) as f64;
const Q72: f64 = (1_u128 << 72) as f64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadRidgeErrorV1 {
    Contract(HeadLearningErrorV1),
    Head(CellHeadError),
    InvalidRegularization,
    InvalidActionIds,
    ObjectiveMismatch,
    PriorMismatch,
    IllConditioned,
    ParameterRange,
    ArithmeticOverflow,
    Binding,
    NumericallyUnresolved,
    TrustRegion,
}

impl fmt::Display for HeadRidgeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for HeadRidgeErrorV1 {}

/// A candidate head and numerical diagnostics, without publication authority.
#[derive(Clone, Debug)]
pub struct HeadRidgeFitV1 {
    pub head: CellHeadV1,
    pub sample_count: usize,
    pub contract_digest: Digest32,
    /// Relative normal-equation residual after Q24 parameter rounding.
    pub quantized_normal_residual: f64,
    /// Exact action-major residual of the rounded head, including bias, in Q72.
    pub exact_normal_residual_q72: Vec<i128>,
    /// Upward-rounded ||R||_F^2/lambda for the pinned sum-loss objective. This
    /// bounds optimization error, including fitting and parameter quantization,
    /// against the real-valued optimum on these supplied Q24 observations.
    pub objective_gap_upper_bound: f64,
    /// Ceiling of output rounding error in Q24 units, relative to the computed
    /// unquantized solution, for features in [-8, 8] and a successful forward.
    /// This excludes statistical error and floating-point solver error.
    pub quantization_output_bound_q24: u64,
}

/// Pin sum-squared loss plus lambda times distance to the prior, including bias.
pub fn ridge_objective_digest_v1(regularization_q24: u64) -> Result<Digest32, HeadRidgeErrorV1> {
    if !(1..=(1_u64 << 40)).contains(&regularization_q24) {
        return Err(HeadRidgeErrorV1::InvalidRegularization);
    }
    let mut bytes = b"hepta.head-ridge.sum-squared.regularized-bias.v1\0".to_vec();
    bytes.extend_from_slice(&regularization_q24.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

/// Pin actual action prior parameters by semantic action ID, independent of wire
/// order. Value and uncertainty rows are outside the fitted objective.
pub fn ridge_prior_digest_v1(
    head: &CellHeadV1,
    action_ids: &[StableId],
) -> Result<Digest32, HeadRidgeErrorV1> {
    if action_ids.len() != head.action_width()
        || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
    {
        return Err(HeadRidgeErrorV1::InvalidActionIds);
    }
    let mut order: Vec<_> = (0..action_ids.len()).collect();
    order.sort_by_key(|index| action_ids[*index].as_str());
    let mut bytes = b"hepta.head-ridge.action-prior.q24.v1\0".to_vec();
    bytes.extend_from_slice(head.encoder_digest().as_array());
    bytes.extend_from_slice(&head.generation().get().to_be_bytes());
    bytes.extend_from_slice(&(head.input_width() as u64).to_be_bytes());
    bytes.extend_from_slice(&(action_ids.len() as u64).to_be_bytes());
    for action in order {
        let id = action_ids[action].as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
        bytes.extend_from_slice(id);
        let start = action * head.input_width();
        for value in &head.weights_q24()[start..start + head.input_width()] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(&head.bias_q24()[action].to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Fit sum_i ||C z_i - y_i||^2 + lambda ||C - C_prior||_F^2,
/// where z appends one bias coordinate. There is no backward pass. The bounded
/// Cholesky solve costs O(d^3 + a*d^2) after the existing O(n*d^2) accumulation.
/// Merging client moments first adds this global prior exactly once.
pub fn fit_cell_head_ridge_v1(
    statistics: &HeadStatisticsV1,
    prior: &CellHeadV1,
    regularization_q24: u64,
) -> Result<HeadRidgeFitV1, HeadRidgeErrorV1> {
    let contract = statistics.contract();
    contract
        .require_head(prior)
        .map_err(HeadRidgeErrorV1::Contract)?;
    let objective = ridge_objective_digest_v1(regularization_q24)?;
    if contract.objective_digest != objective {
        return Err(HeadRidgeErrorV1::ObjectiveMismatch);
    }
    if contract.prior_digest != ridge_prior_digest_v1(prior, &contract.action_ids)? {
        return Err(HeadRidgeErrorV1::PriorMismatch);
    }
    let features = prior.input_width();
    let width = features + 1;
    let lambda = regularization_q24 as f64 / Q24;
    let mut matrix: Vec<_> = statistics
        .gram_q48()
        .iter()
        .map(|v| *v as f64 / Q48)
        .collect();
    for row in 0..width {
        matrix[row * width + row] += lambda;
    }
    let scale = (0..width)
        .map(|i| matrix[i * width + i])
        .fold(0.0_f64, f64::max);
    let pivot_floor = 64.0 * f64::EPSILON * width as f64 * scale;
    let mut lower = vec![0.0; width * width];
    for row in 0..width {
        for column in 0..=row {
            let mut value = matrix[row * width + column];
            for k in 0..column {
                value -= lower[row * width + k] * lower[column * width + k];
            }
            lower[row * width + column] = if row == column {
                if !value.is_finite() || value <= pivot_floor {
                    return Err(HeadRidgeErrorV1::IllConditioned);
                }
                value.sqrt()
            } else {
                value / lower[column * width + column]
            };
        }
    }
    let mut weights = prior.weights_q24().to_vec();
    let mut bias = prior.bias_q24().to_vec();
    let mut quantized_normal_residual = 0.0_f64;
    let mut exact_normal_residual_q72 = Vec::with_capacity(width * prior.action_width());
    let mut squared_residual_upper = 0.0_f64;
    for action in 0..prior.action_width() {
        let prior_row: Vec<_> = prior.weights_q24()[action * features..(action + 1) * features]
            .iter()
            .copied()
            .chain([prior.bias_q24()[action]])
            .collect();
        let rhs: Vec<_> = (0..width)
            .map(|i| {
                statistics.rhs_q48()[action * width + i] as f64 / Q48
                    + lambda * prior_row[i] as f64 / Q24
            })
            .collect();
        let mut solution = rhs.clone();
        for row in 0..width {
            for k in 0..row {
                solution[row] -= lower[row * width + k] * solution[k];
            }
            solution[row] /= lower[row * width + row];
        }
        for row in (0..width).rev() {
            for k in row + 1..width {
                solution[row] -= lower[k * width + row] * solution[k];
            }
            solution[row] /= lower[row * width + row];
        }
        let mut quantized_row = Vec::with_capacity(width);
        for (column, value) in solution.iter_mut().enumerate() {
            let quantized = (*value * Q24).round();
            if !quantized.is_finite() || quantized.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err(HeadRidgeErrorV1::ParameterRange);
            }
            let parameter = quantized as i64;
            quantized_row.push(parameter);
            if column == features {
                bias[action] = parameter;
            } else {
                weights[action * features + column] = parameter;
            }
            *value = parameter as f64 / Q24;
        }
        for (row, expected) in rhs.iter().enumerate() {
            let terms = &matrix[row * width..(row + 1) * width];
            let actual: f64 = terms.iter().zip(&solution).map(|(a, b)| a * b).sum();
            let magnitude: f64 = terms
                .iter()
                .zip(&solution)
                .map(|(a, b)| (a * b).abs())
                .sum();
            quantized_normal_residual = quantized_normal_residual
                .max((actual - expected).abs() / (1.0 + expected.abs() + magnitude));
            // Bounds: each Gram/RHS <= 2^70; at most 65 terms with |w| <= 2^27.
            // The prior correction is <= 2^92, so the sum fits signed i128.
            let mut exact = statistics.rhs_q48()[action * width + row]
                .checked_mul(-(1_i128 << 24))
                .ok_or(HeadRidgeErrorV1::ArithmeticOverflow)?;
            for (column, parameter) in quantized_row.iter().enumerate() {
                let product = statistics.gram_q48()[row * width + column]
                    .checked_mul(i128::from(*parameter))
                    .ok_or(HeadRidgeErrorV1::ArithmeticOverflow)?;
                exact = exact
                    .checked_add(product)
                    .ok_or(HeadRidgeErrorV1::ArithmeticOverflow)?;
            }
            let correction = i128::from(regularization_q24)
                .checked_mul(i128::from(quantized_row[row]) - i128::from(prior_row[row]))
                .and_then(|value| value.checked_mul(1_i128 << 24))
                .ok_or(HeadRidgeErrorV1::ArithmeticOverflow)?;
            exact = exact
                .checked_add(correction)
                .ok_or(HeadRidgeErrorV1::ArithmeticOverflow)?;
            exact_normal_residual_q72.push(exact);
            if exact != 0 {
                let magnitude_upper = (exact.unsigned_abs() as f64).next_up() / Q72;
                let square_upper = (magnitude_upper * magnitude_upper).next_up();
                squared_residual_upper = (squared_residual_upper + square_upper).next_up();
            }
        }
    }
    let digest = canonical_cell_head_digest_v1(
        prior.cell_id(),
        prior.generation(),
        prior.encoder_digest(),
        features,
        prior.action_width(),
        &weights,
        &bias,
        prior.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        prior.cell_id().clone(),
        prior.generation(),
        prior.encoder_digest(),
        digest,
        features,
        prior.action_width(),
        weights,
        bias,
        prior.abstain_threshold_q24(),
    )
    .map_err(HeadRidgeErrorV1::Head)?;
    Ok(HeadRidgeFitV1 {
        head,
        sample_count: statistics.sample_count(),
        contract_digest: contract.digest().map_err(HeadRidgeErrorV1::Contract)?,
        quantized_normal_residual,
        exact_normal_residual_q72,
        objective_gap_upper_bound: if squared_residual_upper == 0.0 {
            0.0
        } else {
            (squared_residual_upper / lambda).next_up()
        },
        quantization_output_bound_q24: 4 * features as u64 + 2,
    })
}

#[cfg(test)]
#[path = "head_ridge_tests.rs"]
mod tests;
