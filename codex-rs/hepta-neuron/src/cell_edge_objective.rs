//! Explicit, deterministic objective for a fixed set of numerical Cell edges.
//! This arithmetic carries no adoption, authorization or quality assertion.

use std::error::Error;
use std::fmt;

const Q24: u128 = 1 << 24;
const Q48: u128 = 1 << 48;
const MAX_COEFFICIENT_Q24: u64 = 1_000_000 << 24;

/// J = SUM task squared error + lambda * SUM parameter drift squared
///     + price * row_count * extra_arithmetic_units_per_row.
/// No term is averaged. Task logits/value have equal weight; drift includes bias.
/// An arithmetic unit is one affine product-accumulate term or ReLU comparison.
/// This proxy excludes copying/hashing and is separate from observed CPU/wall cost.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellEdgeObjectiveV1 {
    pub ridge_q24: u64,
    pub edge_price_q24: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellEdgeScoreV1 {
    pub squared_error_q48: u128,
    pub parameter_drift_q48: u128,
    pub extra_arithmetic_units: u64,
    pub objective_q72: u128,
}

impl CellEdgeObjectiveV1 {
    /// The bounded Q24 coefficient is exactly representable in FP64 for the
    /// original ridge fitter; no coefficient is inferred from fitted outcomes.
    pub fn ridge_f64(&self) -> Result<f64, CellEdgeObjectiveError> {
        if self.ridge_q24 == 0
            || self.ridge_q24 > MAX_COEFFICIENT_Q24
            || self.edge_price_q24 > MAX_COEFFICIENT_Q24
        {
            return Err(CellEdgeObjectiveError::Coefficient);
        }
        Ok(self.ridge_q24 as f64 / Q24 as f64)
    }

    /// Q72 preserves the exact declared Q24 coefficients and Q48 measurements.
    /// Supplied measurements are descriptive inputs, never authority receipts.
    pub fn score(
        &self,
        squared_error_q48: u128,
        parameter_drift_q48: u128,
        rows: usize,
        extra_arithmetic_units_per_row: u64,
    ) -> Result<CellEdgeScoreV1, CellEdgeObjectiveError> {
        self.ridge_f64()?;
        if rows == 0 || rows > 256 {
            return Err(CellEdgeObjectiveError::Rows);
        }
        let extra_arithmetic_units = (rows as u64)
            .checked_mul(extra_arithmetic_units_per_row)
            .ok_or(CellEdgeObjectiveError::Overflow)?;
        let task = squared_error_q48.checked_mul(Q24);
        let drift = parameter_drift_q48.checked_mul(u128::from(self.ridge_q24));
        let edge = u128::from(extra_arithmetic_units)
            .checked_mul(u128::from(self.edge_price_q24))
            .and_then(|x| x.checked_mul(Q48));
        let objective_q72 = task
            .and_then(|x| drift.and_then(|y| x.checked_add(y)))
            .and_then(|x| edge.and_then(|y| x.checked_add(y)))
            .ok_or(CellEdgeObjectiveError::Overflow)?;
        Ok(CellEdgeScoreV1 {
            squared_error_q48,
            parameter_drift_q48,
            extra_arithmetic_units,
            objective_q72,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellEdgeObjectiveError {
    Coefficient,
    Rows,
    Overflow,
}

impl fmt::Display for CellEdgeObjectiveError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellEdgeObjectiveError {}

#[cfg(test)]
#[path = "cell_edge_objective_tests.rs"]
mod tests;
