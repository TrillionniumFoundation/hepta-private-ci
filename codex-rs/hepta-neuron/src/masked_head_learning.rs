//! Selected-action, fixed-feature mean regression (eta = 0).
//! Rows are numerical inputs, not authenticated owner observations. One row
//! updates only its observed action; missing counterfactuals are never filled.

use std::collections::BTreeMap;
use std::fmt;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::CellHeadError;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::MAX_CELL_HEAD_Q24_V1;

#[path = "masked_head_ridge.rs"]
mod ridge;
pub use ridge::MaskedHeadActionFitV1;
pub use ridge::MaskedHeadParameterErrorMethodV1;
pub use ridge::MaskedHeadRidgeConfigV1;
pub use ridge::MaskedHeadRidgeFitV1;
pub use ridge::solve_masked_head_ridge_v1;

const MAX_ROWS: usize = 65_536;
const Q24: i64 = 1 << 24;

/// Exactly one observed action. Source, policy and target-credit authentication
/// remain with the dataset owner, beyond this numerical contract.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MaskedHeadTrainingRowV1 {
    pub sample_id: Digest32,
    pub action_id: StableId,
    pub features_q24: Vec<i64>,
    pub target_q24: i64,
}

/// Exact unit-weight moments, action-major, with the final Q24(1) bias.
/// Each action has its own Gram. Private construction preserves positive
/// semidefiniteness; no caller-supplied Gram matrix is admitted.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MaskedHeadStatisticsV1 {
    contract: HeadLearningContractV1,
    rows: BTreeMap<Digest32, Digest32>,
    counts: Vec<u32>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    target_square_q48: Vec<i128>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MaskedHeadLearningErrorV1 {
    Contract(HeadLearningErrorV1),
    Head(CellHeadError),
    InvalidRow,
    DuplicateSample,
    Capacity,
    Arithmetic,
    InvalidPrior,
    InvalidConfig,
    Numerical,
    ParameterRange,
    ResidualBound,
    GenerationOverflow,
}
impl fmt::Display for MaskedHeadLearningErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for MaskedHeadLearningErrorV1 {}

impl MaskedHeadStatisticsV1 {
    pub fn from_rows(contract: HeadLearningContractV1, rows: &[MaskedHeadTrainingRowV1])
        -> Result<Self, MaskedHeadLearningErrorV1>
    {
        contract.digest().map_err(MaskedHeadLearningErrorV1::Contract)?;
        if rows.is_empty() || rows.len() > MAX_ROWS { return Err(MaskedHeadLearningErrorV1::Capacity); }
        let width = contract.feature_width + 1;
        let actions = contract.action_ids.len();
        let mut value = Self {
            contract, rows: BTreeMap::new(), counts: vec![0; actions],
            gram_q48: vec![0; actions * width * width], rhs_q48: vec![0; actions * width],
            target_square_q48: vec![0; actions],
        };
        for row in rows {
            let action = value.contract.action_ids.iter().position(|id| id == &row.action_id)
                .ok_or(MaskedHeadLearningErrorV1::InvalidRow)?;
            if row.sample_id.is_zero() || row.features_q24.len() != value.contract.feature_width
                || row.features_q24.iter().chain(std::iter::once(&row.target_q24))
                    .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
            { return Err(MaskedHeadLearningErrorV1::InvalidRow); }
            let mut bytes = b"hepta.masked-head.row.q24.v1".to_vec();
            bytes.extend_from_slice(row.sample_id.as_array());
            bytes.extend_from_slice(&(row.action_id.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(row.action_id.as_str().as_bytes());
            bytes.extend_from_slice(&(row.features_q24.len() as u64).to_be_bytes());
            for x in row.features_q24.iter().chain(std::iter::once(&row.target_q24)) {
                bytes.extend_from_slice(&x.to_be_bytes());
            }
            if value.rows.insert(row.sample_id, Digest32::of_bytes(&bytes)).is_some() {
                return Err(MaskedHeadLearningErrorV1::DuplicateSample);
            }
            value.counts[action] = value.counts[action].checked_add(1)
                .ok_or(MaskedHeadLearningErrorV1::Arithmetic)?;
            let features: Vec<_> = row.features_q24.iter().copied().chain([Q24]).collect();
            for (i, x) in features.iter().copied().enumerate() {
                for (j, y) in features.iter().copied().enumerate() {
                    add_product(&mut value.gram_q48[(action * width + i) * width + j], i128::from(x), i128::from(y))?;
                }
                add_product(&mut value.rhs_q48[action * width + i], i128::from(x), i128::from(row.target_q24))?;
            }
            add_product(&mut value.target_square_q48[action], i128::from(row.target_q24), i128::from(row.target_q24))?;
        }
        Ok(value)
    }

    pub fn contract(&self) -> &HeadLearningContractV1 { &self.contract }
    pub fn sample_count(&self) -> usize { self.rows.len() }
    pub fn action_sample_counts(&self) -> &[u32] { &self.counts }
    pub fn gram_q48(&self) -> &[i128] { &self.gram_q48 }
    pub fn rhs_q48(&self) -> &[i128] { &self.rhs_q48 }
    pub fn target_square_q48(&self) -> &[i128] { &self.target_square_q48 }

    /// Row-order-independent data binding, not an owner signature.
    pub fn digest(&self) -> Result<Digest32, MaskedHeadLearningErrorV1> {
        let contract = self.contract.digest().map_err(MaskedHeadLearningErrorV1::Contract)?;
        let mut bytes = b"hepta.masked-head.statistics.q48.v1".to_vec();
        bytes.extend_from_slice(contract.as_array());
        bytes.extend_from_slice(&(self.rows.len() as u64).to_be_bytes());
        for (id, row) in &self.rows {
            bytes.extend_from_slice(id.as_array());
            bytes.extend_from_slice(row.as_array());
        }
        for count in &self.counts { bytes.extend_from_slice(&count.to_be_bytes()); }
        for x in self.gram_q48.iter().chain(&self.rhs_q48).chain(&self.target_square_q48) {
            bytes.extend_from_slice(&x.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    /// Add disjoint observations only; the prior is added by the solver once.
    pub fn merge_exact(&self, source: &Self) -> Result<Self, MaskedHeadLearningErrorV1> {
        if self.contract != source.contract {
            return Err(MaskedHeadLearningErrorV1::Contract(HeadLearningErrorV1::ContractMismatch));
        }
        if self.rows.keys().any(|id| source.rows.contains_key(id)) {
            return Err(MaskedHeadLearningErrorV1::DuplicateSample);
        }
        if self.rows.len().checked_add(source.rows.len()).is_none_or(|n| n > MAX_ROWS) {
            return Err(MaskedHeadLearningErrorV1::Capacity);
        }
        let mut merged = self.clone();
        merged.rows.extend(source.rows.iter().map(|(id, row)| (*id, *row)));
        for (sum, x) in merged.counts.iter_mut().zip(&source.counts) {
            *sum = sum.checked_add(*x).ok_or(MaskedHeadLearningErrorV1::Arithmetic)?;
        }
        for (sum, x) in merged.gram_q48.iter_mut().chain(&mut merged.rhs_q48)
            .chain(&mut merged.target_square_q48)
            .zip(source.gram_q48.iter().chain(&source.rhs_q48).chain(&source.target_square_q48))
        {
            *sum = sum.checked_add(*x).ok_or(MaskedHeadLearningErrorV1::Arithmetic)?;
        }
        Ok(merged)
    }
}

fn add_product(sum: &mut i128, left: i128, right: i128) -> Result<(), MaskedHeadLearningErrorV1> {
    *sum = left.checked_mul(right).and_then(|product| sum.checked_add(product))
        .ok_or(MaskedHeadLearningErrorV1::Arithmetic)?;
    Ok(())
}

#[cfg(test)]
#[path = "masked_head_learning_tests.rs"]
mod tests;
