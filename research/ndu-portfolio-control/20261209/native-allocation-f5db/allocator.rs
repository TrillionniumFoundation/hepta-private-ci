//! Exact integer allocation of a fixed local NDU Hamiltonian.
//!
//! Maximizes sum(h[i] * a[i] - eta[i] * a[i]^2 / 2), with nonnegative
//! integer a and sum(a) <= capacity. Scores must already describe the actual
//! continuation objective and common resource unit. This module does not
//! estimate those scores, execute a neural model, or bound physical latency.

const MAX_CHANNELS: usize = 64;
const MAX_CAPACITY: u64 = 1_000_000_000;
const MAX_COEFFICIENT: u64 = 1_000_000_000_000;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AllocationError {
    EmptyOrMismatchedDimensions,
    TooManyChannels,
    CapacityOutOfRange,
    ScoreOutOfRange,
    CurvatureOutOfRange,
    InternalInvariant,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Allocation {
    pub units: Vec<u64>,
    pub used_capacity: u64,
    pub objective_twice: i128,
    pub marginal_threshold: i128,
    pub threshold_iterations: u32,
}

fn marginal(score: i64, curvature: u64, index: u64) -> i128 {
    2 * i128::from(score) - i128::from(curvature) * (2 * i128::from(index) + 1)
}

fn count_above(score: i64, curvature: u64, threshold: i128, capacity: u64) -> u64 {
    let top = marginal(score, curvature, 0);
    if top <= threshold {
        return 0;
    }
    if curvature == 0 {
        return capacity;
    }
    let spacing = 2 * i128::from(curvature);
    let count = (top - threshold + spacing - 1) / spacing;
    count.min(i128::from(capacity)) as u64
}

/// Allocate indivisible resource units using exact, bounded integer arithmetic.
///
/// Equal marginal gains are resolved by input channel order. Zero or negative
/// gains leave capacity unused. Zero curvature represents the linear-clock
/// case; positive curvature represents a declared convex congestion expense.
pub fn allocate(
    scores: &[i64],
    curvature: &[u64],
    capacity: u64,
) -> Result<Allocation, AllocationError> {
    if scores.is_empty() || scores.len() != curvature.len() {
        return Err(AllocationError::EmptyOrMismatchedDimensions);
    }
    if scores.len() > MAX_CHANNELS {
        return Err(AllocationError::TooManyChannels);
    }
    if capacity > MAX_CAPACITY {
        return Err(AllocationError::CapacityOutOfRange);
    }
    if scores.iter().any(|x| x.unsigned_abs() > MAX_COEFFICIENT) {
        return Err(AllocationError::ScoreOutOfRange);
    }
    if curvature.iter().any(|x| *x > MAX_COEFFICIENT) {
        return Err(AllocationError::CurvatureOutOfRange);
    }
    let count = |threshold| -> u64 {
        scores
            .iter()
            .zip(curvature)
            .map(|(&score, &eta)| count_above(score, eta, threshold, capacity))
            .sum()
    };
    let mut threshold = 0;
    let mut iterations = 0;
    if count(0) > capacity {
        let mut low = 0;
        let mut high = scores
            .iter()
            .zip(curvature)
            .map(|(&score, &eta)| marginal(score, eta, 0))
            .max()
            .unwrap_or(0)
            .max(0);
        while low < high {
            let middle = low + (high - low) / 2;
            if count(middle) > capacity {
                low = middle + 1;
            } else {
                high = middle;
            }
            iterations += 1;
        }
        threshold = low;
    }
    let mut units: Vec<u64> = scores
        .iter()
        .zip(curvature)
        .map(|(&score, &eta)| count_above(score, eta, threshold, capacity))
        .collect();
    let mut used: u64 = units.iter().sum();
    if threshold > 0 {
        for ((amount, &score), &eta) in units.iter_mut().zip(scores).zip(curvature) {
            if used == capacity {
                break;
            }
            if marginal(score, eta, *amount) == threshold {
                let addition = if eta == 0 { capacity - used } else { 1 };
                *amount += addition;
                used += addition;
            }
        }
    }
    let objective_twice: i128 = units
        .iter()
        .zip(scores)
        .zip(curvature)
        .map(|((&amount, &score), &eta)| {
            let a = i128::from(amount);
            2 * i128::from(score) * a - i128::from(eta) * a * a
        })
        .sum();
    let maximum_unselected = units
        .iter()
        .zip(scores)
        .zip(curvature)
        .map(|((&amount, &score), &eta)| marginal(score, eta, amount))
        .max()
        .unwrap_or(0);
    let minimum_selected = units
        .iter()
        .zip(scores)
        .zip(curvature)
        .filter(|((amount, _), _)| **amount > 0)
        .map(|((&amount, &score), &eta)| marginal(score, eta, amount - 1))
        .min();
    if used > capacity
        || iterations > 41
        || (used < capacity && maximum_unselected > 0)
        || minimum_selected.is_some_and(|value| value <= 0 || value < maximum_unselected)
    {
        return Err(AllocationError::InternalInvariant);
    }
    Ok(Allocation {
        units,
        used_capacity: used,
        objective_twice,
        marginal_threshold: threshold,
        threshold_iterations: iterations,
    })
}

#[cfg(test)]
#[path = "allocator_tests.rs"]
mod tests;
