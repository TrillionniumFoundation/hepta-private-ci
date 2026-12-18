//! Exact, bounded admission of complete Q32 action covariance matrices.
//!
//! Positive scaling preserves positive semidefiniteness, so admission operates
//! on raw integers after removing their common divisor. Fraction-free symmetric
//! elimination accepts singular matrices without a floating-point tolerance.
//! Checked i128 exhaustion returns Arithmetic; it never repairs or clips data.

use std::collections::BTreeMap;

use crate::resource_portfolio::ActionRiskProfileV1;
use crate::resource_portfolio::ResourcePortfolioError;

// The caller has validated dimensions, canonical unique IDs, nonnegative
// variances, covariance endpoints and the immutable profile digest.
pub(crate) fn validate_covariance(
    profile: &ActionRiskProfileV1,
) -> Result<(), ResourcePortfolioError> {
    let size = profile.entries.len();
    let indices: BTreeMap<_, _> = profile
        .entries
        .iter()
        .enumerate()
        .map(|(index, entry)| (&entry.action_id, index))
        .collect();
    let mut matrix = vec![vec![0_i128; size]; size];
    let mut present = vec![vec![false; size]; size];
    for (index, entry) in profile.entries.iter().enumerate() {
        matrix[index][index] = i128::from(entry.variance_q32.raw());
    }
    for edge in &profile.covariance {
        let left = indices[&edge.left_action_id];
        let right = indices[&edge.right_action_id];
        let covariance = i128::from(edge.covariance_q32.raw());
        // Products of raw i64 values fit i128 exactly, including i64::MIN.
        if covariance * covariance > matrix[left][left] * matrix[right][right] {
            return Err(ResourcePortfolioError::InvalidCovariance(
                edge.left_action_id.to_string(),
                edge.right_action_id.to_string(),
            ));
        }
        matrix[left][right] = covariance;
        matrix[right][left] = covariance;
        present[left][right] = true;
    }
    for (left, row) in present.iter().enumerate() {
        for (right, exists) in row.iter().enumerate().skip(left + 1) {
            if !exists {
                return Err(ResourcePortfolioError::MissingCovariance(
                    profile.entries[left].action_id.to_string(),
                    profile.entries[right].action_id.to_string(),
                ));
            }
        }
    }
    admit_psd_raw(&mut matrix)
}

fn admit_psd_raw(matrix: &mut [Vec<i128>]) -> Result<(), ResourcePortfolioError> {
    let size = matrix.len();
    // This exact fast path also avoids determinant growth for diagonal inputs.
    if matrix.iter().enumerate().all(|(row, values)| {
        values
            .iter()
            .enumerate()
            .all(|(column, value)| row == column || *value == 0)
    }) {
        return if (0..size).all(|index| matrix[index][index] >= 0) {
            Ok(())
        } else {
            Err(ResourcePortfolioError::NonPositiveSemidefiniteCovariance)
        };
    }
    let mut divisor = 0_i128;
    for value in matrix.iter().flatten() {
        let mut remainder = value.abs();
        while remainder != 0 {
            (divisor, remainder) = (remainder, divisor % remainder);
        }
    }
    for row in matrix.iter_mut() {
        for value in row {
            *value /= divisor;
        }
    }
    let mut previous = 1_i128;
    for pivot_index in 0..size {
        let pivot = matrix[pivot_index][pivot_index];
        if pivot < 0 {
            return Err(ResourcePortfolioError::NonPositiveSemidefiniteCovariance);
        }
        if pivot == 0 {
            if matrix[pivot_index][pivot_index + 1..]
                .iter()
                .any(|value| *value != 0)
            {
                return Err(ResourcePortfolioError::NonPositiveSemidefiniteCovariance);
            }
            // A zero row of the Schur complement has no elimination step.
            continue;
        }
        for row in pivot_index + 1..size {
            for column in row..size {
                let diagonal_product = pivot
                    .checked_mul(matrix[row][column])
                    .ok_or(ResourcePortfolioError::Arithmetic)?;
                let cross_product = matrix[row][pivot_index]
                    .checked_mul(matrix[pivot_index][column])
                    .ok_or(ResourcePortfolioError::Arithmetic)?;
                let numerator = diagonal_product
                    .checked_sub(cross_product)
                    .ok_or(ResourcePortfolioError::Arithmetic)?;
                if numerator % previous != 0 {
                    return Err(ResourcePortfolioError::Arithmetic);
                }
                let value = numerator / previous;
                matrix[row][column] = value;
                matrix[column][row] = value;
            }
        }
        previous = pivot;
    }
    Ok(())
}

#[cfg(test)]
#[path = "resource_covariance_tests.rs"]
mod tests;
