//! Anchored ridge readout from exact, semantically compatible Cell statistics.
//!
//! The global prior is added once after merging unregularized moments. Every
//! augmented coordinate, including bias, is regularized. Cholesky and its
//! residual check qualify a binary64 solve; the returned Q24 words separately
//! satisfy parameter bounds and an exact integer squared-L2 edit budget.
//! This Q24-prior extension produces action rows only, with no adoption or reward
//! authority. It has a distinct module/API from the binary64-prior compiler on
//! the decentralized-cell-learning-native research branch.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::HeadStatisticsV1;
use crate::MAX_CELL_HEAD_Q24_V1;

const Q: i64 = 1 << 24;

/// The numerical global prior, with action meanings independent of wire order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AnchoredHeadPriorV1 {
    feature_width: usize,
    action_ids: Vec<StableId>,
    lambda_q24: i64,
    parameters_q24: Vec<i64>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AnchoredHeadRidgeErrorV1 {
    InvalidPrior,
    ContractMismatch,
    NumericallyUnresolved,
    ParameterRange,
    TrustRegion,
}

impl fmt::Display for AnchoredHeadRidgeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for AnchoredHeadRidgeErrorV1 {}

impl AnchoredHeadPriorV1 {
    /// Parameters are action-major, with the bias last in each augmented row.
    pub fn new(
        feature_width: usize,
        action_ids: Vec<StableId>,
        lambda_q24: i64,
        parameters_q24: Vec<i64>,
    ) -> Result<Self, AnchoredHeadRidgeErrorV1> {
        if !(1..=64).contains(&feature_width)
            || !(1..=16).contains(&action_ids.len())
            || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
            || !(1..=MAX_CELL_HEAD_Q24_V1).contains(&lambda_q24)
            || parameters_q24.len() != (feature_width + 1) * action_ids.len()
            || parameters_q24
                .iter()
                .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
        {
            return Err(AnchoredHeadRidgeErrorV1::InvalidPrior);
        }
        Ok(Self {
            feature_width,
            action_ids,
            lambda_q24,
            parameters_q24,
        })
    }

    pub fn lambda_q24(&self) -> i64 {
        self.lambda_q24
    }

    /// Pins actual prior numbers. Action permutations retain the same meaning.
    pub fn digest(&self) -> Digest32 {
        let width = self.feature_width + 1;
        let mut bytes = b"hepta.head-ridge.anchor.all-coordinates.q24.v1\0".to_vec();
        bytes.extend_from_slice(&(self.feature_width as u64).to_be_bytes());
        bytes.extend_from_slice(&self.lambda_q24.to_be_bytes());
        bytes.extend_from_slice(&(self.action_ids.len() as u64).to_be_bytes());
        let mut rows: Vec<_> = self.action_ids.iter().enumerate().collect();
        rows.sort_by_key(|(_, left)| *left);
        for (index, action) in rows {
            let id = action.as_str().as_bytes();
            bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(id);
            for word in &self.parameters_q24[index * width..(index + 1) * width] {
                bytes.extend_from_slice(&word.to_be_bytes());
            }
        }
        Digest32::of_bytes(&bytes)
    }
}

/// Unit-weight squared error plus one lambda times squared distance to anchor.
pub fn anchored_head_ridge_objective_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.head-ridge.unit-weight.all-coordinates-anchor.v1\0")
}

#[derive(Clone, Debug, PartialEq)]
pub struct AnchoredHeadSolutionV1 {
    pub contract_digest: Digest32,
    pub statistics_digest: Digest32,
    pub candidate_digest: Digest32,
    /// Action-major Q24 parameters, including the final bias coordinate.
    pub action_parameters_q24: Vec<i64>,
    pub maximum_relative_solve_residual: f64,
    /// Exact residual of the represented Q24 words in normal equations, Q72.
    pub normal_residual_q72: Vec<i128>,
    pub edit_squared_l2_q48: u128,
}

/// Solve merged moments, applying the prior once and qualifying represented words.
pub fn solve_anchored_head_ridge_v1(
    statistics: &HeadStatisticsV1,
    prior: &AnchoredHeadPriorV1,
    maximum_delta_l2_q24: u64,
) -> Result<AnchoredHeadSolutionV1, AnchoredHeadRidgeErrorV1> {
    use AnchoredHeadRidgeErrorV1 as E;
    let contract = statistics.contract();
    let contract_digest = contract.digest().map_err(|_| E::ContractMismatch)?;
    if contract.feature_width != prior.feature_width
        || contract.action_ids != prior.action_ids
        || contract.prior_digest != prior.digest()
        || contract.objective_digest != anchored_head_ridge_objective_v1()
    {
        return Err(E::ContractMismatch);
    }
    let statistics_digest = statistics.digest().map_err(|_| E::ContractMismatch)?;
    let width = contract.feature_width + 1;
    let scale = Q as f64;
    let lambda = prior.lambda_q24 as f64 / scale;
    let mut matrix: Vec<_> = statistics
        .gram_q48()
        .iter()
        .map(|word| *word as f64 / (scale * scale))
        .collect();
    for i in 0..width {
        matrix[i * width + i] += lambda;
    }
    let mut lower = vec![0.0; width * width];
    for i in 0..width {
        for j in 0..=i {
            let value = matrix[i * width + j]
                - (0..j)
                    .map(|k| lower[i * width + k] * lower[j * width + k])
                    .sum::<f64>();
            if !value.is_finite() || (i == j && value <= 0.0) {
                return Err(E::NumericallyUnresolved);
            }
            lower[i * width + j] = if i == j {
                value.sqrt()
            } else {
                value / lower[j * width + j]
            };
        }
    }
    let mut words = Vec::with_capacity(prior.parameters_q24.len());
    let mut maximum_relative_solve_residual = 0.0_f64;
    for (rhs, anchor) in statistics
        .rhs_q48()
        .chunks_exact(width)
        .zip(prior.parameters_q24.chunks_exact(width))
    {
        let rhs: Vec<_> = rhs
            .iter()
            .zip(anchor)
            .map(|(moment, word)| {
                *moment as f64 / (scale * scale) + lambda * (*word as f64 / scale)
            })
            .collect();
        let mut solution = rhs.clone();
        for i in 0..width {
            solution[i] = (rhs[i]
                - (0..i)
                    .map(|j| lower[i * width + j] * solution[j])
                    .sum::<f64>())
                / lower[i * width + i];
        }
        for i in (0..width).rev() {
            solution[i] = (solution[i]
                - (i + 1..width)
                    .map(|j| lower[j * width + i] * solution[j])
                    .sum::<f64>())
                / lower[i * width + i];
        }
        for i in 0..width {
            let products: Vec<_> = (0..width)
                .map(|j| matrix[i * width + j] * solution[j])
                .collect();
            let residual = (products.iter().sum::<f64>() - rhs[i]).abs()
                / (1.0 + rhs[i].abs() + products.iter().map(|x| x.abs()).sum::<f64>());
            if !residual.is_finite() || residual > 1e-10 {
                return Err(E::NumericallyUnresolved);
            }
            maximum_relative_solve_residual = maximum_relative_solve_residual.max(residual);
        }
        for value in solution {
            let rounded = (value * scale).round_ties_even();
            if !rounded.is_finite() || rounded.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err(E::ParameterRange);
            }
            words.push(rounded as i64);
        }
    }
    let edit_squared_l2_q48 = words
        .iter()
        .zip(&prior.parameters_q24)
        .map(|(new, old)| i128::from(*new - *old).unsigned_abs().pow(2))
        .sum::<u128>();
    if edit_squared_l2_q48 > u128::from(maximum_delta_l2_q24).pow(2) {
        return Err(E::TrustRegion);
    }
    // Bounded moments (2^70), Q24 words (2^27), and width <= 65 fit i128.
    let mut normal_residual_q72 = Vec::with_capacity(words.len());
    for (action, parameters) in words.chunks_exact(width).enumerate() {
        for i in 0..width {
            let index = action * width + i;
            let residual = (0..width)
                .map(|j| statistics.gram_q48()[i * width + j] * i128::from(parameters[j]))
                .sum::<i128>()
                - statistics.rhs_q48()[index] * i128::from(Q)
                + i128::from(prior.lambda_q24)
                    * i128::from(parameters[i] - prior.parameters_q24[index])
                    * i128::from(Q);
            normal_residual_q72.push(residual);
        }
    }
    let mut bytes = b"hepta.head-ridge.candidate.q24.v1\0".to_vec();
    bytes.extend_from_slice(contract_digest.as_array());
    bytes.extend_from_slice(statistics_digest.as_array());
    bytes.extend_from_slice(&maximum_delta_l2_q24.to_be_bytes());
    for word in &words {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    Ok(AnchoredHeadSolutionV1 {
        contract_digest,
        statistics_digest,
        candidate_digest: Digest32::of_bytes(&bytes),
        action_parameters_q24: words,
        maximum_relative_solve_residual,
        normal_residual_q72,
        edit_squared_l2_q48,
    })
}

#[path = "anchored_head_polish.rs"]
mod polish;
pub use polish::AnchoredHeadPolishErrorV1;
pub use polish::AnchoredHeadPolishV1;
pub use polish::solve_anchored_head_polished_v1;

#[cfg(test)]
#[path = "anchored_head_ridge_tests.rs"]
mod tests;

