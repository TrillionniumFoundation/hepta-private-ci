//! Exact output-domain analysis for an explicitly supplied Encoder feature box.
//!
//! The Encoder owner supplies the box and the identity of its domain claim.
//! This module binds that declaration; it does not prove that the declaration
//! covers all service inputs. There is no default box, model install, or change
//! to the existing CellHeadV1::evaluate path.

use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderOwnerV1;
use crate::SharedFeatureBatchV1;

const Q24: i128 = 1_i128 << 24;

/// An immutable declaration about the Encoder's output feature coordinates.
///
/// Bounds are inclusive integer Q24 words. `domain_claim_digest` identifies
/// the owner's independently maintained input-domain/coverage statement; a
/// nonzero digest is an identity binding, not evidence that statement is true.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadInputBoxV1 {
    encoder_digest: Digest32,
    generation: Generation,
    domain_claim_digest: Digest32,
    lower_q24: Vec<i64>,
    upper_q24: Vec<i64>,
}

impl CellHeadInputBoxV1 {
    /// Bind explicitly supplied bounds to an existing Encoder owner.
    ///
    /// This calls no driver and derives no coverage claim from observed data.
    pub fn from_encoder_owner<D: SharedEncoderDriver>(
        owner: &SharedEncoderOwnerV1<D>,
        domain_claim_digest: Digest32,
        lower_q24: Vec<i64>,
        upper_q24: Vec<i64>,
    ) -> Result<Self, CellHeadBoxErrorV1> {
        if domain_claim_digest.is_zero() {
            return Err(CellHeadBoxErrorV1::EmptyDomainClaim);
        }
        if lower_q24.is_empty()
            || lower_q24.len() > MAX_CELL_HEAD_INPUT_WIDTH_V1
            || lower_q24.len() != upper_q24.len()
        {
            return Err(CellHeadBoxErrorV1::FeatureWidth);
        }
        for (index, (&lower, &upper)) in lower_q24.iter().zip(&upper_q24).enumerate() {
            if lower > upper {
                return Err(CellHeadBoxErrorV1::ReversedBounds(index));
            }
            if lower < -MAX_CELL_HEAD_Q24_V1 || upper > MAX_CELL_HEAD_Q24_V1 {
                return Err(CellHeadBoxErrorV1::InputRange(index));
            }
        }
        Ok(Self {
            encoder_digest: owner.encoder_digest(),
            generation: owner.generation(),
            domain_claim_digest,
            lower_q24,
            upper_q24,
        })
    }

    #[must_use]
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    #[must_use]
    pub const fn generation(&self) -> Generation {
        self.generation
    }

    #[must_use]
    pub fn domain_claim_digest(&self) -> Digest32 {
        self.domain_claim_digest
    }

    #[must_use]
    pub fn lower_q24(&self) -> &[i64] {
        &self.lower_q24
    }

    #[must_use]
    pub fn upper_q24(&self) -> &[i64] {
        &self.upper_q24
    }

    /// Canonical identity including owner, generation, claim, and every bound.
    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-head.encoder-input-box.q24.v1\0".to_vec();
        bytes.extend_from_slice(self.encoder_digest.as_array());
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(self.domain_claim_digest.as_array());
        bytes.extend_from_slice(&(self.lower_q24.len() as u64).to_be_bytes());
        for (&lower, &upper) in self.lower_q24.iter().zip(&self.upper_q24) {
            bytes.extend_from_slice(&lower.to_be_bytes());
            bytes.extend_from_slice(&upper.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }

    /// Check one actual encoded batch against this declaration.
    ///
    /// This checks current membership, not coverage of unobserved inputs.
    /// Cell membership and the remaining native checks stay with evaluate().
    pub fn require_batch(&self, batch: &SharedFeatureBatchV1) -> Result<(), CellHeadBoxErrorV1> {
        if batch.encoder_digest() != self.encoder_digest {
            return Err(CellHeadBoxErrorV1::EncoderBinding);
        }
        if batch.generation() != self.generation {
            return Err(CellHeadBoxErrorV1::GenerationBinding);
        }
        let features = batch.feature_vector_q24();
        if features.len() != self.lower_q24.len() {
            return Err(CellHeadBoxErrorV1::FeatureWidth);
        }
        for (index, ((&feature, &lower), &upper)) in features
            .iter()
            .zip(&self.lower_q24)
            .zip(&self.upper_q24)
            .enumerate()
        {
            if feature < lower || feature > upper {
                return Err(CellHeadBoxErrorV1::OutsideBox(index));
            }
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellHeadBoxRowKindV1 {
    Action(usize),
    Value,
    Uncertainty,
}

/// Exact extrema over the declared integer box, including native truncation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadBoxRowV1 {
    pub kind: CellHeadBoxRowKindV1,
    pub minimum_accumulator_q48: i128,
    pub maximum_accumulator_q48: i128,
    pub minimum_output_q24: i64,
    pub maximum_output_q24: i64,
}

impl CellHeadBoxRowV1 {
    /// Includes uncertainty's nonnegative output requirement.
    #[must_use]
    pub fn output_domain_holds(&self) -> bool {
        self.minimum_output_q24 >= -MAX_CELL_HEAD_Q24_V1
            && self.maximum_output_q24 <= MAX_CELL_HEAD_Q24_V1
            && (self.kind != CellHeadBoxRowKindV1::Uncertainty || self.minimum_output_q24 >= 0)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadBoxReportV1 {
    head_digest: Digest32,
    input_box_digest: Digest32,
    domain_claim_digest: Digest32,
    rows: Vec<CellHeadBoxRowV1>,
}

impl CellHeadBoxReportV1 {
    #[must_use]
    pub fn head_digest(&self) -> Digest32 {
        self.head_digest
    }

    #[must_use]
    pub fn input_box_digest(&self) -> Digest32 {
        self.input_box_digest
    }

    #[must_use]
    pub fn domain_claim_digest(&self) -> Digest32 {
        self.domain_claim_digest
    }

    #[must_use]
    pub fn rows(&self) -> &[CellHeadBoxRowV1] {
        &self.rows
    }

    /// Exact for the full declared box; sufficient for any covered subset.
    ///
    /// This asserts absence of OutputRangeViolation for those feature values,
    /// conditional on the existing batch binding/membership checks succeeding.
    /// It does not assert coverage, task quality, abstention, or adoption.
    #[must_use]
    pub fn output_domain_holds(&self) -> bool {
        self.rows.iter().all(CellHeadBoxRowV1::output_domain_holds)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellHeadBoxErrorV1 {
    EmptyDomainClaim,
    FeatureWidth,
    ReversedBounds(usize),
    InputRange(usize),
    EncoderBinding,
    GenerationBinding,
    OutsideBox(usize),
    ArithmeticOverflow,
}

impl fmt::Display for CellHeadBoxErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for CellHeadBoxErrorV1 {}

/// Analyze all action, value, and uncertainty rows without executing a model.
///
/// Structural or binding errors return Err. A negative output-domain result
/// returns Ok(report) so every row's worst bounds remain available; callers
/// must inspect report.output_domain_holds().
///
/// With Q=2^24, each native row computes trunc((b*Q + sum(w_i*a_i))/Q).
/// The affine extrema occur at coordinate endpoints. Integer division by a
/// positive Q is monotone, so dividing the two complete accumulators (once,
/// toward zero) gives the exact output extrema, including one-word boundaries.
pub fn check_cell_head_input_box_v1(
    head: &CellHeadV1,
    input_box: &CellHeadInputBoxV1,
) -> Result<CellHeadBoxReportV1, CellHeadBoxErrorV1> {
    use CellHeadBoxErrorV1 as E;
    if head.encoder_digest() != input_box.encoder_digest {
        return Err(E::EncoderBinding);
    }
    if head.generation() != input_box.generation {
        return Err(E::GenerationBinding);
    }
    if head.input_width() != input_box.lower_q24.len() {
        return Err(E::FeatureWidth);
    }
    let mut rows = Vec::with_capacity(head.action_width() + 2);
    for (row, weights) in head
        .weights_q24()
        .chunks_exact(head.input_width())
        .enumerate()
    {
        let bias = i128::from(head.bias_q24()[row])
            .checked_mul(Q24)
            .ok_or(E::ArithmeticOverflow)?;
        let mut minimum = bias;
        let mut maximum = bias;
        for ((&weight, &lower), &upper) in weights
            .iter()
            .zip(&input_box.lower_q24)
            .zip(&input_box.upper_q24)
        {
            let at_lower = i128::from(weight)
                .checked_mul(i128::from(lower))
                .ok_or(E::ArithmeticOverflow)?;
            let at_upper = i128::from(weight)
                .checked_mul(i128::from(upper))
                .ok_or(E::ArithmeticOverflow)?;
            minimum = minimum
                .checked_add(at_lower.min(at_upper))
                .ok_or(E::ArithmeticOverflow)?;
            maximum = maximum
                .checked_add(at_lower.max(at_upper))
                .ok_or(E::ArithmeticOverflow)?;
        }
        let kind = if row < head.action_width() {
            CellHeadBoxRowKindV1::Action(row)
        } else if row == head.action_width() {
            CellHeadBoxRowKindV1::Value
        } else {
            CellHeadBoxRowKindV1::Uncertainty
        };
        rows.push(CellHeadBoxRowV1 {
            kind,
            minimum_accumulator_q48: minimum,
            maximum_accumulator_q48: maximum,
            minimum_output_q24: i64::try_from(minimum / Q24).map_err(|_| E::ArithmeticOverflow)?,
            maximum_output_q24: i64::try_from(maximum / Q24).map_err(|_| E::ArithmeticOverflow)?,
        });
    }
    Ok(CellHeadBoxReportV1 {
        head_digest: head.head_digest(),
        input_box_digest: input_box.digest(),
        domain_claim_digest: input_box.domain_claim_digest,
        rows,
    })
}

#[cfg(test)]
#[path = "cell_head_box_tests.rs"]
mod tests;
