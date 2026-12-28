//! General bounded integer Gram admission without a transmitted PSD witness.
//!
//! The existing moment, bias and semantic bounds stay unchanged. The signs of
//! det(t I + G) are reconstructed exactly from a proved deterministic CRT bound.
//! The original G/RHS enter the ridge solver, with no change of coordinates.
//! This proves convexity, not finite-row realizability or external source truth.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::HeadLearningContractV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::head_charpoly_psd_math::CharpolyPsdCheck;
use crate::head_charpoly_psd_math::HeadCharpolyPsdMathErrorV1;
use crate::head_charpoly_psd_math::verify_charpoly_psd;

const Q24: i128 = 1 << 24;

/// Original coefficients whose Gram is PSD under exact characteristic signs.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadCharpolyPsdMomentsV1 {
    contract: HeadLearningContractV1,
    contract_digest: Digest32,
    samples: BTreeSet<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    check: CharpolyPsdCheck,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadCharpolyPsdMomentsErrorV1 {
    InvalidContract,
    Capacity,
    InvalidSample,
    DuplicateSample,
    Shape,
    MomentRange,
    BiasMoment,
    Math(HeadCharpolyPsdMathErrorV1),
}

impl fmt::Display for HeadCharpolyPsdMomentsErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadCharpolyPsdMomentsErrorV1 {}

impl HeadCharpolyPsdMomentsV1 {
    /// Admit one declaration without changing its coefficients or regularizer.
    /// The receiver computes the PSD test from the original Gram alone.
    pub fn from_declared_moments(
        contract: HeadLearningContractV1,
        sample_ids: Vec<Digest32>,
        gram_q48: Vec<i128>,
        rhs_q48: Vec<i128>,
    ) -> Result<Self, HeadCharpolyPsdMomentsErrorV1> {
        use HeadCharpolyPsdMomentsErrorV1 as E;
        let contract_digest = contract.digest().map_err(|_| E::InvalidContract)?;
        if sample_ids.is_empty() || sample_ids.len() > 65_536 {
            return Err(E::Capacity);
        }
        if sample_ids.iter().any(|id| id.is_zero()) {
            return Err(E::InvalidSample);
        }
        let count = sample_ids.len();
        let samples: BTreeSet<_> = sample_ids.into_iter().collect();
        if samples.len() != count {
            return Err(E::DuplicateSample);
        }
        let width = contract.feature_width + 1;
        let bias = width - 1;
        if gram_q48.len() != width * width || rhs_q48.len() != width * contract.action_ids.len() {
            return Err(E::Shape);
        }
        let count = count as i128;
        let maximum = i128::from(MAX_CELL_HEAD_Q24_V1);
        let bound = count * maximum * maximum;
        let bias_bound = count * maximum * Q24;
        if gram_q48[bias * width + bias] != count * Q24 * Q24 {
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
                if (row == bias || col == bias) && value % Q24 != 0 {
                    return Err(E::BiasMoment);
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
        let check = verify_charpoly_psd(width, &gram_q48).map_err(E::Math)?;
        Ok(Self {
            contract,
            contract_digest,
            samples,
            gram_q48,
            rhs_q48,
            check,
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

    pub fn rank(&self) -> usize {
        self.check.rank
    }

    pub fn verification_primes(&self) -> usize {
        self.check.verification_primes
    }

    /// Bind the original moments and contract in a witness-free identity domain.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.head-moments.charpoly-psd.q48.v1\0".to_vec();
        bytes.extend_from_slice(self.contract_digest.as_array());
        bytes.extend_from_slice(&(self.samples.len() as u64).to_be_bytes());
        for sample in &self.samples {
            bytes.extend_from_slice(sample.as_array());
        }
        for value in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[cfg(test)]
#[path = "head_charpoly_psd_moments_tests.rs"]
mod tests;
