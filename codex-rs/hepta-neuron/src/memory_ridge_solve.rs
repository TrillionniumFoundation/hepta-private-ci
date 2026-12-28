//! Deterministic f64 Cholesky and cached-factor solves; exact statistics stay immutable.
//! The componentwise residual is a diagnostic, not a rounding-error certificate.

use std::time::Instant;

use super::ExactStatistics;
use super::MemoryCellRidgeErrorV1;
use super::MemoryCellRidgeStateV1;
use super::stats::add;
use super::stats::mul;

pub const MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1: &[u8] = b"hepta.memory.ridge.cholesky.v1:centered-exact-rhs;scale=1;order=feature-output;f64;no-jitter;no-fallback;componentwise-backward-diagnostic<=1e-10";

#[derive(Clone, Debug, PartialEq)]
pub enum MemoryCellRidgeSolveErrorV1 {
    Statistics(MemoryCellRidgeErrorV1),
    NonFinite,
    NonPositivePivot,
    DiagnosticResidual { maximum_relative_residual: f64 },
}

/// Measured phase wall times are not process CPU or model utility evidence.
#[derive(Clone, Debug, PartialEq)]
pub struct MemoryCellRidgeSolveReportV1 {
    pub feature_width_with_bias: usize,
    pub output_bits: usize,
    pub maximum_relative_residual: f64,
    /// Zero for a cached solve; earlier initialization/update costs are separate.
    pub factor_wall_nanos: u128,
    pub solve_wall_nanos: u128,
    pub diagnostic_wall_nanos: u128,
}

pub(super) struct SolvedHead {
    /// Raw word units, feature-major/output-minor; not quantized parameters.
    pub(super) words: Vec<f64>,
    pub(super) report: MemoryCellRidgeSolveReportV1,
}

fn finite(value: f64) -> Result<f64, MemoryCellRidgeSolveErrorV1> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(MemoryCellRidgeSolveErrorV1::NonFinite)
    }
}

impl MemoryCellRidgeStateV1 {
    pub(super) fn solve(&self) -> Result<SolvedHead, MemoryCellRidgeSolveErrorV1> {
        self.solve_with_factor(None)
    }

    pub(super) fn solve_with_factor(
        &self,
        cached: Option<&[f64]>,
    ) -> Result<SolvedHead, MemoryCellRidgeSolveErrorV1> {
        #[cfg(test)]
        let trace_call = super::super::ridge_trace::Call::begin(
            super::super::ridge_trace::Operation::RidgeSolve,
        );
        use MemoryCellRidgeSolveErrorV1 as E;
        let ExactStatistics {
            width,
            outputs,
            s,
            b,
            ..
        } = &self.statistics;
        let (p, k) = (*width, *outputs);
        if s.len() != p * (p + 1) / 2
            || b.len() != p * k
            || p != self.anchor.hidden_width + 1
            || k != self.anchor.output_bits
        {
            return Err(E::Statistics(MemoryCellRidgeErrorV1::InvalidStatistics));
        }
        let computed;
        let factor_started = Instant::now();
        let lower = match cached {
            Some(lower) => {
                validate_lower(lower, p)?;
                lower
            }
            None => {
                computed = fresh_factor(self)?;
                &computed
            }
        };
        let factor_wall_nanos = if cached.is_none() {
            factor_started.elapsed().as_nanos()
        } else {
            0
        };
        let started = Instant::now();
        let second = (self.anchor.input_dimension + 1) * self.anchor.hidden_width;
        let anchor = &self.anchor.weights[second..];
        let mut delta = vec![0.0; p * k];
        for output in 0..k {
            for row in 0..p {
                let mut centered = b[row * k + output];
                for column in 0..p {
                    let term = mul(
                        self.statistics.at(row, column),
                        i128::from(anchor[column * k + output]),
                    )
                    .map_err(E::Statistics)?;
                    centered = centered
                        .checked_sub(term)
                        .ok_or(E::Statistics(MemoryCellRidgeErrorV1::ArithmeticOverflow))?;
                }
                let mut value = centered as f64;
                for prior in 0..row {
                    value = finite(value - lower[row * p + prior] * delta[prior * k + output])?;
                }
                delta[row * k + output] = finite(value / lower[row * p + row])?;
            }
            for row in (0..p).rev() {
                let mut value = delta[row * k + output];
                for later in row + 1..p {
                    value = finite(value - lower[later * p + row] * delta[later * k + output])?;
                }
                delta[row * k + output] = finite(value / lower[row * p + row])?;
            }
        }
        let words = delta
            .iter()
            .zip(anchor)
            .map(|(change, word)| finite(change + f64::from(*word)))
            .collect::<Result<Vec<_>, _>>()?;
        let solve_wall_nanos = started.elapsed().as_nanos();
        let started = Instant::now();
        let mut maximum_relative_residual = 0.0_f64;
        for output in 0..k {
            for row in 0..p {
                let target = b[row * k + output] as f64;
                let mut predicted = 0.0;
                let mut denominator = 1.0 + target.abs();
                for column in 0..p {
                    let term = finite(
                        self.statistics.at(row, column) as f64 * words[column * k + output],
                    )?;
                    predicted = finite(predicted + term)?;
                    denominator = finite(denominator + term.abs())?;
                }
                let relative = finite((predicted - target).abs() / denominator)?;
                maximum_relative_residual = maximum_relative_residual.max(relative);
            }
        }
        if maximum_relative_residual > 1e-10 {
            return Err(E::DiagnosticResidual {
                maximum_relative_residual,
            });
        }
        let diagnostic_wall_nanos = started.elapsed().as_nanos();
        #[cfg(test)]
        trace_call.complete();
        Ok(SolvedHead {
            words,
            report: MemoryCellRidgeSolveReportV1 {
                feature_width_with_bias: p,
                output_bits: k,
                maximum_relative_residual,
                factor_wall_nanos,
                solve_wall_nanos,
                diagnostic_wall_nanos,
            },
        })
    }

    pub(super) fn objective_components(
        &self,
        words: &[i16],
    ) -> Result<super::proposal::MemoryCellRidgeObjectiveV1, MemoryCellRidgeErrorV1> {
        let total = self.statistics.objective(words)?;
        let second = (self.anchor.input_dimension + 1) * self.anchor.hidden_width;
        let mut anchored = 0;
        for (candidate, anchor) in words.iter().zip(&self.anchor.weights[second..]) {
            let delta = i128::from(*candidate) - i128::from(*anchor);
            anchored = add(
                anchored,
                mul(i128::from(self.epoch.lambda_raw), mul(delta, delta)?)?,
            )?;
        }
        let data = total
            .checked_sub(anchored)
            .ok_or(MemoryCellRidgeErrorV1::ArithmeticOverflow)?;
        if data < 0 {
            return Err(MemoryCellRidgeErrorV1::InvalidStatistics);
        }
        Ok(super::proposal::MemoryCellRidgeObjectiveV1 {
            data,
            anchor: anchored,
            total,
        })
    }
}

pub(super) fn validate_lower(
    lower: &[f64],
    p: usize,
) -> Result<(), MemoryCellRidgeSolveErrorV1> {
    use MemoryCellRidgeSolveErrorV1 as E;
    if !(2..=257).contains(&p) || lower.len() != p * p {
        return Err(E::Statistics(MemoryCellRidgeErrorV1::InvalidStatistics));
    }
    for row in 0..p {
        for column in 0..p {
            finite(lower[row * p + column])?;
            if row == column && lower[row * p + column] <= 0.0 {
                return Err(E::NonPositivePivot);
            }
            if column > row && lower[row * p + column] != 0.0 {
                return Err(E::Statistics(MemoryCellRidgeErrorV1::InvalidStatistics));
            }
        }
    }
    Ok(())
}

pub(super) fn fresh_factor(
    state: &MemoryCellRidgeStateV1,
) -> Result<Vec<f64>, MemoryCellRidgeSolveErrorV1> {
    #[cfg(test)]
    let trace_call = super::rank_one_trace::Call::begin(
        super::rank_one_trace::Operation::FreshFactor,
    );
    use MemoryCellRidgeSolveErrorV1 as E;
    let (p, k) = (state.statistics.width, state.statistics.outputs);
    if !(2..=257).contains(&p)
        || p != state.anchor.hidden_width + 1
        || k != state.anchor.output_bits
        || state.statistics.s.len() != p * (p + 1) / 2
        || state.statistics.b.len() != p * k
    {
        return Err(E::Statistics(MemoryCellRidgeErrorV1::InvalidStatistics));
    }
    let mut lower = vec![0.0; p * p];
    for row in 0..p {
        for column in 0..=row {
            let mut value = state.statistics.at(row, column) as f64;
            for prior in 0..column {
                value = finite(value - lower[row * p + prior] * lower[column * p + prior])?;
            }
            lower[row * p + column] = if row == column {
                if value <= 0.0 {
                    return Err(E::NonPositivePivot);
                }
                finite(value.sqrt())?
            } else {
                finite(value / lower[column * p + column])?
            };
        }
    }

    #[cfg(test)]
    trace_call.complete();
    Ok(lower)
}
