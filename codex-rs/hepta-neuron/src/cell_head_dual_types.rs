//! Explicit objective and bounded accounting for the new dual proposal profile.

use super::CellHeadRidgeError as E;
use crate::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_types::Digest32;

pub const CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1: &str =
    "cell-head-action-only-dual-k-f64-exact-gap-q24-v1";
pub const CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1: &str =
    "hepta.cell.action-only-dual-exact-gap.update-dataset.v1";

/// A canonical nonnegative binary threshold. Construction does not authorize fit.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadDualGapThresholdV1 {
    mantissa: u128,
    binary_exponent: i32,
}

impl CellHeadDualGapThresholdV1 {
    /// Reject alternate encodings: zero is (0,0); a nonzero mantissa is odd.
    pub fn from_canonical(mantissa: u128, binary_exponent: i32) -> Result<Self, E> {
        if (mantissa == 0 && binary_exponent != 0)
            || (mantissa != 0 && mantissa.is_multiple_of(/*rhs*/ 2))
        {
            return Err(E::Plan);
        }
        Ok(Self {
            mantissa,
            binary_exponent,
        })
    }
    pub const fn mantissa(self) -> u128 {
        self.mantissa
    }
    pub const fn binary_exponent(self) -> i32 {
        self.binary_exponent
    }
}

/// Separate arithmetic bins, not equivalent FLOPs, physical work or charges.
/// Payload bounds cover logical numerical arrays/row commitments, not allocator
/// overhead, caller-retained input, bounded identity encoding or process RSS.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyDualCostV1 {
    pub fp_proposal_products: u64,
    pub statistics_products: u64,
    pub certificate_products: u64,
    pub bound_squares: u64,
    pub fp_payload_bytes: u64,
    pub statistics_payload_bytes: u64,
    pub certificate_payload_bytes: u64,
    pub numerical_payload_bytes: u64,
}

impl CellHeadActionOnlyDualCostV1 {
    /// This profile has 1..=31 training rows, 1..=64 input features and no more
    /// than 1024 trained scalars. Empty fitting is never a return-parent path.
    pub fn for_shape(rows: usize, input_width: usize, actions: usize) -> Result<Self, E> {
        if !(1..=31).contains(&rows)
            || !(1..=64).contains(&input_width)
            || !(1..=16).contains(&actions)
            || (input_width + 1) * actions > 1024
        {
            return Err(E::Samples);
        }
        let n = rows as u64;
        let p = input_width as u64 + 1;
        let k = actions as u64;
        // The shape checks above bound every expression, including additions,
        // below u64. These are defined conservative array/loop bounds.
        let fp_proposal_products =
            p * n * (n + 1) / 2 + (n * n * n - n) / 6 + (n + k) * n * (2 * n - 1) + 2 * n * p * k;
        let head_arrays = 8 * (k + 2) * p;
        let moments = 16 * (p * p + k * p);
        let row_commitments = 96 * n;
        let fp_payload_bytes = 8 * (2 * n * n + 2 * k * n + 4 * n + n * p + k * p) + head_arrays;
        let statistics_payload_bytes = moments + 16 * p + row_commitments + 2 * head_arrays;
        // Conservatively count the residual buffer and the canonical moment
        // digest buffer together, even though the former is dropped first.
        let certificate_payload_bytes =
            statistics_payload_bytes + 16 * k * p + 40 + row_commitments + moments;
        Ok(Self {
            fp_proposal_products,
            statistics_products: n * p * (p + k),
            certificate_products: k * p * (p + 2),
            bound_squares: k * p,
            fp_payload_bytes,
            statistics_payload_bytes,
            certificate_payload_bytes,
            numerical_payload_bytes: fp_payload_bytes.max(certificate_payload_bytes),
        })
    }
    /// Mixed scalar-product counts only. The separate bins remain authoritative.
    pub fn total_product_terms(self) -> u64 {
        self.fp_proposal_products
            + self.statistics_products
            + self.certificate_products
            + self.bound_squares
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyDualBudgetV1 {
    pub maximum_fp_proposal_products: u64,
    pub maximum_statistics_products: u64,
    pub maximum_certificate_products: u64,
    pub maximum_bound_squares: u64,
    pub maximum_numerical_payload_bytes: u64,
}

impl CellHeadActionOnlyDualBudgetV1 {
    pub(super) fn admit(&self, cost: CellHeadActionOnlyDualCostV1) -> Result<(), E> {
        if cost.fp_proposal_products > self.maximum_fp_proposal_products
            || cost.statistics_products > self.maximum_statistics_products
            || cost.certificate_products > self.maximum_certificate_products
            || cost.bound_squares > self.maximum_bound_squares
            || cost.numerical_payload_bytes > self.maximum_numerical_payload_bytes
        {
            return Err(E::Budget);
        }
        Ok(())
    }
}

/// The proposer and certificate use exactly lambda=ridge_q24/2^24. No old f64
/// plan is rounded into this profile. Every setting is part of its plan digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyDualPlanV1 {
    pub ridge_q24: u64,
    pub maximum_gap: CellHeadDualGapThresholdV1,
    pub maximum_parameter_delta_q24: i64,
    pub budget: CellHeadActionOnlyDualBudgetV1,
}

impl CellHeadActionOnlyDualPlanV1 {
    pub(crate) fn validate(&self) -> Result<(), E> {
        if !(1..=1_000_000 * (1_u64 << 24)).contains(&self.ridge_q24)
            || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&self.maximum_parameter_delta_q24)
        {
            return Err(E::Plan);
        }
        Ok(())
    }
    pub fn digest(&self) -> Result<Digest32, E> {
        self.validate()?;
        let b = &self.budget;
        Ok(Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1.as_bytes(),
            &self.ridge_q24.to_be_bytes(),
            &self.maximum_gap.mantissa.to_be_bytes(),
            &self.maximum_gap.binary_exponent.to_be_bytes(),
            &self.maximum_parameter_delta_q24.to_be_bytes(),
            &b.maximum_fp_proposal_products.to_be_bytes(),
            &b.maximum_statistics_products.to_be_bytes(),
            &b.maximum_certificate_products.to_be_bytes(),
            &b.maximum_bound_squares.to_be_bytes(),
            &b.maximum_numerical_payload_bytes.to_be_bytes(),
        ]))
    }
}
