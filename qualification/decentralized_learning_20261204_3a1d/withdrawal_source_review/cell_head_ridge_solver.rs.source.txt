//! Private, bounded FP64 arithmetic. Never a consensus or wire computation.

use crate::cell_head_ridge::CellHeadRidgeError;

pub(crate) struct RidgeSolution {
    pub coefficients: Vec<f64>,
    pub condition_estimate: f64,
    pub maximum_relative_residual: f64,
}

/// Full-matrix infinity-norm diagnostic, including an inverse-residual check.
/// This is native floating-point qualification, not an interval certificate.
pub(crate) fn solve(
    mut gram: Vec<f64>,
    mut rhs: Vec<f64>,
    width: usize,
    rows: usize,
) -> Result<RidgeSolution, CellHeadRidgeError> {
    let scale = (0..width).map(|i| gram[i * width + i]).fold(0.0, f64::max);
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
    let norm = gram
        .chunks_exact(width)
        .map(|row| row.iter().map(|v| v.abs()).sum::<f64>())
        .fold(0.0, f64::max);
    let mut inverse_row_sums = vec![0.0; width];
    let mut inverse_residual_sums = vec![0.0; width];
    for column in 0..width {
        let mut unit = vec![0.0; width];
        unit[column] = 1.0;
        let solution = factor_solve(&factor, &unit, width)?;
        for row in 0..width {
            inverse_row_sums[row] += solution[row].abs();
            let predicted: f64 = (0..width)
                .map(|i| gram[row * width + i] * solution[i])
                .sum();
            inverse_residual_sums[row] += (predicted - unit[row]).abs();
        }
    }
    let inverse_residual = inverse_residual_sums.into_iter().fold(0.0, f64::max);
    if !inverse_residual.is_finite() || inverse_residual > 1e-8 {
        return Err(CellHeadRidgeError::Numerical);
    }
    // If B approximates A^-1 and ||I-AB|| < 1, the Neumann bound is
    // ||A^-1|| <= ||B|| / (1-||I-AB||). Rounding is not interval-enclosed.
    let condition_estimate =
        norm * inverse_row_sums.into_iter().fold(0.0, f64::max) / (1.0 - inverse_residual);
    if !condition_estimate.is_finite() || condition_estimate > 1e6 {
        return Err(CellHeadRidgeError::Condition);
    }
    let mut coefficients = Vec::with_capacity(rows * width);
    let mut maximum_relative_residual: f64 = 0.0;
    for expected in rhs.chunks_exact(width) {
        let solution = factor_solve(&factor, expected, width)?;
        let mut residual: f64 = 0.0;
        for row in 0..width {
            let predicted: f64 = (0..width)
                .map(|i| gram[row * width + i] * solution[i])
                .sum();
            residual = residual.max((predicted - expected[row]).abs());
        }
        let denominator = norm * solution.iter().map(|v| v.abs()).fold(0.0, f64::max)
            + expected.iter().map(|v| v.abs()).fold(0.0, f64::max);
        let relative = if denominator == 0.0 {
            0.0
        } else {
            residual / denominator
        };
        if !relative.is_finite() || relative > 1e-10 {
            return Err(CellHeadRidgeError::Numerical);
        }
        maximum_relative_residual = maximum_relative_residual.max(relative);
        coefficients.extend(solution);
    }
    Ok(RidgeSolution {
        coefficients,
        condition_estimate,
        maximum_relative_residual,
    })
}

fn factor_solve(factor: &[f64], rhs: &[f64], width: usize) -> Result<Vec<f64>, CellHeadRidgeError> {
    let mut solution = rhs.to_vec();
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
    Ok(solution)
}
