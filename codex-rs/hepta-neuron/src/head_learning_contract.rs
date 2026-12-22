//! Research boundary for action-head statistics in one explicit semantic space.
//!
//! Digests pin declarations; they do not authenticate teacher truth or permission.
//! Features/targets are Q24, rows have unit weight, and the appended bias is Q24(1).
//! This module leaves the existing CellHead V1 representation and digest unchanged.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;

const MAX_WIDTH: usize = 64;
const MAX_ROWS: usize = 65_536;
const Q24: i64 = 1 << 24;

/// The immutable meanings required before combining local training statistics.
/// Objective/prior identities use action IDs, independently of their wire order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadLearningContractV1 {
    pub encoder_digest: Digest32,
    pub feature_schema_digest: Digest32,
    pub normalization_digest: Digest32,
    pub target_units_digest: Digest32,
    pub objective_digest: Digest32,
    pub prior_digest: Digest32,
    pub generation: Generation,
    pub feature_width: usize,
    pub action_ids: Vec<StableId>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadLearningErrorV1 {
    InvalidContract,
    ContractMismatch,
    InvalidPermutation,
    InvalidRow,
    DuplicateSample,
    Capacity,
    ArithmeticOverflow,
    HeadMismatch,
}

impl fmt::Display for HeadLearningErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for HeadLearningErrorV1 {}

impl HeadLearningContractV1 {
    pub fn digest(&self) -> Result<Digest32, HeadLearningErrorV1> {
        let pins = [
            self.encoder_digest,
            self.feature_schema_digest,
            self.normalization_digest,
            self.target_units_digest,
            self.objective_digest,
            self.prior_digest,
        ];
        if pins.iter().any(|pin| pin.is_zero())
            || !(1..=MAX_WIDTH).contains(&self.feature_width)
            || !(1..=16).contains(&self.action_ids.len())
            || self.action_ids.iter().collect::<BTreeSet<_>>().len() != self.action_ids.len()
        {
            return Err(HeadLearningErrorV1::InvalidContract);
        }
        let mut bytes = b"hepta.head-learning.q24.unit-weight.bias-one.v1\0".to_vec();
        for pin in pins {
            bytes.extend_from_slice(pin.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&(self.feature_width as u64).to_be_bytes());
        bytes.extend_from_slice(&(self.action_ids.len() as u64).to_be_bytes());
        for action in &self.action_ids {
            let raw = action.as_str().as_bytes();
            bytes.extend_from_slice(&(raw.len() as u64).to_be_bytes());
            bytes.extend_from_slice(raw);
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    /// Check the numerical binding; the semantic declarations require their owner.
    pub fn require_head(&self, head: &CellHeadV1) -> Result<(), HeadLearningErrorV1> {
        self.digest()?;
        if self.encoder_digest != head.encoder_digest()
            || self.generation != head.generation()
            || self.feature_width != head.input_width()
            || self.action_ids.len() != head.action_width()
        {
            return Err(HeadLearningErrorV1::HeadMismatch);
        }
        Ok(())
    }
}

/// A provided numerical observation; source authentication is outside this boundary.
pub struct HeadTrainingRowV1 {
    pub sample_id: Digest32,
    pub features_q24: Vec<i64>,
    pub targets_q24: Vec<i64>,
}

/// Exact unregularized integer moments. A solver adds the global prior only once.
/// RHS is action-major; Gram includes the final constant bias coordinate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadStatisticsV1 {
    contract: HeadLearningContractV1,
    samples: BTreeSet<Digest32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
}

impl HeadStatisticsV1 {
    pub fn from_rows(
        contract: HeadLearningContractV1,
        rows: &[HeadTrainingRowV1],
    ) -> Result<Self, HeadLearningErrorV1> {
        contract.digest()?;
        if rows.is_empty() || rows.len() > MAX_ROWS {
            return Err(HeadLearningErrorV1::Capacity);
        }
        let width = contract.feature_width + 1;
        let mut value = Self {
            samples: BTreeSet::new(),
            gram_q48: vec![0; width * width],
            rhs_q48: vec![0; width * contract.action_ids.len()],
            contract,
        };
        for row in rows {
            if row.sample_id.is_zero()
                || row.features_q24.len() + 1 != width
                || row.targets_q24.len() != value.contract.action_ids.len()
                || row
                    .features_q24
                    .iter()
                    .chain(&row.targets_q24)
                    .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
            {
                return Err(HeadLearningErrorV1::InvalidRow);
            }
            if !value.samples.insert(row.sample_id) {
                return Err(HeadLearningErrorV1::DuplicateSample);
            }
            let features: Vec<_> = row.features_q24.iter().copied().chain([Q24]).collect();
            for (i, x) in features.iter().copied().enumerate() {
                for (j, y) in features.iter().copied().enumerate() {
                    value.gram_q48[i * width + j] += i128::from(x) * i128::from(y);
                }
                for (action, target) in row.targets_q24.iter().copied().enumerate() {
                    value.rhs_q48[action * width + i] += i128::from(x) * i128::from(target);
                }
            }
        }
        // Every sum is bounded by 2^16 * (8 * 2^24)^2 = 2^70 < i128::MAX.
        Ok(value)
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.contract
    }

    pub fn sample_count(&self) -> usize {
        self.samples.len()
    }

    pub fn gram_q48(&self) -> &[i128] {
        &self.gram_q48
    }

    pub fn rhs_q48(&self) -> &[i128] {
        &self.rhs_q48
    }

    /// Bind the exact solver input, including sorted sample identities. This is
    /// a numeric dataset identity, not evidence of source permission or utility.
    pub fn snapshot_binding(&self) -> Result<(Digest32, u64), HeadLearningErrorV1> {
        let mut digest = Digest32Builder::default();
        let mut byte_count = 0_u64;
        let mut append = |bytes: &[u8]| {
            digest.update(bytes);
            byte_count += bytes.len() as u64;
        };
        append(b"hepta.head-statistics.q48.v1\0");
        append(self.contract.digest()?.as_array());
        append(&(self.samples.len() as u64).to_be_bytes());
        for sample in &self.samples {
            append(sample.as_array());
        }
        for values in [&self.gram_q48, &self.rhs_q48] {
            append(&(values.len() as u64).to_be_bytes());
            for value in values {
                append(&value.to_be_bytes());
            }
        }
        Ok((digest.finish(), byte_count))
    }

    /// Bind semantic declarations, the complete sample set, and exact moments.
    pub fn digest(&self) -> Result<Digest32, HeadLearningErrorV1> {
        let mut bytes = b"hepta.head-learning.statistics.q48.v1\0".to_vec();
        bytes.extend_from_slice(self.contract.digest()?.as_array());
        bytes.extend_from_slice(&(self.samples.len() as u64).to_be_bytes());
        for sample in &self.samples {
            bytes.extend_from_slice(sample.as_array());
        }
        for word in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&word.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn merge_exact(&self, source: &Self) -> Result<Self, HeadLearningErrorV1> {
        if self.contract != source.contract {
            return Err(HeadLearningErrorV1::ContractMismatch);
        }
        self.merge_permuted(
            source,
            &(0..self.contract.action_ids.len()).collect::<Vec<_>>(),
        )
    }

    /// `source_indices[destination_action]` explicitly declares each source row.
    /// Only action order may change. The caller cannot remap units or feature meaning.
    pub fn merge_permuted(
        &self,
        source: &Self,
        source_indices: &[usize],
    ) -> Result<Self, HeadLearningErrorV1> {
        let mut aligned = source.contract.clone();
        aligned.action_ids.clone_from(&self.contract.action_ids);
        if aligned != self.contract {
            return Err(HeadLearningErrorV1::ContractMismatch);
        }
        if source.contract.action_ids.len() != self.contract.action_ids.len()
            || source_indices.len() != self.contract.action_ids.len()
            || source_indices
                .iter()
                .copied()
                .collect::<BTreeSet<_>>()
                .len()
                != source_indices.len()
            || source_indices
                .iter()
                .enumerate()
                .any(|(destination, index)| {
                    source.contract.action_ids.get(*index)
                        != self.contract.action_ids.get(destination)
                })
        {
            return Err(HeadLearningErrorV1::InvalidPermutation);
        }
        if !self.samples.is_disjoint(&source.samples) {
            return Err(HeadLearningErrorV1::DuplicateSample);
        }
        if self.samples.len() + source.samples.len() > MAX_ROWS {
            return Err(HeadLearningErrorV1::Capacity);
        }
        let mut merged = self.clone();
        merged.samples.extend(&source.samples);
        for (sum, increment) in merged.gram_q48.iter_mut().zip(&source.gram_q48) {
            *sum = sum
                .checked_add(*increment)
                .ok_or(HeadLearningErrorV1::ArithmeticOverflow)?;
        }
        let width = self.contract.feature_width + 1;
        for (destination, action) in source_indices.iter().copied().enumerate() {
            for feature in 0..width {
                let sum = &mut merged.rhs_q48[destination * width + feature];
                *sum = sum
                    .checked_add(source.rhs_q48[action * width + feature])
                    .ok_or(HeadLearningErrorV1::ArithmeticOverflow)?;
            }
        }
        Ok(merged)
    }
}

#[cfg(test)]
#[path = "head_learning_contract_tests.rs"]
mod tests;
