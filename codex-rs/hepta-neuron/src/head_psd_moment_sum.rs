//! Exact sums of independently checked PSD moment declarations.
//!
//! Each source keeps its own PSD argument; congruence matrices may differ.
//! Only the original canonical Gram and RHS are added. The sum retains every
//! source digest and sample ID, but does not authenticate those IDs or establish
//! finite-row realizability, data-use permission, or model-selection authority.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::HeadCharpolyPsdMomentsV1;
use crate::HeadCongruenceMomentsV1;
use crate::HeadExactPsdMomentsV1;
use crate::HeadLearningContractV1;
use crate::HeadSddMomentsV1;

const MAX_ROWS: usize = 65_536;

/// Only these checked declarations can introduce a leaf into a PSD sum.
#[derive(Clone, Copy, Debug)]
pub enum HeadPsdMomentSourceV1<'a> {
    Sdd(&'a HeadSddMomentsV1),
    Congruence(&'a HeadCongruenceMomentsV1),
    Exact(&'a HeadExactPsdMomentsV1),
    Charpoly(&'a HeadCharpolyPsdMomentsV1),
}

/// A nonempty sum in one exact coordinate, objective and prior contract.
///
/// The private fields preserve PSD by construction. This is a declaration
/// identity, distinct from both row-built statistics and a single congruence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadPsdMomentSumV1 {
    contract: HeadLearningContractV1,
    samples: BTreeSet<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    sources: BTreeSet<Digest32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadPsdMomentSumErrorV1 {
    ContractMismatch,
    DuplicateSample,
    Capacity,
    ArithmeticOverflow,
}

impl fmt::Display for HeadPsdMomentSumErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadPsdMomentSumErrorV1 {}

impl HeadPsdMomentSumV1 {
    /// Copy an admitted leaf without treating its verification basis as data.
    pub fn from_source(source: HeadPsdMomentSourceV1<'_>) -> Self {
        let (contract, samples, gram, rhs, digest) = match source {
            HeadPsdMomentSourceV1::Sdd(value) => (
                value.contract(),
                value.sample_ids(),
                value.gram_q48(),
                value.rhs_q48(),
                value.digest(),
            ),
            HeadPsdMomentSourceV1::Congruence(value) => (
                value.contract(),
                value.sample_ids(),
                value.gram_q48(),
                value.rhs_q48(),
                value.digest(),
            ),
            HeadPsdMomentSourceV1::Exact(value) => (
                value.contract(),
                value.sample_ids(),
                value.gram_q48(),
                value.rhs_q48(),
                value.digest(),
            ),
            HeadPsdMomentSourceV1::Charpoly(value) => (
                value.contract(),
                value.sample_ids(),
                value.gram_q48(),
                value.rhs_q48(),
                value.digest(),
            ),
        };
        Self {
            contract: contract.clone(),
            samples: samples.clone(),
            gram_q48: gram.to_vec(),
            rhs_q48: rhs.to_vec(),
            sources: BTreeSet::from([digest]),
        }
    }

    /// Sum original coefficients after exact semantic and sample-set checks.
    ///
    /// No common congruence is required: v^T (sum G_i) v is a sum of
    /// nonnegative terms. Regularization is added by the solver only after
    /// this operation. Input operands stay unchanged on success or failure.
    /// Action permutations or feature transports require separate admission.
    pub fn merge_exact(&self, source: &Self) -> Result<Self, HeadPsdMomentSumErrorV1> {
        use HeadPsdMomentSumErrorV1 as E;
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
        Ok(Self {
            contract: self.contract.clone(),
            samples: self.samples.union(&source.samples).copied().collect(),
            gram_q48: sum(&self.gram_q48, &source.gram_q48)?,
            rhs_q48: sum(&self.rhs_q48, &source.rhs_q48)?,
            sources: self.sources.union(&source.sources).copied().collect(),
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

    /// Canonically ordered leaf identities, including each admitted transform.
    pub fn source_digests(&self) -> &BTreeSet<Digest32> {
        &self.sources
    }

    /// Bind leaves, complete sample set and original moments independently of
    /// the binary merge tree. Changing a leaf's proof changes this identity.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.head-moments.psd-sum.q48.v1\0".to_vec();
        // All leaves have the same immutable contract. Their domain-separated
        // digests already bind that contract, so no fallible re-admission is
        // needed in the identity projection of this checked sum.
        bytes.extend_from_slice(&(self.sources.len() as u64).to_be_bytes());
        for source in &self.sources {
            bytes.extend_from_slice(source.as_array());
        }
        bytes.extend_from_slice(&(self.samples.len() as u64).to_be_bytes());
        for sample in &self.samples {
            bytes.extend_from_slice(sample.as_array());
        }
        for word in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&word.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[cfg(test)]
#[path = "head_psd_moment_sum_tests.rs"]
mod tests;
