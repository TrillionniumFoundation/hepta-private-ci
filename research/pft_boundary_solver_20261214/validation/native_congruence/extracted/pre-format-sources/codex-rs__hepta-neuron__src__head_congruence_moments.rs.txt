//! Declared moments whose Gram PSD follows from a bounded integer congruence.
//!
//! A nonsingular lower-triangular C and weak symmetric diagonal dominance of
//! C G C^T prove G is PSD. This admits some non-SDD and singular Gram matrices
//! while preserving the existing ridge objective and residual error bound.
//! It does not establish finite-row realizability or external source truth.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::HeadLearningContractV1;
use crate::MAX_CELL_HEAD_Q24_V1;

const MAX_WIDTH: usize = 64;
const MAX_ROWS: usize = 65_536;
const MAX_TRANSFORM_WORD: u32 = 1 << 20;
const Q24: i128 = 1 << 24;

/// A checked PSD quadratic declaration, with an exact integer change of basis.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadCongruenceMomentsV1 {
    contract: HeadLearningContractV1,
    contract_digest: Digest32,
    samples: BTreeSet<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    transform: Vec<i32>,
    minimum_transformed_margin_q48: i128,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadCongruenceMomentsErrorV1 {
    InvalidContract,
    Capacity,
    InvalidSample,
    DuplicateSample,
    Shape,
    MomentRange,
    BiasMoment,
    AsymmetricGram,
    TransformRange,
    NotInvertibleLowerTriangular,
    NotTransformedDiagonallyDominant,
    ArithmeticOverflow,
}

impl fmt::Display for HeadCongruenceMomentsErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for HeadCongruenceMomentsErrorV1 {}

impl HeadCongruenceMomentsV1 {
    /// Admit bounded canonical moments using C G C^T, without sample rows.
    ///
    /// Gram and C are row-major; RHS is action-major. C has integer entries
    /// bounded by 2^20, zero entries above the diagonal, and nonzero diagonal.
    /// No lambda adjustment, matrix projection or numerical repair is applied.
    pub fn from_declared_moments(
        contract: HeadLearningContractV1,
        sample_ids: Vec<Digest32>,
        gram_q48: Vec<i128>,
        rhs_q48: Vec<i128>,
        transform: Vec<i32>,
    ) -> Result<Self, HeadCongruenceMomentsErrorV1> {
        use HeadCongruenceMomentsErrorV1 as E;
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
        if gram_q48.len() != width * width
            || rhs_q48.len() != width * contract.action_ids.len()
            || transform.len() != width * width
        {
            return Err(E::Shape);
        }
        let n = n as i128;
        let maximum_word = i128::from(MAX_CELL_HEAD_Q24_V1);
        let bound = n * maximum_word * maximum_word;
        let bias_bound = n * maximum_word * Q24;
        if gram_q48[bias * width + bias] != n * Q24 * Q24 {
            return Err(E::BiasMoment);
        }
        for row in 0..width {
            for col in 0..width {
                let value = gram_q48[row * width + col];
                let limit = if row == bias || col == bias {
                    bias_bound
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
                let c = transform[row * width + col];
                if c.unsigned_abs() > MAX_TRANSFORM_WORD {
                    return Err(E::TransformRange);
                }
                if (row < col && c != 0) || (row == col && c == 0) {
                    return Err(E::NotInvertibleLowerTriangular);
                }
            }
        }
        for action in rhs_q48.chunks_exact(width) {
            for (feature, value) in action.iter().enumerate() {
                let limit = if feature == bias { bias_bound } else { bound };
                if value.unsigned_abs() > limit as u128 {
                    return Err(E::MomentRange);
                }
                if feature == bias && value % Q24 != 0 {
                    return Err(E::BiasMoment);
                }
            }
        }

        // |G_ij| <= 2^70, |C_ij| <= 2^20, width <= 65.
        // Every partial sum is bounded by 65*2^90 or 65^2*2^110.
        let mut product = vec![0_i128; width * width];
        for row in 0..width {
            for col in 0..width {
                let mut value = 0_i128;
                for inner in 0..width {
                    value = i128::from(transform[row * width + inner])
                        .checked_mul(gram_q48[inner * width + col])
                        .and_then(|term| value.checked_add(term))
                        .ok_or(E::ArithmeticOverflow)?;
                }
                product[row * width + col] = value;
            }
        }
        let mut transformed = vec![0_i128; width * width];
        for row in 0..width {
            for col in 0..width {
                let mut value = 0_i128;
                for inner in 0..width {
                    value = product[row * width + inner]
                        .checked_mul(i128::from(transform[col * width + inner]))
                        .and_then(|term| value.checked_add(term))
                        .ok_or(E::ArithmeticOverflow)?;
                }
                transformed[row * width + col] = value;
            }
        }
        let mut minimum_margin = i128::MAX;
        for row in 0..width {
            let mut remaining = transformed[row * width + row];
            if remaining < 0 {
                return Err(E::NotTransformedDiagonallyDominant);
            }
            for col in 0..width {
                if row != col {
                    let magnitude = transformed[row * width + col].unsigned_abs();
                    // Subtract from the available diagonal; do not accumulate
                    // a potentially much larger rejected off-diagonal sum.
                    if magnitude > remaining as u128 {
                        return Err(E::NotTransformedDiagonallyDominant);
                    }
                    remaining -= magnitude as i128;
                }
            }
            minimum_margin = minimum_margin.min(remaining);
        }
        Ok(Self {
            contract,
            contract_digest,
            samples,
            gram_q48,
            rhs_q48,
            transform,
            minimum_transformed_margin_q48: minimum_margin,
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
    pub fn transform(&self) -> &[i32] {
        &self.transform
    }
    pub fn minimum_transformed_margin_q48(&self) -> i128 {
        self.minimum_transformed_margin_q48
    }

    /// Bind the original moments and exact admitted transform in a distinct domain.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.head-moments.congruence-psd.q48.v1\0".to_vec();
        bytes.extend_from_slice(self.contract_digest.as_array());
        bytes.extend_from_slice(&(self.samples.len() as u64).to_be_bytes());
        for id in &self.samples {
            bytes.extend_from_slice(id.as_array());
        }
        for value in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in &self.transform {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[cfg(test)]
#[path = "head_congruence_moments_tests.rs"]
mod tests;
