//! Selected-action moments in the existing frozen head-learning contract.
//! Missing outcomes consume event identity and capacity, but never become zeros.
//! No prior, solver, reward authentication or adoption authority is supplied here.

use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadActionTargetV1 {
    Missing,
    Observed { value_q24: i64 },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadSelectedActionRowV1 {
    pub sample_id: Digest32,
    pub selected_action_id: StableId,
    pub features_q24: Vec<i64>,
    pub target: HeadActionTargetV1,
}

/// Observations do not certify adequate coverage, a fitted model or permission.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadActionObservationStatusV1 {
    UnlearnedNoObservedOutcomes,
    ObservationsAvailable,
}

/// Unit-weight unregularized moments, including the final constant bias.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadActionMomentsV1 {
    selected_count: usize,
    observed_count: usize,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    target_energy_q48: i128,
}

impl HeadActionMomentsV1 {
    pub fn selected_count(&self) -> usize {
        self.selected_count
    }

    pub fn observed_count(&self) -> usize {
        self.observed_count
    }

    pub fn gram_q48(&self) -> &[i128] {
        &self.gram_q48
    }

    pub fn rhs_q48(&self) -> &[i128] {
        &self.rhs_q48
    }

    pub fn target_energy_q48(&self) -> i128 {
        self.target_energy_q48
    }

    pub fn observation_status(&self) -> HeadActionObservationStatusV1 {
        if self.observed_count == 0 {
            HeadActionObservationStatusV1::UnlearnedNoObservedOutcomes
        } else {
            HeadActionObservationStatusV1::ObservationsAvailable
        }
    }
}

/// Exact per-action sums. A downstream solver adds the declared prior once.
/// The prior digest checks declaration equality, not actual prior matrix bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MaskedHeadStatisticsV1 {
    contract: HeadLearningContractV1,
    samples: BTreeSet<Digest32>,
    actions: Vec<HeadActionMomentsV1>,
}

impl MaskedHeadStatisticsV1 {
    /// Empty rows form the merge identity; every action then remains unlearned.
    /// Reusing a Missing event ID with an observed target is rejected, not patched.
    pub fn from_rows(
        contract: HeadLearningContractV1,
        rows: &[HeadSelectedActionRowV1],
    ) -> Result<Self, HeadLearningErrorV1> {
        contract.digest()?;
        if rows.len() > MAX_ROWS {
            return Err(HeadLearningErrorV1::Capacity);
        }
        let width = contract.feature_width + 1;
        let mut value = Self {
            samples: BTreeSet::new(),
            actions: vec![
                HeadActionMomentsV1 {
                    selected_count: 0,
                    observed_count: 0,
                    gram_q48: vec![0; width * width],
                    rhs_q48: vec![0; width],
                    target_energy_q48: 0,
                };
                contract.action_ids.len()
            ],
            contract,
        };
        for row in rows {
            let target_out_of_range = match row.target {
                HeadActionTargetV1::Missing => false,
                HeadActionTargetV1::Observed { value_q24 } => {
                    !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&value_q24)
                }
            };
            if row.sample_id.is_zero()
                || row.features_q24.len() != value.contract.feature_width
                || row
                    .features_q24
                    .iter()
                    .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
                || target_out_of_range
            {
                return Err(HeadLearningErrorV1::InvalidRow);
            }
            let index = value
                .contract
                .action_ids
                .iter()
                .position(|action| action == &row.selected_action_id)
                .ok_or(HeadLearningErrorV1::InvalidRow)?;
            if !value.samples.insert(row.sample_id) {
                return Err(HeadLearningErrorV1::DuplicateSample);
            }
            let action = &mut value.actions[index];
            action.selected_count += 1;
            let HeadActionTargetV1::Observed { value_q24 } = row.target else {
                continue;
            };
            action.observed_count += 1;
            action.target_energy_q48 += i128::from(value_q24).pow(2);
            let features: Vec<_> = row.features_q24.iter().copied().chain([Q24]).collect();
            for (i, x) in features.iter().copied().enumerate() {
                action.rhs_q48[i] += i128::from(x) * i128::from(value_q24);
                for (j, y) in features.iter().copied().enumerate() {
                    action.gram_q48[i * width + j] += i128::from(x) * i128::from(y);
                }
            }
        }
        // At most 2^16 terms of magnitude (8 * 2^24)^2: each sum <= 2^70.
        Ok(value)
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.contract
    }

    /// Counts all distinct selected events, including Missing outcomes.
    pub fn sample_count(&self) -> usize {
        self.samples.len()
    }

    /// None means an unknown action ID; known but unobserved actions return moments.
    pub fn action(&self, action_id: &StableId) -> Option<&HeadActionMomentsV1> {
        self.contract
            .action_ids
            .iter()
            .position(|id| id == action_id)
            .map(|index| &self.actions[index])
    }

    pub fn merge_exact(&self, source: &Self) -> Result<Self, HeadLearningErrorV1> {
        if self.contract != source.contract {
            return Err(HeadLearningErrorV1::ContractMismatch);
        }
        self.merge_permuted(source, &(0..self.actions.len()).collect::<Vec<_>>())
    }

    /// source_indices[destination_action] aligns every count, Gram, RHS and energy.
    /// Only action order may change; feature meaning, units and prior stay fixed.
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
        if source.actions.len() != self.actions.len()
            || source_indices.len() != self.actions.len()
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
        for (destination, index) in source_indices.iter().copied().enumerate() {
            let result = &mut merged.actions[destination];
            let increment = &source.actions[index];
            result.selected_count += increment.selected_count;
            result.observed_count += increment.observed_count;
            for (sum, value) in result
                .gram_q48
                .iter_mut()
                .zip(&increment.gram_q48)
                .chain(result.rhs_q48.iter_mut().zip(&increment.rhs_q48))
                .chain(std::iter::once((
                    &mut result.target_energy_q48,
                    &increment.target_energy_q48,
                )))
            {
                *sum = sum
                    .checked_add(*value)
                    .ok_or(HeadLearningErrorV1::ArithmeticOverflow)?;
            }
        }
        Ok(merged)
    }
}

#[cfg(test)]
#[path = "head_masked_statistics_tests.rs"]
mod tests;
