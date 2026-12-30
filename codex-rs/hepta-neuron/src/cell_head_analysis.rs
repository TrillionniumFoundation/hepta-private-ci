//! Exact row ranges and paired numerical bounds for the existing integer head.
//!
//! This is a pure analysis of the syntactically legal feature box, not a claim
//! that an encoder reaches every point, preserves features across generations,
//! or that any candidate has publication, adoption or task-quality authority.

use std::error::Error;
use std::fmt;

use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::cell_head::CELL_HEAD_Q24_SCALE;
use crate::shared_encoder::MAX_SHARED_FEATURE_Q24;

/// Bounds on one row's mathematical score, before output-range rejection.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadRowBoundsV1 {
    pub base_min_q24: i64,
    pub base_max_q24: i64,
    pub candidate_min_q24: i64,
    pub candidate_max_q24: i64,
    /// Exact algebraic maximum over the full feature box for a common vector.
    /// A bound on successful returned outputs if either head can reject.
    pub absolute_difference_bound_q24: u64,
}

/// Immutable analysis retaining both complete, validated head identities.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPairBoundsV1 {
    base: CellHeadV1,
    candidate: CellHeadV1,
    rows: Vec<CellHeadRowBoundsV1>,
    base_outputs_in_range: bool,
    candidate_outputs_in_range: bool,
    abstention_gap_difference_bound_q24: u64,
}

impl CellHeadPairBoundsV1 {
    #[must_use]
    pub fn base_head(&self) -> &CellHeadV1 {
        &self.base
    }

    #[must_use]
    pub fn candidate_head(&self) -> &CellHeadV1 {
        &self.candidate
    }

    #[must_use]
    pub fn action_rows(&self) -> &[CellHeadRowBoundsV1] {
        &self.rows[..self.base.action_width()]
    }

    #[must_use]
    pub fn value_row(&self) -> CellHeadRowBoundsV1 {
        self.rows[self.base.action_width()]
    }

    #[must_use]
    pub fn uncertainty_row(&self) -> CellHeadRowBoundsV1 {
        self.rows[self.base.action_width() + 1]
    }

    /// Exact full-box numerical validity, conditional on a correctly bound
    /// batch. Includes nonnegative uncertainty, not just absolute score bounds.
    #[must_use]
    pub const fn base_outputs_in_range(&self) -> bool {
        self.base_outputs_in_range
    }

    #[must_use]
    pub const fn candidate_outputs_in_range(&self) -> bool {
        self.candidate_outputs_in_range
    }

    /// Bounds the change in (uncertainty - threshold), not the abstain bit.
    /// For integer parent gap g and this bound D, g >= D+1 preserves true,
    /// and g <= -D preserves false. A zero score bound alone is insufficient.
    #[must_use]
    pub const fn abstention_gap_difference_bound_q24(&self) -> u64 {
        self.abstention_gap_difference_bound_q24
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadAnalysisErrorV1 {
    CellIdentityMismatch,
    EncoderBindingMismatch,
    ShapeMismatch,
    ArithmeticOverflow,
}

impl fmt::Display for CellHeadAnalysisErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellHeadAnalysisErrorV1 {}

/// Analyze compatible heads on the same integer vector |x_i| <= 8 * 2^24.
///
/// Generations may differ: actual evaluation still needs each head's own
/// correctly bound batch. Equal encoder identity does not establish equal
/// features across generations. Scores use the existing single final trunc0
/// division, including bias in the numerator. Extremal scores are attained at
/// signed box vertices; current bounds keep all intermediate arithmetic in
/// i128 and the pre-rejection scores in i64.
///
/// With S=2^24, each row range is b +/- 8*sum(abs(w)); its paired difference
/// bound is abs(delta_b) + 8*sum(abs(delta_w)), with no rounding slack, attained
/// at a signed box vertex for the underlying numerical expressions. The
/// implementation uses the actual feature cap and scale, with checked wide
/// arithmetic. Returned score bounds also describe rows whose evaluate call
/// would reject; they do not invent a successful output for those rows.
pub fn analyze_cell_head_pair_v1(
    base: &CellHeadV1,
    candidate: &CellHeadV1,
) -> Result<CellHeadPairBoundsV1, CellHeadAnalysisErrorV1> {
    use CellHeadAnalysisErrorV1 as E;
    if base.cell_id() != candidate.cell_id() {
        return Err(E::CellIdentityMismatch);
    }
    if base.encoder_digest() != candidate.encoder_digest() {
        return Err(E::EncoderBindingMismatch);
    }
    if base.input_width() != candidate.input_width()
        || base.action_width() != candidate.action_width()
    {
        return Err(E::ShapeMismatch);
    }
    let mut rows = Vec::with_capacity(base.action_width() + 2);
    let mut base_valid = true;
    let mut candidate_valid = true;
    for row in 0..base.action_width() + 2 {
        let start = row * base.input_width();
        let end = start + base.input_width();
        let left = &base.weights_q24()[start..end];
        let right = &candidate.weights_q24()[start..end];
        let (base_min_q24, base_max_q24) = row_range(left, base.bias_q24()[row])?;
        let (candidate_min_q24, candidate_max_q24) = row_range(right, candidate.bias_q24()[row])?;
        let delta_l1 = left.iter().zip(right).try_fold(0_i128, |sum, (a, b)| {
            sum.checked_add((i128::from(*b) - i128::from(*a)).abs())
                .ok_or(E::ArithmeticOverflow)
        })?;
        let delta_bias =
            (i128::from(candidate.bias_q24()[row]) - i128::from(base.bias_q24()[row])).abs();
        let numerator = delta_l1
            .checked_mul(i128::from(MAX_SHARED_FEATURE_Q24))
            .and_then(|value| {
                delta_bias
                    .checked_mul(CELL_HEAD_Q24_SCALE)
                    .and_then(|bias| value.checked_add(bias))
            })
            .ok_or(E::ArithmeticOverflow)?;
        // For trunc0, |T(a)-T(b)| <= ceil(|a-b|/S), including opposite signs.
        let bound = numerator
            .checked_add(CELL_HEAD_Q24_SCALE - 1)
            .ok_or(E::ArithmeticOverflow)?
            / CELL_HEAD_Q24_SCALE;
        let absolute_difference_bound_q24 =
            u64::try_from(bound).map_err(|_| E::ArithmeticOverflow)?;
        let minimum = if row == base.action_width() + 1 {
            0
        } else {
            -MAX_CELL_HEAD_Q24_V1
        };
        base_valid &= base_min_q24 >= minimum && base_max_q24 <= MAX_CELL_HEAD_Q24_V1;
        candidate_valid &=
            candidate_min_q24 >= minimum && candidate_max_q24 <= MAX_CELL_HEAD_Q24_V1;
        rows.push(CellHeadRowBoundsV1 {
            base_min_q24,
            base_max_q24,
            candidate_min_q24,
            candidate_max_q24,
            absolute_difference_bound_q24,
        });
    }
    let abstention_gap_difference_bound_q24 = rows[base.action_width() + 1]
        .absolute_difference_bound_q24
        .checked_add(
            base.abstain_threshold_q24()
                .abs_diff(candidate.abstain_threshold_q24()),
        )
        .ok_or(E::ArithmeticOverflow)?;
    Ok(CellHeadPairBoundsV1 {
        base: base.clone(),
        candidate: candidate.clone(),
        rows,
        base_outputs_in_range: base_valid,
        candidate_outputs_in_range: candidate_valid,
        abstention_gap_difference_bound_q24,
    })
}

fn row_range(weights: &[i64], bias: i64) -> Result<(i64, i64), CellHeadAnalysisErrorV1> {
    use CellHeadAnalysisErrorV1 as E;
    let l1 = weights.iter().try_fold(0_i128, |sum, weight| {
        sum.checked_add(i128::from(*weight).abs())
            .ok_or(E::ArithmeticOverflow)
    })?;
    let radius = l1
        .checked_mul(i128::from(MAX_SHARED_FEATURE_Q24))
        .ok_or(E::ArithmeticOverflow)?;
    let center = i128::from(bias)
        .checked_mul(CELL_HEAD_Q24_SCALE)
        .ok_or(E::ArithmeticOverflow)?;
    let low = center.checked_sub(radius).ok_or(E::ArithmeticOverflow)? / CELL_HEAD_Q24_SCALE;
    let high = center.checked_add(radius).ok_or(E::ArithmeticOverflow)? / CELL_HEAD_Q24_SCALE;
    Ok((
        i64::try_from(low).map_err(|_| E::ArithmeticOverflow)?,
        i64::try_from(high).map_err(|_| E::ArithmeticOverflow)?,
    ))
}

#[cfg(test)]
#[path = "cell_head_analysis_tests.rs"]
mod tests;
