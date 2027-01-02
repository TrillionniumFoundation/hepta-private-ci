//! Bounded declared quadratic coefficients admitted without row witnesses.
//!
//! Symmetric diagonal dominance proves Gram PSD. The remaining checks are
//! necessary bounded-Q24 moment conditions, not proof of joint realizability
//! by finite rows, honest sampling, source identity, privacy, or authorization.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::HeadLearningContractV1;
use crate::MAX_CELL_HEAD_Q24_V1;

const MAX_WIDTH: usize = 64;
const MAX_ROWS: usize = 65_536;
const Q24: i128 = 1 << 24;

/// A PSD, bounded quadratic declaration; distinct from row-constructed statistics.
///
/// The caller separately checks the packet, canonical coordinates, owner-issued
/// allocation, and source evidence. ID uniqueness here is only set uniqueness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadSddMomentsV1 {
    contract: HeadLearningContractV1,
    contract_digest: Digest32,
    samples: BTreeSet<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    minimum_diagonal_margin_q48: i128,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadSddMomentsErrorV1 {
    InvalidContract,
    Capacity,
    InvalidSample,
    DuplicateSample,
    Shape,
    MomentRange,
    BiasMoment,
    AsymmetricGram,
    NotDiagonallyDominant,
    ContractMismatch,
    ArithmeticOverflow,
}

impl fmt::Display for HeadSddMomentsErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for HeadSddMomentsErrorV1 {}

impl HeadSddMomentsV1 {
    /// Admit canonical Q48 coefficients without receiving any sample rows.
    /// RHS is action-major; Gram's last coordinate is the constant Q24(1).
    /// No projection, regularizer adjustment, or semantic authenticity is applied.
    pub fn from_declared_moments(
        contract: HeadLearningContractV1,
        sample_ids: Vec<Digest32>,
        gram_q48: Vec<i128>,
        rhs_q48: Vec<i128>,
    ) -> Result<Self, HeadSddMomentsErrorV1> {
        use HeadSddMomentsErrorV1 as E;
        let contract_digest = contract.digest().map_err(|_| E::InvalidContract)?;
        if contract.feature_width > MAX_WIDTH
            || sample_ids.is_empty()
            || sample_ids.len() > MAX_ROWS
        {
            return Err(E::Capacity);
        }
        if sample_ids.iter().any(|id| id.is_zero()) {
            return Err(E::InvalidSample);
        }
        let n = sample_ids.len();
        let samples: BTreeSet<_> = sample_ids.into_iter().collect();
        if samples.len() != n {
            return Err(E::DuplicateSample);
        }
        let width = contract.feature_width + 1;
        let bias = width - 1;
        if gram_q48.len() != width * width || rhs_q48.len() != width * contract.action_ids.len() {
            return Err(E::Shape);
        }
        let n = n as i128;
        let maximum_word = i128::from(MAX_CELL_HEAD_Q24_V1);
        let bound = n * maximum_word * maximum_word;
        let bias_cross_bound = n * maximum_word * Q24;
        if gram_q48[bias * width + bias] != n * Q24 * Q24 {
            return Err(E::BiasMoment);
        }
        for row in 0..width {
            for col in 0..width {
                let value = gram_q48[row * width + col];
                let limit = if row == bias || col == bias {
                    bias_cross_bound
                } else {
                    bound
                };
                if value.unsigned_abs() > limit as u128 {
                    return Err(E::MomentRange);
                }
                if value != gram_q48[col * width + row] {
                    return Err(E::AsymmetricGram);
                }
                if (row == bias || col == bias) && value % Q24 != 0 {
                    return Err(E::BiasMoment);
                }
            }
        }
        for action in rhs_q48.chunks_exact(width) {
            for (feature, value) in action.iter().enumerate() {
                let limit = if feature == bias {
                    bias_cross_bound
                } else {
                    bound
                };
                if value.unsigned_abs() > limit as u128 {
                    return Err(E::MomentRange);
                }
                if feature == bias && value % Q24 != 0 {
                    return Err(E::BiasMoment);
                }
            }
        }
        let mut minimum_margin = i128::MAX;
        for row in 0..width {
            let mut off_diagonal = 0_i128;
            for col in 0..width {
                if row != col {
                    off_diagonal = off_diagonal
                        .checked_add(
                            gram_q48[row * width + col]
                                .checked_abs()
                                .ok_or(E::ArithmeticOverflow)?,
                        )
                        .ok_or(E::ArithmeticOverflow)?;
                }
            }
            let margin = gram_q48[row * width + row]
                .checked_sub(off_diagonal)
                .ok_or(E::ArithmeticOverflow)?;
            if margin < 0 {
                return Err(E::NotDiagonallyDominant);
            }
            minimum_margin = minimum_margin.min(margin);
        }
        Ok(Self {
            contract,
            contract_digest,
            samples,
            gram_q48,
            rhs_q48,
            minimum_diagonal_margin_q48: minimum_margin,
        })
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.contract
    }
    pub fn sample_count(&self) -> usize {
        self.samples.len()
    }
    pub fn sample_ids(&self) -> &BTreeSet<Digest32> {
        &self.samples
    }
    pub fn gram_q48(&self) -> &[i128] {
        &self.gram_q48
    }
    pub fn rhs_q48(&self) -> &[i128] {
        &self.rhs_q48
    }
    pub fn minimum_diagonal_margin_q48(&self) -> i128 {
        self.minimum_diagonal_margin_q48
    }

    /// A separate domain avoids presenting declarations as row-witness identities.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.head-moments.sdd-declared.q48.v1\0".to_vec();
        bytes.extend_from_slice(self.contract_digest.as_array());
        bytes.extend_from_slice(&(self.samples.len() as u64).to_be_bytes());
        for id in &self.samples {
            bytes.extend_from_slice(id.as_array());
        }
        for value in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }

    /// Positive sums in the same canonical coordinates preserve SDD and PSD.
    pub fn merge_exact(&self, source: &Self) -> Result<Self, HeadSddMomentsErrorV1> {
        use HeadSddMomentsErrorV1 as E;
        if self.contract != source.contract {
            return Err(E::ContractMismatch);
        }
        if !self.samples.is_disjoint(&source.samples) {
            return Err(E::DuplicateSample);
        }
        if self.samples.len() + source.samples.len() > MAX_ROWS {
            return Err(E::Capacity);
        }
        let sum = |left: &[i128], right: &[i128]| {
            left.iter()
                .zip(right)
                .map(|(a, b)| a.checked_add(*b).ok_or(E::ArithmeticOverflow))
                .collect::<Result<Vec<_>, _>>()
        };
        Self::from_declared_moments(
            self.contract.clone(),
            self.samples.union(&source.samples).copied().collect(),
            sum(&self.gram_q48, &source.gram_q48)?,
            sum(&self.rhs_q48, &source.rhs_q48)?,
        )
    }
}

#[cfg(test)]
#[path = "head_sdd_moments_tests.rs"]
mod tests;
