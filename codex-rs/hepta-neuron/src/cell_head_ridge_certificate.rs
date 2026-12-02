//! Integer suboptimality bound for the real affine SUM-ridge objective.
//! Native Q24 output truncation, task quality and authority are separate.

use super::CellHeadRidgeStatisticsV1;
use super::Q;
use crate::CellHeadArtifactV1;
use crate::CellHeadRidgeError;
use crate::CellHeadV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

pub const CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1: &str =
    "cell-head-affine-ridge-residual-i128-u128-gap-v1";
const MAX_RIDGE_Q24: u64 = 1_000_000 * (1 << 24);
// n<=256, p<=65, k<=17; all data/parameters <=8Q, lambda<=1e6.
// |r| <= (512*n*p + 64*n + 16*1e6) Q^3 < 2^97.
const MAX_RESIDUAL: u128 = 24_536_064 * (1_u128 << 72);

/// Canonical nonnegative bound: mantissa * 2^binary_exponent.
/// Zero is (0,0); a nonzero mantissa is odd. No floating-point conversion.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadRidgeGapUpperBoundV1 {
    mantissa: u128,
    binary_exponent: i32,
}

impl CellHeadRidgeGapUpperBoundV1 {
    /// Add a nonnegative Q96 allowance with upward rounding only. This is a
    /// private numerical operation; it does not admit a supplied certificate.
    pub(super) fn add_q96(self, allowance: u128) -> Result<Self, CellHeadRidgeError> {
        if allowance == 0 {
            return Ok(self);
        }
        let round_up = |value: u128, shift: u32| {
            if shift == 0 {
                value
            } else if shift >= 128 {
                u128::from(value != 0)
            } else {
                (value >> shift) + u128::from(value & ((1_u128 << shift) - 1) != 0)
            }
        };
        let (mut mantissa, mut exponent) = if self.mantissa == 0 {
            (allowance, -96)
        } else {
            let exponent = self.binary_exponent.max(-96);
            let left_shift = (i64::from(exponent) - i64::from(self.binary_exponent)).min(128);
            let right_shift = (i64::from(exponent) + 96).min(128);
            let left = round_up(self.mantissa, left_shift as u32);
            let right = round_up(allowance, right_shift as u32);
            if let Some(sum) = left.checked_add(right) {
                (sum, exponent)
            } else {
                // Each rounded summand now fits in 126 bits (or equals 2^126),
                // so their sum is at most 2^127. No low bits round downward.
                let sum = round_up(left, 2) + round_up(right, 2);
                let exponent = exponent
                    .checked_add(2)
                    .ok_or(CellHeadRidgeError::Numerical)?;
                (sum, exponent)
            }
        };
        let zeros = mantissa.trailing_zeros();
        mantissa >>= zeros;
        exponent = exponent
            .checked_add(zeros as i32)
            .ok_or(CellHeadRidgeError::Numerical)?;
        Ok(Self {
            mantissa,
            binary_exponent: exponent,
        })
    }

    pub const fn mantissa(&self) -> u128 {
        self.mantissa
    }

    pub const fn binary_exponent(&self) -> i32 {
        self.binary_exponent
    }

    /// Exact comparison against a nonnegative binary-scaled threshold.
    /// Arbitrary i32 threshold exponents are safe: bit orders use i64.
    pub fn is_at_most(&self, mantissa: u128, binary_exponent: i32) -> bool {
        if self.mantissa == 0 || mantissa == 0 {
            return self.mantissa == 0;
        }
        let left_exp = i64::from(self.binary_exponent);
        let right_exp = i64::from(binary_exponent);
        let left_top = left_exp + i64::from(128 - self.mantissa.leading_zeros());
        let right_top = right_exp + i64::from(128 - mantissa.leading_zeros());
        if left_top != right_top {
            return left_top < right_top;
        }
        // Equal top orders imply exponent difference == opposite bit-length
        // difference, at most 127. Only the shorter mantissa is shifted; the
        // aligned value still occupies at most 128 bits.
        if left_exp >= right_exp {
            (self.mantissa << (left_exp - right_exp) as u32) <= mantissa
        } else {
            self.mantissa <= (mantissa << (right_exp - left_exp) as u32)
        }
    }
}

/// A local conditional bound, not a wire admission or reward certificate.
/// Recompute against trusted statistics rather than trusting supplied fields.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadRidgeCertificateV1 {
    pub profile: &'static str,
    pub parent_head_digest: Digest32,
    pub candidate_head_digest: Digest32,
    pub statistics_digest: Digest32,
    /// This certificate's exact objective coefficient is ridge_q24 / 2^24.
    /// No claim is made about an unspecified f64 fitter plan.
    pub ridge_q24: u64,
    pub training_rows: usize,
    pub trained_outputs: usize,
    pub gap_upper_bound: CellHeadRidgeGapUpperBoundV1,
    /// Signed integer products for r = W*S + Q*(L*(W-Wp)-T).
    pub residual_product_count: u64,
    pub bound_square_count: u64,
    /// This operation only, including binding/hash/allocation; not total fit cost.
    pub certificate_elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

impl CellHeadRidgeStatisticsV1 {
    /// Certify J(Wq)-min J for real affine predictions, SUM loss and lambda=L/Q.
    /// The candidate must be the same Cell/family's adjacent generation with
    /// unchanged uncertainty and abstention semantics. L must be explicit Q24.
    /// This does not bound native output-truncation loss without a separate
    /// bridge, evaluate row outputs, or bypass any existing solver/adoption gate.
    pub fn certify_affine_gap(
        &self,
        candidate: &CellHeadArtifactV1,
        ridge_q24: u64,
    ) -> Result<CellHeadRidgeCertificateV1, CellHeadRidgeError> {
        let started = Instant::now();
        let result = residual_gap_bound(self.moments(), candidate, ridge_q24)?;
        let parent = &self.parent;
        let head = candidate.head();
        let statistics_digest = self.digest();
        Ok(CellHeadRidgeCertificateV1 {
            profile: CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1,
            parent_head_digest: parent.head_digest(),
            candidate_head_digest: head.head_digest(),
            statistics_digest,
            ridge_q24,
            training_rows: self.rows.len(),
            trained_outputs: result.trained_outputs,
            gap_upper_bound: result.gap_upper_bound,
            residual_product_count: result.residual_product_count,
            bound_square_count: result.bound_square_count,
            certificate_elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

pub(super) struct ResidualBound {
    pub trained_outputs: usize,
    pub gap_upper_bound: CellHeadRidgeGapUpperBoundV1,
    pub residual_product_count: u64,
    pub bound_square_count: u64,
}

/// Closed objective determines trained rows and the entire frozen tail.
/// Only parent-bound private statistics can reach this numerical kernel.
pub(super) fn residual_gap_bound(
    moments: super::core::MomentView<'_>,
    candidate: &CellHeadArtifactV1,
    ridge_q24: u64,
) -> Result<ResidualBound, CellHeadRidgeError> {
    if !(1..=MAX_RIDGE_Q24).contains(&ridge_q24) {
        return Err(CellHeadRidgeError::Plan);
    }
    let head = candidate.head();
    let parent = moments.parent;
    let d = parent.input_width();
    let p = d + 1;
    let k = moments.objective.channels().count(parent.action_width());
    let generation = parent
        .generation()
        .next()
        .map_err(|_| CellHeadRidgeError::Generation)?;
    if head.cell_id() != parent.cell_id()
        || head.encoder_digest() != parent.encoder_digest()
        || head.input_width() != d
        || head.action_width() != parent.action_width()
        || head.generation() != generation
        || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
        || head.weights_q24()[k * d..] != parent.weights_q24()[k * d..]
        || head.bias_q24()[k..] != parent.bias_q24()[k..]
    {
        return Err(CellHeadRidgeError::Binding);
    }
    let coefficient = |h: &CellHeadV1, row: usize, column: usize| {
        i128::from(if column == d {
            h.bias_q24()[row]
        } else {
            h.weights_q24()[row * d + column]
        })
    };
    let l = i128::from(ridge_q24);
    let mut residuals = Vec::with_capacity(k * p);
    for row in 0..k {
        for i in 0..p {
            let mut dot = 0_i128;
            for j in 0..p {
                let product = coefficient(head, row, j)
                    .checked_mul(moments.gram_q48[j * p + i])
                    .ok_or(CellHeadRidgeError::Numerical)?;
                dot = dot
                    .checked_add(product)
                    .ok_or(CellHeadRidgeError::Numerical)?;
            }
            let delta = coefficient(head, row, i)
                .checked_sub(coefficient(parent, row, i))
                .ok_or(CellHeadRidgeError::Numerical)?;
            let offset = l
                .checked_mul(delta)
                .and_then(|v| v.checked_sub(moments.rhs_q48[row * p + i]))
                .and_then(|v| Q.checked_mul(v))
                .ok_or(CellHeadRidgeError::Numerical)?;
            let residual = dot
                .checked_add(offset)
                .ok_or(CellHeadRidgeError::Numerical)?
                .unsigned_abs();
            if residual > MAX_RESIDUAL {
                return Err(CellHeadRidgeError::Numerical);
            }
            residuals.push(residual);
        }
    }
    let maximum = residuals.iter().copied().max().unwrap_or(0);
    let shift = (128 - maximum.leading_zeros()).saturating_sub(58);
    let mask = (1_u128 << shift) - 1;
    let mut squared = 0_u128;
    for value in residuals {
        let rounded = (value >> shift)
            .checked_add(u128::from(value & mask != 0))
            .ok_or(CellHeadRidgeError::Numerical)?;
        let term = rounded
            .checked_mul(rounded)
            .ok_or(CellHeadRidgeError::Numerical)?;
        squared = squared
            .checked_add(term)
            .ok_or(CellHeadRidgeError::Numerical)?;
    }
    // Each rounded residual <=2^58 and at most 1105 squares: N<2^127.
    // ceil(N/L) * 2^(2*shift-120) >= sum(r^2)/(L*Q^5).
    let l = u128::from(ridge_q24);
    let mantissa = (squared / l)
        .checked_add(u128::from(!squared.is_multiple_of(l)))
        .ok_or(CellHeadRidgeError::Numerical)?;
    let gap_upper_bound = if mantissa == 0 {
        CellHeadRidgeGapUpperBoundV1 {
            mantissa: 0,
            binary_exponent: 0,
        }
    } else {
        let zeros = mantissa.trailing_zeros();
        CellHeadRidgeGapUpperBoundV1 {
            mantissa: mantissa >> zeros,
            binary_exponent: 2 * shift as i32 - 120 + zeros as i32,
        }
    };
    Ok(ResidualBound {
        trained_outputs: k,
        gap_upper_bound,
        residual_product_count: (k * p * (p + 2)) as u64,
        bound_square_count: (k * p) as u64,
    })
}

#[cfg(test)]
#[path = "cell_head_ridge_certificate_tests.rs"]
mod tests;
