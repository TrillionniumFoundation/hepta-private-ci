//! Exact Q24 common weighted max-norm gain checks for caller-supplied bounds.
//!
//! If a continuous map has nonnegative componentwise Lipschitz bounds A, a
//! positive vector w with A w <= kappa w proves contraction in
//! max_i |x_i| / w_i when kappa < 1. This module checks that inequality without
//! division, rounding, floating-point tolerances, or spectral approximations.
//!
//! The caller must establish that A bounds the actual complete map on its
//! invariant domain, retain one common profile across versions, and account for
//! quantization error, drift, stale reads and coverage separately. The result
//! grants no model, source, owner, publication, utility or reward authority.

use std::error::Error as StdError;
use std::fmt;

pub const WEIGHTED_GAIN_Q24_V1: u32 = 1 << 24;
pub const MAX_WEIGHTED_GAIN_DIMENSION_V1: usize = 256;

/// An immutable common norm and strict contraction target.
///
/// Both matrix gains and positive weights use Q24 units. Weights need not sum
/// to one. Matrix entries may exceed one; nonuniform weights can still prove a
/// contraction. The constructor copies the weights, so later input changes
/// cannot silently replace the profile used by an existing check.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightedGainProfileV1 {
    weights_q24: Vec<u64>,
    kappa_q24: u32,
}

/// One exact Q48 row comparison. Private fields are constructed only on success.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct WeightedGainRowV1 {
    weighted_sum_q48: u128,
    weighted_limit_q48: u128,
}

/// A numerical result bound by immutable borrows to its exact profile and matrix.
///
/// This is not a runtime admission ticket. Keeping a report alive prevents safe
/// Rust callers from mutating the borrowed profile or gain slice. An external
/// owner still has to bind these values to the map that is actually applied.
#[derive(Debug, Eq, PartialEq)]
pub struct WeightedGainReportV1<'a> {
    profile: &'a WeightedGainProfileV1,
    gains_q24: &'a [u64],
    rows: Vec<WeightedGainRowV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightedGainErrorV1 {
    EmptyDimension,
    DimensionTooLarge {
        actual: usize,
        maximum: usize,
    },
    NonContractiveKappa {
        kappa_q24: u32,
    },
    ZeroWeight {
        index: usize,
    },
    ShapeOverflow,
    MatrixLength {
        expected: usize,
        actual: usize,
    },
    ProductOverflow {
        row: usize,
        column: usize,
    },
    SumOverflow {
        row: usize,
        column: usize,
    },
    LimitOverflow {
        row: usize,
    },
    GainExceeded {
        row: usize,
        weighted_sum_q48: u128,
        weighted_limit_q48: u128,
    },
}

impl fmt::Display for WeightedGainErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for WeightedGainErrorV1 {}

impl WeightedGainProfileV1 {
    pub fn new(weights_q24: &[u64], kappa_q24: u32) -> Result<Self, WeightedGainErrorV1> {
        if weights_q24.is_empty() {
            return Err(WeightedGainErrorV1::EmptyDimension);
        }
        if weights_q24.len() > MAX_WEIGHTED_GAIN_DIMENSION_V1 {
            return Err(WeightedGainErrorV1::DimensionTooLarge {
                actual: weights_q24.len(),
                maximum: MAX_WEIGHTED_GAIN_DIMENSION_V1,
            });
        }
        if kappa_q24 >= WEIGHTED_GAIN_Q24_V1 {
            return Err(WeightedGainErrorV1::NonContractiveKappa { kappa_q24 });
        }
        if let Some(index) = weights_q24.iter().position(|weight| *weight == 0) {
            return Err(WeightedGainErrorV1::ZeroWeight { index });
        }
        Ok(Self {
            weights_q24: weights_q24.to_vec(),
            kappa_q24,
        })
    }

    pub fn weights_q24(&self) -> &[u64] {
        &self.weights_q24
    }

    pub fn kappa_q24(&self) -> u32 {
        self.kappa_q24
    }

    /// Check a complete row-major, nonnegative gain matrix against this profile.
    ///
    /// For row i, this verifies the exact integer inequality
    /// sum_j gains[i,j] * weights[j] <= kappa * weights[i].
    /// All products and sums are checked u128 operations. Equality is accepted;
    /// a one-word excess or any arithmetic overflow is rejected. There is no
    /// partial publication and no mutation of the profile or matrix on failure.
    ///
    /// Gain bounds supplied from real-valued analysis must be rounded upward.
    /// The function does not infer gains from weights or observed trajectories.
    pub fn check<'a>(
        &'a self,
        gains_q24: &'a [u64],
    ) -> Result<WeightedGainReportV1<'a>, WeightedGainErrorV1> {
        let dimension = self.weights_q24.len();
        let expected = dimension
            .checked_mul(dimension)
            .ok_or(WeightedGainErrorV1::ShapeOverflow)?;
        if gains_q24.len() != expected {
            return Err(WeightedGainErrorV1::MatrixLength {
                expected,
                actual: gains_q24.len(),
            });
        }
        let mut rows = Vec::with_capacity(dimension);
        for (row, gains) in gains_q24.chunks_exact(dimension).enumerate() {
            let mut weighted_sum_q48 = 0_u128;
            for (column, (&gain, &weight)) in gains.iter().zip(&self.weights_q24).enumerate() {
                let product = u128::from(gain)
                    .checked_mul(u128::from(weight))
                    .ok_or(WeightedGainErrorV1::ProductOverflow { row, column })?;
                weighted_sum_q48 = weighted_sum_q48
                    .checked_add(product)
                    .ok_or(WeightedGainErrorV1::SumOverflow { row, column })?;
            }
            let weighted_limit_q48 = u128::from(self.kappa_q24)
                .checked_mul(u128::from(self.weights_q24[row]))
                .ok_or(WeightedGainErrorV1::LimitOverflow { row })?;
            if weighted_sum_q48 > weighted_limit_q48 {
                return Err(WeightedGainErrorV1::GainExceeded {
                    row,
                    weighted_sum_q48,
                    weighted_limit_q48,
                });
            }
            rows.push(WeightedGainRowV1 {
                weighted_sum_q48,
                weighted_limit_q48,
            });
        }
        Ok(WeightedGainReportV1 {
            profile: self,
            gains_q24,
            rows,
        })
    }
}

impl WeightedGainRowV1 {
    pub fn weighted_sum_q48(&self) -> u128 {
        self.weighted_sum_q48
    }

    pub fn weighted_limit_q48(&self) -> u128 {
        self.weighted_limit_q48
    }

    pub fn slack_q48(&self) -> u128 {
        self.weighted_limit_q48 - self.weighted_sum_q48
    }
}

impl WeightedGainReportV1<'_> {
    pub fn profile(&self) -> &WeightedGainProfileV1 {
        self.profile
    }

    pub fn gains_q24(&self) -> &[u64] {
        self.gains_q24
    }

    pub fn rows(&self) -> &[WeightedGainRowV1] {
        &self.rows
    }
}

#[cfg(test)]
#[path = "weighted_gain_tests.rs"]
mod tests;
