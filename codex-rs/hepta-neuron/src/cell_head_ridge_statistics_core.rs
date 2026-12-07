//! Private bounded data algebra for explicit statistics objectives.

use super::super::CellHeadFitReceiptV1;
use super::super::CellHeadFitSampleV1;
use super::super::CellHeadFitV1;
use super::super::CellHeadRidgeError;
use super::super::CellHeadRidgePlanV1;
use super::super::TargetChannels;
use super::super::validate_plan;
use super::super::validate_samples_for_targets;
use super::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
use super::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
use super::CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1;
use super::MAX_ROWS;
use super::Q;
use super::RowIdentity;
use super::interval::CellHeadRidgeQualificationV1;
use super::interval::FitSolver;
use super::interval::{self};
use crate::CellHeadArtifactV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_head_ridge_solver;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum StatisticsObjective {
    ActionAndValue,
    ActionOnlyOneHot { context_digest: Digest32 },
    SourceSetOneHot { context_digest: Digest32 },
}

impl StatisticsObjective {
    pub(super) fn channels(self) -> TargetChannels {
        match self {
            Self::ActionAndValue => TargetChannels::ActionAndValue,
            Self::ActionOnlyOneHot { .. } | Self::SourceSetOneHot { .. } => {
                TargetChannels::ActionOnlyOneHot
            }
        }
    }
    fn profile(self) -> &'static str {
        match self {
            Self::ActionAndValue => CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1,
            Self::ActionOnlyOneHot { .. } => CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1,
            Self::SourceSetOneHot { .. } => CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1,
        }
    }
}

pub(super) struct MomentData {
    pub rows: Vec<RowIdentity>,
    pub gram_q48: Vec<i128>,
    pub rhs_q48: Vec<i128>,
}

impl RowIdentity {
    pub(super) fn from_sample(sample: &CellHeadFitSampleV1, profile: &str) -> Self {
        let targets: Vec<u8> = sample
            .targets_q24
            .iter()
            .flat_map(|value| value.to_be_bytes())
            .collect();
        Self {
            row_id: sample.row_id,
            input_digest: sample.features.input_digest(),
            content_digest: Digest32::of_parts(&[
                profile.as_bytes(),
                sample.row_id.as_array(),
                sample.source_digest.as_array(),
                sample.features.input_digest().as_array(),
                sample.features.feature_digest().as_array(),
                &(sample.targets_q24.len() as u64).to_be_bytes(),
                &targets,
            ]),
        }
    }
}

#[derive(Clone, Copy)]
pub(super) struct MomentView<'a> {
    pub parent: &'a CellHeadV1,
    pub rows: &'a [RowIdentity],
    pub gram_q48: &'a [i128],
    pub rhs_q48: &'a [i128],
    pub objective: StatisticsObjective,
}

pub(super) fn accumulate(
    parent: &CellHeadV1,
    samples: &[CellHeadFitSampleV1],
    objective: StatisticsObjective,
) -> Result<MomentData, CellHeadRidgeError> {
    if parent.input_width() > 64 {
        return Err(CellHeadRidgeError::Plan);
    }
    validate_samples_for_targets(parent, samples, objective.channels())?;
    let p = parent.input_width() + 1;
    let k = objective.channels().count(parent.action_width());
    let mut gram_q48 = vec![0_i128; p * p];
    let mut rhs_q48 = vec![0_i128; k * p];
    let mut rows = Vec::with_capacity(samples.len());
    for sample in samples {
        let z: Vec<i128> = sample
            .features
            .feature_vector_q24()
            .iter()
            .copied()
            .map(i128::from)
            .chain(std::iter::once(Q))
            .collect();
        // Each sum has at most 256 terms of magnitude (8 * 2^24)^2,
        // hence magnitude <= 2^62, well inside signed i128.
        for i in 0..p {
            for j in 0..p {
                gram_q48[i * p + j] += z[i] * z[j];
            }
        }
        for (row, target) in sample.targets_q24.iter().copied().enumerate() {
            for j in 0..p {
                rhs_q48[row * p + j] += i128::from(target) * z[j];
            }
        }
        rows.push(RowIdentity::from_sample(sample, objective.profile()));
    }
    rows.sort_by_key(|row| row.row_id.into_array());
    Ok(MomentData {
        rows,
        gram_q48,
        rhs_q48,
    })
}

impl MomentView<'_> {
    pub(super) fn subtract(
        self,
        contribution: Self,
    ) -> Result<Option<MomentData>, CellHeadRidgeError> {
        if self.parent != contribution.parent || self.objective != contribution.objective {
            return Err(CellHeadRidgeError::Binding);
        }
        // An event ID alone cannot authorize subtraction of different labels,
        // input, features or source assertions. All commitments must match.
        if contribution.rows.is_empty()
            || contribution
                .rows
                .windows(2)
                .any(|pair| pair[0].row_id.into_array() >= pair[1].row_id.into_array())
            || contribution.rows.iter().any(|row| {
                !self
                    .rows
                    .binary_search_by_key(&row.row_id.into_array(), |old| old.row_id.into_array())
                    .is_ok_and(|index| self.rows[index] == *row)
            })
        {
            return Err(CellHeadRidgeError::Samples);
        }
        if self.rows.len() == contribution.rows.len() {
            if self.gram_q48 != contribution.gram_q48 || self.rhs_q48 != contribution.rhs_q48 {
                return Err(CellHeadRidgeError::Numerical);
            }
            return Ok(None);
        }
        let gram_q48 = self
            .gram_q48
            .iter()
            .zip(contribution.gram_q48)
            .map(|(a, b)| a.checked_sub(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let rhs_q48 = self
            .rhs_q48
            .iter()
            .zip(contribution.rhs_q48)
            .map(|(a, b)| a.checked_sub(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let rows = self
            .rows
            .iter()
            .filter(|row| {
                contribution
                    .rows
                    .binary_search_by_key(&row.row_id.into_array(), |old| old.row_id.into_array())
                    .is_err()
            })
            .cloned()
            .collect();
        Ok(Some(MomentData {
            rows,
            gram_q48,
            rhs_q48,
        }))
    }

    pub(super) fn merge(self, other: Self) -> Result<MomentData, CellHeadRidgeError> {
        if self.parent != other.parent || self.objective != other.objective {
            return Err(CellHeadRidgeError::Binding);
        }
        if self.rows.len() + other.rows.len() > MAX_ROWS
            || other.rows.iter().any(|row| {
                self.rows
                    .binary_search_by_key(&row.row_id.into_array(), |old| old.row_id.into_array())
                    .is_ok()
            })
        {
            return Err(CellHeadRidgeError::Samples);
        }
        let gram = self
            .gram_q48
            .iter()
            .zip(other.gram_q48)
            .map(|(a, b)| a.checked_add(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let rhs = self
            .rhs_q48
            .iter()
            .zip(other.rhs_q48)
            .map(|(a, b)| a.checked_add(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let mut rows = self.rows.to_vec();
        rows.extend_from_slice(other.rows);
        rows.sort_by_key(|row| row.row_id.into_array());
        Ok(MomentData {
            rows,
            gram_q48: gram,
            rhs_q48: rhs,
        })
    }

    pub(super) fn digest(self) -> Digest32 {
        let mut bytes = Vec::with_capacity(
            40 + self.rows.len() * 96 + 16 * (self.gram_q48.len() + self.rhs_q48.len()),
        );
        bytes.extend_from_slice(self.parent.head_digest().as_array());
        bytes.extend_from_slice(&(self.rows.len() as u64).to_be_bytes());
        for row in self.rows {
            bytes.extend_from_slice(row.row_id.as_array());
            bytes.extend_from_slice(row.input_digest.as_array());
            bytes.extend_from_slice(row.content_digest.as_array());
        }
        for value in self.gram_q48.iter().chain(self.rhs_q48) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        match self.objective {
            StatisticsObjective::ActionAndValue => {
                Digest32::of_parts(&[self.objective.profile().as_bytes(), &bytes])
            }
            StatisticsObjective::ActionOnlyOneHot { context_digest }
            | StatisticsObjective::SourceSetOneHot { context_digest } => Digest32::of_parts(&[
                self.objective.profile().as_bytes(),
                context_digest.as_array(),
                &bytes,
            ]),
        }
    }

    pub(super) fn fit(
        self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
        started: Instant,
    ) -> Result<CellHeadFitV1, CellHeadRidgeError> {
        self.fit_using(parent, plan, started, FitSolver::Original)
            .map(|(fit, _)| fit)
    }

    pub(super) fn fit_using(
        self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
        started: Instant,
        solver: FitSolver,
    ) -> Result<(CellHeadFitV1, CellHeadRidgeQualificationV1), CellHeadRidgeError> {
        if parent != self.parent {
            return Err(CellHeadRidgeError::Binding);
        }
        validate_plan(parent, plan)?;
        let d = parent.input_width();
        let p = d + 1;
        let k = self.objective.channels().count(parent.action_width());
        let pu = p as u64;
        let ku = k as u64;
        let payload = 8 * (2 * pu * pu + 2 * ku * pu + 4 * pu);
        let terms = ku * pu + (pu * pu * pu - pu) / 6 + (pu + ku) * pu * (2 * pu - 1);
        let (payload, terms) = match solver {
            FitSolver::Original => (payload, terms),
            FitSolver::Interval => interval::budget(pu, ku, terms),
        };
        if payload > plan.maximum_solver_payload_bytes || terms > plan.maximum_solver_multiply_adds
        {
            return Err(CellHeadRidgeError::Budget);
        }
        let mut gram: Vec<f64> = self
            .gram_q48
            .iter()
            .map(|v| *v as f64 / (Q * Q) as f64)
            .collect();
        let mut rhs: Vec<f64> = self
            .rhs_q48
            .iter()
            .map(|v| *v as f64 / (Q * Q) as f64)
            .collect();
        for j in 0..p {
            gram[j * p + j] += plan.ridge;
        }
        for row in 0..k {
            for j in 0..p {
                let prior = if j == d {
                    parent.bias_q24()[row]
                } else {
                    parent.weights_q24()[row * d + j]
                };
                rhs[row * p + j] += plan.ridge * (prior as f64 / Q as f64);
            }
        }
        let solver_started = Instant::now();
        let (solution, qualification) = match solver {
            FitSolver::Original => (
                cell_head_ridge_solver::solve(gram, rhs, p, k)?,
                CellHeadRidgeQualificationV1::OriginalSolverFallback,
            ),
            FitSolver::Interval => interval::solve(self, plan.ridge, gram, rhs)?,
        };
        let solver_elapsed_nanos = solver_started.elapsed().as_nanos();
        let freeze_started = Instant::now();
        let mut weights = parent.weights_q24().to_vec();
        let mut bias = parent.bias_q24().to_vec();
        let mut maximum_parameter_delta_q24 = 0;
        for row in 0..k {
            for j in 0..p {
                let frozen = (solution.coefficients[row * p + j] * Q as f64).round();
                if !frozen.is_finite() || frozen.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                    return Err(CellHeadRidgeError::Parameter);
                }
                let value = if j == d {
                    &mut bias[row]
                } else {
                    &mut weights[row * d + j]
                };
                let delta = (frozen as i64 - *value).abs();
                if delta > plan.maximum_parameter_delta_q24 {
                    return Err(CellHeadRidgeError::Delta);
                }
                maximum_parameter_delta_q24 = maximum_parameter_delta_q24.max(delta);
                *value = frozen as i64;
            }
        }
        let generation = parent
            .generation()
            .next()
            .map_err(|_| CellHeadRidgeError::Generation)?;
        let digest = canonical_cell_head_digest_v1(
            parent.cell_id(),
            generation,
            parent.encoder_digest(),
            d,
            parent.action_width(),
            &weights,
            &bias,
            parent.abstain_threshold_q24(),
        );
        let head = CellHeadV1::new(
            parent.cell_id().clone(),
            generation,
            parent.encoder_digest(),
            digest,
            d,
            parent.action_width(),
            weights,
            bias,
            parent.abstain_threshold_q24(),
        )
        .map_err(CellHeadRidgeError::Head)?;
        let artifact = CellHeadArtifactV1::from_head(head);
        let freeze_elapsed_nanos = freeze_started.elapsed().as_nanos();
        let training_digest = self.digest();
        let plan_digest = match self.objective {
            StatisticsObjective::ActionAndValue => Digest32::of_parts(&[
                self.objective.profile().as_bytes(),
                &plan.ridge.to_bits().to_be_bytes(),
                &plan.maximum_parameter_delta_q24.to_be_bytes(),
                &plan.maximum_solver_payload_bytes.to_be_bytes(),
                &plan.maximum_solver_multiply_adds.to_be_bytes(),
            ]),
            StatisticsObjective::ActionOnlyOneHot { context_digest }
            | StatisticsObjective::SourceSetOneHot { context_digest } => Digest32::of_parts(&[
                self.objective.profile().as_bytes(),
                context_digest.as_array(),
                &plan.ridge.to_bits().to_be_bytes(),
                &plan.maximum_parameter_delta_q24.to_be_bytes(),
                &plan.maximum_solver_payload_bytes.to_be_bytes(),
                &plan.maximum_solver_multiply_adds.to_be_bytes(),
            ]),
        };
        let plan_digest = match solver {
            FitSolver::Original => plan_digest,
            FitSolver::Interval => Digest32::of_parts(&[
                interval::CELL_HEAD_RIDGE_INTERVAL_STATISTICS_PROFILE_V1.as_bytes(),
                plan_digest.as_array(),
            ]),
        };
        let receipt = CellHeadFitReceiptV1 {
            parent_head_digest: parent.head_digest(),
            candidate_head_digest: digest,
            training_digest,
            plan_digest,
            training_rows: self.rows.len(),
            solver_payload_bytes_bound: payload,
            solver_multiply_adds: terms,
            condition_estimate: solution.condition_estimate,
            maximum_relative_residual: solution.maximum_relative_residual,
            maximum_parameter_delta_q24,
            fit_elapsed_nanos: started.elapsed().as_nanos(),
            solver_elapsed_nanos,
            freeze_elapsed_nanos,
            authority: AuthorityPosture::DENY_ALL,
        };
        Ok((
            CellHeadFitV1 {
                artifact,
                receipt,
                training_ids: self.rows.iter().map(|row| row.row_id).collect(),
                training_inputs: self.rows.iter().map(|row| row.input_digest).collect(),
            },
            qualification,
        ))
    }
}
