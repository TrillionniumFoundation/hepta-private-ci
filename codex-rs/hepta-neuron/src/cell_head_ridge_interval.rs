//! Opt-in interval qualification of rounded FP64 statistics fits.
//! This profile changes numerical qualification, never model/source authority.

use super::super::CellHeadEvaluationV1;
use super::super::CellHeadFitReceiptV1;
use super::super::CellHeadFitSampleV1;
use super::super::CellHeadFitV1;
use super::super::CellHeadRidgeError;
use super::super::CellHeadRidgePlanV1;
use super::CellHeadRidgeStatisticsV1;
use super::core::MomentView;
use crate::CellHeadArtifactV1;
use crate::CellHeadV1;
use crate::cell_head_ridge_solver::RidgeSolution;
use crate::cell_head_ridge_solver::{self};
use std::time::Instant;

#[path = "cell_head_ridge_interval_bounds.rs"]
mod bounds;

pub const CELL_HEAD_RIDGE_INTERVAL_STATISTICS_PROFILE_V1: &str =
    "cell-head-affine-ridge-statistics-interval-f64-q24-v1";

/// Numerical evidence for this attempt only. Neither variant grants authority.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CellHeadRidgeQualificationV1 {
    /// Bounds concern the actual rounded, normalized matrix and RHS, before Q24
    /// freezing. They do not certify the exact unrounded data objective.
    IntervalCertified {
        condition_upper: f64,
        maximum_relative_residual_upper: f64,
    },
    /// The interval attempt was inconclusive; the original full inverse-column,
    /// inverse-residual and RHS-residual diagnostics accepted the fallback.
    OriginalSolverFallback,
}

#[derive(Clone, Copy, Debug)]
pub struct CellHeadRidgeIntervalFitReceiptV1<'a> {
    pub profile: &'static str,
    pub qualification: CellHeadRidgeQualificationV1,
    pub fit: &'a CellHeadFitReceiptV1,
}

/// No conversion to the original fitting profile is exposed.
#[derive(Clone, Debug)]
pub struct CellHeadRidgeIntervalFitV1 {
    inner: CellHeadFitV1,
    qualification: CellHeadRidgeQualificationV1,
}

impl CellHeadRidgeIntervalFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.inner.artifact()
    }

    pub fn receipt(&self) -> CellHeadRidgeIntervalFitReceiptV1<'_> {
        CellHeadRidgeIntervalFitReceiptV1 {
            profile: CELL_HEAD_RIDGE_INTERVAL_STATISTICS_PROFILE_V1,
            qualification: self.qualification,
            fit: self.inner.receipt(),
        }
    }

    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.inner.evaluate_holdout(head, samples)
    }
}

impl CellHeadRidgeStatisticsV1 {
    /// Fit the same unit-weight private moments with an explicit new profile.
    /// The certificate uses their positive-semidefinite Gram provenance. This
    /// entry accepts no external Gram, weighted objective or serialized state.
    ///
    /// Admission charges both the attempted solve and worst-case original
    /// fallback before allocating FP64 matrices. Payload excludes previously
    /// stored integer moments, artifacts, allocator metadata and process RSS.
    /// Work bounds include outward arithmetic, not total FLOPs or wall time.
    /// Construction/merge/encoding/evaluation remain outside the solver budget.
    pub fn fit_interval(
        &self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
    ) -> Result<CellHeadRidgeIntervalFitV1, CellHeadRidgeError> {
        let (inner, qualification) =
            self.moments()
                .fit_using(parent, plan, Instant::now(), FitSolver::Interval)?;
        Ok(CellHeadRidgeIntervalFitV1 {
            inner,
            qualification,
        })
    }
}

#[derive(Clone, Copy)]
pub(super) enum FitSolver {
    Original,
    Interval,
}

/// p<=65, k<=17 are established by the private MomentView constructors.
/// The slack covers cloned input matrices, proposal/factor/solutions and the
/// later original fallback; the proposal's allocations end before fallback.
pub(super) fn budget(p: u64, k: u64, original_terms: u64) -> (u64, u64) {
    (
        8 * (4 * p * p + 4 * k * p + 8 * p + 8 * k + 16),
        2 * original_terms + 16 * p * p * (k + 1) + 8 * p * (k + 1) + 32,
    )
}

pub(super) fn solve(
    moments: MomentView<'_>,
    ridge: f64,
    gram: Vec<f64>,
    rhs: Vec<f64>,
) -> Result<(RidgeSolution, CellHeadRidgeQualificationV1), CellHeadRidgeError> {
    let width = moments.parent.input_width() + 1;
    let rows = moments
        .objective
        .channels()
        .count(moments.parent.action_width());
    if let Ok(Proposal {
        gram: a,
        rhs: h,
        coefficients,
        scale,
    }) = proposal(gram.clone(), rhs.clone(), width, rows)
        && let Some((condition_upper, maximum_relative_residual_upper)) =
            bounds::certify(moments, ridge, scale, &a, &h, &coefficients)
    {
        return Ok((
            RidgeSolution {
                coefficients,
                condition_estimate: condition_upper,
                maximum_relative_residual: maximum_relative_residual_upper,
            },
            CellHeadRidgeQualificationV1::IntervalCertified {
                condition_upper,
                maximum_relative_residual_upper,
            },
        ));
    }
    Ok((
        cell_head_ridge_solver::solve(gram, rhs, width, rows)?,
        CellHeadRidgeQualificationV1::OriginalSolverFallback,
    ))
}

struct Proposal {
    gram: Vec<f64>,
    rhs: Vec<f64>,
    coefficients: Vec<f64>,
    scale: f64,
}

/// Match the original normalization, factor and triangular arithmetic. The
/// certificate replaces the original inverse-column diagnostic on this path.
fn proposal(
    mut gram: Vec<f64>,
    mut rhs: Vec<f64>,
    width: usize,
    rows: usize,
) -> Result<Proposal, CellHeadRidgeError> {
    let scale = (0..width)
        .map(|i| gram[i * width + i])
        .fold(/*init*/ 0.0, f64::max);
    if !scale.is_finite() || scale <= 0.0 {
        return Err(CellHeadRidgeError::Numerical);
    }
    for value in gram.iter_mut().chain(&mut rhs) {
        *value /= scale;
    }
    let mut factor = vec![0.0; width * width];
    for i in 0..width {
        for j in 0..=i {
            let inner: f64 = (0..j)
                .map(|k| factor[i * width + k] * factor[j * width + k])
                .sum();
            let remainder = gram[i * width + j] - inner;
            if !remainder.is_finite() || (i == j && remainder <= 0.0) {
                return Err(CellHeadRidgeError::Numerical);
            }
            factor[i * width + j] = if i == j {
                remainder.sqrt()
            } else {
                remainder / factor[j * width + j]
            };
        }
    }
    let mut coefficients = Vec::with_capacity(rows * width);
    for expected in rhs.chunks_exact(width) {
        let mut solution = expected.to_vec();
        for i in 0..width {
            let inner: f64 = (0..i).map(|j| factor[i * width + j] * solution[j]).sum();
            solution[i] = (solution[i] - inner) / factor[i * width + i];
        }
        for i in (0..width).rev() {
            let inner: f64 = (i + 1..width)
                .map(|j| factor[j * width + i] * solution[j])
                .sum();
            solution[i] = (solution[i] - inner) / factor[i * width + i];
        }
        if solution.iter().any(|value| !value.is_finite()) {
            return Err(CellHeadRidgeError::Numerical);
        }
        coefficients.extend(solution);
    }
    Ok(Proposal {
        gram,
        rhs,
        coefficients,
        scale,
    })
}
