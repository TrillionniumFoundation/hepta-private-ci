//! Compile admitted Q48 moments into a bounded action-head candidate.
//!
//! The objective is the sum of squared errors plus lambda times the squared
//! distance from one global prior. The affine bias is regularized as well.
//! Exact moments are rounded to binary64 for a scaled Cholesky solve; the
//! residual below qualifies those rounded equations, not a statistical claim.
//! This module does not publish parameters or authenticate training sources.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadV1;
use crate::HeadStatisticsV1;
use crate::canonical_cell_head_digest_v1;

const Q24: f64 = 16_777_216.0;
const Q48: f64 = Q24 * Q24;
const MINIMUM_SCALED_PIVOT: f64 = 1e-12;
const RESIDUAL_LIMIT: f64 = 1e-11;

/// One finite global prior, expressed in the named action order.
#[derive(Clone, Debug, PartialEq)]
pub struct HeadRidgePriorV1 {
    feature_width: usize,
    action_ids: Vec<StableId>,
    lambda: f64,
    /// Each action row ends in its affine bias.
    parameters: Vec<f64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadRidgeErrorV1 {
    InvalidPrior,
    ContractMismatch,
    HeadMismatch,
    NumericallyUnresolved,
    ParameterRange,
}

impl fmt::Display for HeadRidgeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadRidgeErrorV1 {}

/// Identity of sum loss, unit-weight Q24 observations, and regularized bias.
pub fn head_ridge_objective_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.head-ridge.sum-squared.unit-weight.bias-regularized.v1\0")
}

impl HeadRidgePriorV1 {
    pub fn new(
        feature_width: usize,
        action_ids: Vec<StableId>,
        lambda: f64,
        parameters: Vec<f64>,
    ) -> Result<Self, HeadRidgeErrorV1> {
        if !(1..=64).contains(&feature_width)
            || !(1..=16).contains(&action_ids.len())
            || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
            || !lambda.is_finite()
            || lambda <= 0.0
            || parameters.len() != action_ids.len() * (feature_width + 1)
            || parameters.iter().any(|x| !x.is_finite() || x.abs() > 8.0)
        {
            return Err(HeadRidgeErrorV1::InvalidPrior);
        }
        Ok(Self {
            feature_width,
            action_ids,
            lambda,
            parameters,
        })
    }

    /// Action names, rather than their wire order, bind the prior rows.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.head-ridge.prior.binary64.v1\0".to_vec();
        bytes.extend_from_slice(&(self.feature_width as u64).to_be_bytes());
        bytes.extend_from_slice(&self.lambda.to_bits().to_be_bytes());
        bytes.extend_from_slice(&(self.action_ids.len() as u64).to_be_bytes());
        let mut indices: Vec<_> = (0..self.action_ids.len()).collect();
        indices.sort_by_key(|i| self.action_ids[*i].as_str());
        let width = self.feature_width + 1;
        for action in indices {
            let id = self.action_ids[action].as_str().as_bytes();
            bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(id);
            for value in &self.parameters[action * width..(action + 1) * width] {
                // Signed zero has the same numerical prior meaning.
                let bits = if *value == 0.0 { 0 } else { value.to_bits() };
                bytes.extend_from_slice(&bits.to_be_bytes());
            }
        }
        Digest32::of_bytes(&bytes)
    }
}

/// Immutable candidate; value, uncertainty, threshold and generation stay pinned.
#[derive(Clone, Debug, PartialEq)]
pub struct HeadRidgeCandidateV1 {
    pub head: CellHeadV1,
    pub source_head_digest: Digest32,
    pub contract_digest: Digest32,
    pub sample_count: usize,
    pub parameters_f64: Vec<f64>,
    pub maximum_scaled_normal_equation_residual: f64,
    pub maximum_parameter_quantization_error: f64,
    /// Action-output error relative to the real affine map of parameters_f64,
    /// for |feature| <= 8, including the native final Q24 truncation. This is
    /// not a solver error, generalization bound, or output-range guarantee.
    pub feature_box_output_quantization_error_bound: f64,
}

/// Add the prior exactly once after merging all admitted unregularized moments.
/// Only action rows are fitted. Quantization rejects coefficients outside [-8,8]
/// instead of clamping them into a different optimization problem. Publication,
/// next-generation admission and task/retention evaluation belong to their owners.
pub fn compile_head_ridge_v1(
    statistics: &HeadStatisticsV1,
    prior: &HeadRidgePriorV1,
    template: &CellHeadV1,
) -> Result<HeadRidgeCandidateV1, HeadRidgeErrorV1> {
    use HeadRidgeErrorV1 as E;
    let contract = statistics.contract();
    if contract.objective_digest != head_ridge_objective_digest_v1()
        || contract.prior_digest != prior.digest()
        || contract.feature_width != prior.feature_width
        || contract.action_ids != prior.action_ids
    {
        return Err(E::ContractMismatch);
    }
    contract
        .require_head(template)
        .map_err(|_| E::HeadMismatch)?;
    let width = contract.feature_width + 1;
    let mut matrix: Vec<_> = statistics
        .gram_q48()
        .iter()
        .map(|x| *x as f64 / Q48)
        .collect();
    for index in 0..width {
        matrix[index * width + index] += prior.lambda;
    }
    let scale = (0..width)
        .map(|i| matrix[i * width + i])
        .fold(0.0_f64, f64::max);
    if !scale.is_finite() || scale <= 0.0 {
        return Err(E::NumericallyUnresolved);
    }
    for value in &mut matrix {
        *value /= scale;
    }
    let mut lower = vec![0.0; width * width];
    for row in 0..width {
        for column in 0..=row {
            let mut value = matrix[row * width + column];
            for k in 0..column {
                value -= lower[row * width + k] * lower[column * width + k];
            }
            if row == column {
                if !value.is_finite() || value <= MINIMUM_SCALED_PIVOT {
                    return Err(E::NumericallyUnresolved);
                }
                lower[row * width + column] = value.sqrt();
            } else {
                lower[row * width + column] = value / lower[column * width + column];
            }
        }
    }
    let rhs: Vec<_> = statistics
        .rhs_q48()
        .iter()
        .zip(&prior.parameters)
        .map(|(moment, parameter)| {
            (*moment as f64 / Q48) / scale + (prior.lambda / scale) * parameter
        })
        .collect();
    let mut parameters = rhs.clone();
    for output in parameters.chunks_exact_mut(width) {
        for row in 0..width {
            let mut value = output[row];
            for column in 0..row {
                value -= lower[row * width + column] * output[column];
            }
            output[row] = value / lower[row * width + row];
        }
        for row in (0..width).rev() {
            let mut value = output[row];
            for column in row + 1..width {
                value -= lower[column * width + row] * output[column];
            }
            output[row] = value / lower[row * width + row];
        }
    }
    let mut maximum_residual = 0.0_f64;
    for (action, output) in parameters.chunks_exact(width).enumerate() {
        for row in 0..width {
            let target = rhs[action * width + row];
            let mut actual = 0.0;
            let mut magnitude = target.abs();
            for column in 0..width {
                let term = matrix[row * width + column] * output[column];
                actual += term;
                magnitude += term.abs();
            }
            let residual = (actual - target).abs() / magnitude.max(1.0);
            if !residual.is_finite() || residual > RESIDUAL_LIMIT {
                return Err(E::NumericallyUnresolved);
            }
            maximum_residual = maximum_residual.max(residual);
        }
    }
    let mut weights = template.weights_q24().to_vec();
    let mut bias = template.bias_q24().to_vec();
    let mut maximum_error = 0.0_f64;
    for (index, value) in parameters.iter().copied().enumerate() {
        if !value.is_finite() {
            return Err(E::NumericallyUnresolved);
        }
        if value.abs() > 8.0 {
            return Err(E::ParameterRange);
        }
        let quantized = (value * Q24).round() as i64;
        maximum_error = maximum_error.max((value - quantized as f64 / Q24).abs());
        let action = index / width;
        let column = index % width;
        if column == contract.feature_width {
            bias[action] = quantized;
        } else {
            weights[action * contract.feature_width + column] = quantized;
        }
    }
    let digest = canonical_cell_head_digest_v1(
        template.cell_id(),
        template.generation(),
        template.encoder_digest(),
        template.input_width(),
        template.action_width(),
        &weights,
        &bias,
        template.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        template.cell_id().clone(),
        template.generation(),
        template.encoder_digest(),
        digest,
        template.input_width(),
        template.action_width(),
        weights,
        bias,
        template.abstain_threshold_q24(),
    )
    .map_err(|_| E::HeadMismatch)?;
    Ok(HeadRidgeCandidateV1 {
        head,
        source_head_digest: template.head_digest(),
        contract_digest: contract.digest().map_err(|_| E::ContractMismatch)?,
        sample_count: statistics.sample_count(),
        parameters_f64: parameters,
        maximum_scaled_normal_equation_residual: maximum_residual,
        maximum_parameter_quantization_error: maximum_error,
        feature_box_output_quantization_error_bound: (8.0 * contract.feature_width as f64 + 1.0)
            / (2.0 * Q24)
            + 1.0 / Q24,
    })
}

#[cfg(test)]
#[path = "head_ridge_tests.rs"]
mod tests;
