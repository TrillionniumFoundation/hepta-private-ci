//! Private, bounded FP64 arithmetic. Never a consensus or wire computation.

use crate::cell_head_ridge::CellHeadRidgeError;
use crate::certificate::Certificate;
use crate::certificate::{self};
use crate::moments::Moments;
use crate::native_baseline::RidgeSolution;
use crate::native_baseline::{self};
pub struct Outcome {
    pub result: Result<RidgeSolution, CellHeadRidgeError>,
    pub certificate: Option<Certificate>,
}

/// Original normalization, Cholesky and RHS triangular arithmetic, followed by
/// an explicitly different interval-certificate profile; inconclusive means fallback.
fn proposal(
    mut gram: Vec<f64>,
    mut rhs: Vec<f64>,
    width: usize,
    rows: usize,
) -> Result<(Vec<f64>, Vec<f64>, Vec<f64>, f64), CellHeadRidgeError> {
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
    let mut coefficients = Vec::with_capacity(rows * width);
    for expected in rhs.chunks_exact(width) {
        coefficients.extend(factor_solve(&factor, expected, width)?);
    }
    Ok((gram, rhs, coefficients, scale))
}
pub fn solve(moments: &Moments, lambda: f64, prior: &[i64]) -> Outcome {
    let (width, rows, _, _) = moments.exact();
    let (gram, rhs) = match moments.native_inputs(lambda, prior) {
        Ok(v) => v,
        Err(e) => {
            return Outcome {
                result: Err(e),
                certificate: None,
            };
        }
    };
    let attempted = proposal(gram.clone(), rhs.clone(), width, rows);
    if let Ok((a, h, w, scale)) = attempted {
        if let Some(certificate) = certificate::certify(moments, lambda, scale, &a, &h, &w) {
            let solution = RidgeSolution {
                coefficients: w,
                condition_estimate: certificate.condition_upper,
                maximum_relative_residual: certificate
                    .relative_upper
                    .iter()
                    .copied()
                    .fold(0.0, f64::max),
            };
            return Outcome {
                result: Ok(solution),
                certificate: Some(certificate),
            };
        }
    }
    Outcome {
        result: native_baseline::solve(gram, rhs, width, rows),
        certificate: None,
    }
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
