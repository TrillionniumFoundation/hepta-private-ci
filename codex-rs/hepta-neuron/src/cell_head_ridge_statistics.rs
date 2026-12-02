//! Conditional SUM-ridge research over one fixed Q24 feature space.
//! Integer data moments merge exactly; the parent prior is added only at fit.
//! IDs assert provenance, not consent, independent users, adoption or rewards.

use super::CellHeadFitReceiptV1;
use super::CellHeadFitSampleV1;
use super::CellHeadFitV1;
use super::CellHeadRidgeError;
use super::CellHeadRidgePlanV1;
use super::validate_plan;
use super::validate_samples;
use crate::CellHeadArtifactV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;
use crate::cell_head_ridge_solver;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "cell_head_ridge_certificate.rs"]
mod certificate;
pub use certificate::CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1;
pub use certificate::CellHeadRidgeCertificateV1;
pub use certificate::CellHeadRidgeGapUpperBoundV1;

pub const CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1: &str =
    "cell-head-affine-ridge-statistics-i128-f64-q24-v1";
const Q: i128 = 1 << 24;
const MAX_ROWS: usize = 256;

#[derive(Clone, Debug, Eq, PartialEq)]
struct RowIdentity {
    row_id: Digest32,
    input_digest: Digest32,
    content_digest: Digest32,
}

/// Bounded, unit-weight data statistics for the exact same immutable parent.
///
/// Includes affine bias in Q48 Gram/RHS, never a prior or fitted parameters.
/// No serialization, arbitrary weights, forgetting, anchors or source admission
/// is supplied. Construction and merge work happen before, and outside, fit's
/// timing/solver budget. Up to 256 rows and 64 non-bias features are admitted.
/// Private fields keep matrix values and row commitments inseparable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadRidgeStatisticsV1 {
    parent: CellHeadV1,
    rows: Vec<RowIdentity>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
}

impl CellHeadRidgeStatisticsV1 {
    /// Validate every borrowed row before allocating matrices or cloning data.
    pub fn from_samples(
        parent: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<Self, CellHeadRidgeError> {
        if parent.input_width() > 64 {
            return Err(CellHeadRidgeError::Plan);
        }
        validate_samples(parent, samples)?;
        let p = parent.input_width() + 1;
        let k = parent.action_width() + 1;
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
            let targets: Vec<u8> = sample
                .targets_q24
                .iter()
                .flat_map(|value| value.to_be_bytes())
                .collect();
            rows.push(RowIdentity {
                row_id: sample.row_id,
                input_digest: sample.features.input_digest(),
                content_digest: Digest32::of_parts(&[
                    CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1.as_bytes(),
                    sample.row_id.as_array(),
                    sample.source_digest.as_array(),
                    sample.features.input_digest().as_array(),
                    sample.features.feature_digest().as_array(),
                    &(sample.targets_q24.len() as u64).to_be_bytes(),
                    &targets,
                ]),
            });
        }
        rows.sort_by_key(|row| row.row_id.into_array());
        Ok(Self {
            parent: parent.clone(),
            rows,
            gram_q48,
            rhs_q48,
        })
    }

    /// Merge only disjoint event IDs from the same parent and feature ABI.
    /// Rejected binding, row budget, duplicates or arithmetic leave self intact.
    /// Equal inputs with distinct row IDs remain valid observations.
    pub fn merge(&mut self, other: &Self) -> Result<(), CellHeadRidgeError> {
        if self.parent != other.parent {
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
            .zip(&other.gram_q48)
            .map(|(a, b)| a.checked_add(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let rhs = self
            .rhs_q48
            .iter()
            .zip(&other.rhs_q48)
            .map(|(a, b)| a.checked_add(*b).ok_or(CellHeadRidgeError::Numerical))
            .collect::<Result<Vec<_>, _>>()?;
        let mut rows = self.rows.clone();
        rows.extend_from_slice(&other.rows);
        rows.sort_by_key(|row| row.row_id.into_array());
        self.gram_q48 = gram;
        self.rhs_q48 = rhs;
        self.rows = rows;
        Ok(())
    }

    /// Canonical content identity, independent of row, shard or merge order.
    /// A matching hash proves content identity, not truth of source assertions.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(
            40 + self.rows.len() * 96 + 16 * (self.gram_q48.len() + self.rhs_q48.len()),
        );
        bytes.extend_from_slice(self.parent.head_digest().as_array());
        bytes.extend_from_slice(&(self.rows.len() as u64).to_be_bytes());
        for row in &self.rows {
            bytes.extend_from_slice(row.row_id.as_array());
            bytes.extend_from_slice(row.input_digest.as_array());
            bytes.extend_from_slice(row.content_digest.as_array());
        }
        for value in self.gram_q48.iter().chain(&self.rhs_q48) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_parts(&[CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1.as_bytes(), &bytes])
    }

    /// Reuse the qualified FP64 solver and Q24 artifact format under a distinct
    /// fitting profile. Integer moments are converted once, then lambda and the
    /// parent are added once. FP64 and final rounding remain numerical steps;
    /// equality with the older per-row FP64 profile is not promised at half ties.
    /// Receipt timing and multiply-add budget cover this fit only, not previously
    /// performed integer accumulation/merges. Every result has DENY_ALL authority.
    pub fn fit(
        &self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
    ) -> Result<CellHeadFitV1, CellHeadRidgeError> {
        let started = Instant::now();
        if parent != &self.parent {
            return Err(CellHeadRidgeError::Binding);
        }
        validate_plan(parent, plan)?;
        let d = parent.input_width();
        let p = d + 1;
        let k = parent.action_width() + 1;
        let pu = p as u64;
        let ku = k as u64;
        let payload = 8 * (2 * pu * pu + 2 * ku * pu + 4 * pu);
        let terms = ku * pu + (pu * pu * pu - pu) / 6 + (pu + ku) * pu * (2 * pu - 1);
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
        let solution = cell_head_ridge_solver::solve(gram, rhs, p, k)?;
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
        let plan_digest = Digest32::of_parts(&[
            CELL_HEAD_RIDGE_STATISTICS_PROFILE_V1.as_bytes(),
            &plan.ridge.to_bits().to_be_bytes(),
            &plan.maximum_parameter_delta_q24.to_be_bytes(),
            &plan.maximum_solver_payload_bytes.to_be_bytes(),
            &plan.maximum_solver_multiply_adds.to_be_bytes(),
        ]);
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
        Ok(CellHeadFitV1 {
            artifact,
            receipt,
            training_ids: self.rows.iter().map(|row| row.row_id).collect(),
            training_inputs: self.rows.iter().map(|row| row.input_digest).collect(),
        })
    }
}

#[cfg(test)]
#[path = "cell_head_ridge_statistics_tests.rs"]
mod tests;
