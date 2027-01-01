//! Fixed-head CE targets and one common reachability contraction per example.
use super::solver::array;
use super::solver::number;
use super::solver::Cholesky;
use super::solver::Matrix;
use super::solver::SolveCounts;
use super::solver::Vector;
use super::Failure;
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::HIGH;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::RELAXATION;
use crate::hcsn_qvi::SPAN;
use crate::network::Forward;
use crate::network::Network;

pub(super) const TICKS: usize = 80;
const FEATURE_CAP: f64 = 0.02;
const HEAD_RESIDUAL_LIMIT: f64 = 1e-9;

pub(super) struct Templates {
    pub phi: [f64; TICKS],
    pub psi: [f64; TICKS],
}

impl Head {
    fn reachable(
        &self,
        primal: &Forward,
        initial: &State,
        label: usize,
        shape: &Templates,
        counts: &mut TargetCounts,
        position: usize,
        direction: &Vector,
        residual: &Vector,
        delta: &Vector,
        cap: f64,
        head_record: &str,
    ) -> Result<Vector, Failure> {
        let mut q0 = [[0.0; 4]; TICKS];
        let mut dq = [[0.0; 4]; TICKS];
        let mut bound = f64::INFINITY;
        let mut limiting = "null".to_owned();
        let mut original_min = f64::INFINITY;
        let mut original_max = f64::NEG_INFINITY;
        for time in 0..TICKS {
            for upper in 0..4 {
                counts.constraints += 1;
                let cell = upper + 4;
                let old = if time == 0 {
                    initial.boundary[cell]
                } else {
                    primal.trace[time - 1].state.boundary[cell]
                };
                let q = (old + primal.trace[time].velocity[cell] / RELAXATION - LOW) / SPAN;
                if !q.is_finite() || q <= 0.0 || q >= 1.0 {
                    return Err(Failure::Infeasible(format!("original q is not strict: example={position},time={time},cell={cell},q={q}")));
                }
                let next_delta = shape.displacement(delta, time, upper);
                let old_delta = if time == 0 {
                    0.0
                } else {
                    shape.displacement(delta, time - 1, upper)
                };
                let delta_q = (old_delta + (next_delta - old_delta) / (RELAXATION * DT)) / SPAN;
                if !delta_q.is_finite() {
                    return Err(Failure::Infeasible(
                        "nonfinite reachability displacement".to_owned(),
                    ));
                }
                counts.q_rows.push([q, delta_q]);
                q0[time][upper] = q;
                dq[time][upper] = delta_q;
                original_min = original_min.min(q);
                original_max = original_max.max(q);
                let ratio = if delta_q > 0.0 {
                    (1.0 - q) / delta_q
                } else if delta_q < 0.0 {
                    -q / delta_q
                } else {
                    f64::INFINITY
                };
                if ratio < bound {
                    bound = ratio;
                    limiting = format!("{{\"time\":{time},\"cell\":{cell},\"q0\":{q},\"delta_q\":{delta_q},\"bound\":{ratio}}}");
                }
            }
        }
        // No positive lower floor: underflow to zero remains visible.
        let beta = (0.5 * bound).min(1.0);
        let adjusted = delta.map(|x| beta * x);
        if beta == 0.0 {
            counts.zero_beta += 1;
        }
        let reach_record = format!(
            "{head_record},\"beta\":{beta},\"bound\":{},\"limiting\":{limiting}",
            number(bound)
        );
        counts.records[position] = format!("{{{reach_record},\"stage\":\"contracted\"}}");
        self.replay_diagnostics(
            primal,
            initial,
            label,
            shape,
            counts,
            position,
            direction,
            residual,
            &adjusted,
            cap * beta,
            beta,
            &q0,
            &dq,
            original_min,
            original_max,
            &reach_record,
        )?;
        Ok(adjusted)
    }

    fn replay_diagnostics(
        &self,
        primal: &Forward,
        initial: &State,
        label: usize,
        shape: &Templates,
        counts: &mut TargetCounts,
        position: usize,
        direction: &Vector,
        residual: &Vector,
        adjusted: &Vector,
        alpha: f64,
        beta: f64,
        q0: &[[f64; 4]; TICKS],
        dq: &[[f64; 4]; TICKS],
        original_min: f64,
        original_max: f64,
        reach_record: &str,
    ) -> Result<(), Failure> {
        let mut current: [f64; 4] = std::array::from_fn(|upper| initial.boundary[upper + 4]);
        let mut minimum = f64::INFINITY;
        let mut maximum = f64::NEG_INFINITY;
        let mut velocity_max = 0.0_f64;
        let mut affine_error = 0.0_f64;
        let mut half_slack_shortfall = 0.0_f64;
        for time in 0..TICKS {
            for upper in 0..4 {
                counts.replay_rows += 1;
                let desired = primal.trace[time].state.boundary[upper + 4]
                    + shape.displacement(adjusted, time, upper);
                let velocity = (desired - current[upper]) / DT;
                let q = (current[upper] + velocity / RELAXATION - LOW) / SPAN;
                if !desired.is_finite()
                    || !velocity.is_finite()
                    || !q.is_finite()
                    || !(LOW..=HIGH).contains(&desired)
                    || velocity.abs() > RELAXATION * SPAN
                    || q <= 0.0
                    || q >= 1.0
                {
                    return Err(Failure::Infeasible(format!("contracted scalar replay rejected: example={position},time={time},cell={},b={desired},v={velocity},q={q}", upper + 4)));
                }
                minimum = minimum.min(q);
                maximum = maximum.max(q);
                velocity_max = velocity_max.max(velocity.abs());
                affine_error =
                    affine_error.max((q - (q0[time][upper] + beta * dq[time][upper])).abs());
                half_slack_shortfall = half_slack_shortfall
                    .max(0.5 * q0[time][upper] - q)
                    .max(0.5 * (1.0 - q0[time][upper]) - (1.0 - q));
                current[upper] += DT * velocity;
                if !(LOW..=HIGH).contains(&current[upper]) {
                    return Err(Failure::Infeasible(
                        "scalar replay update left boundary domain".to_owned(),
                    ));
                }
            }
        }
        let logit_direction: [f64; 10] =
            std::array::from_fn(|j| (0..8).map(|i| self.weights[i][j] * direction[i]).sum());
        let target_logits: [f64; 10] = std::array::from_fn(|j| {
            primal.logits[j]
                + (0..8)
                    .map(|i| self.weights[i][j] * adjusted[i])
                    .sum::<f64>()
        });
        counts.head_affine_readouts += 1;
        let quadratic = logit_direction.iter().map(|x| x * x).sum::<f64>();
        let norm_squared = direction.iter().map(|x| x * x).sum::<f64>();
        let error_dot = (0..8).map(|i| residual[i] * direction[i]).sum::<f64>();
        let exact_bound = -alpha * ((1.0 - alpha / 4.0) * quadratic + norm_squared);
        let correction = alpha * error_dot;
        counts.head_ce_evaluations += 2;
        let baseline_ce = ce(&primal.logits, label);
        let target_ce = ce(&target_logits, label);
        if [exact_bound, correction, baseline_ce, target_ce]
            .iter()
            .any(|x| !x.is_finite())
        {
            return Err(Failure::Infeasible(
                "nonfinite fixed-head diagnostic".to_owned(),
            ));
        }
        let rounding = (0..8).fold(0.0_f64, |a, i| {
            a.max((adjusted[i] - alpha * direction[i]).abs())
        });
        counts.records[position] = format!(
            concat!("{{{},\"stage\":\"complete\",\"adjusted_target\":{},",
            "\"original_q_min\":{},\"original_q_max\":{},\"replay_q_min\":{},\"replay_q_max\":{},",
            "\"replay_q_margin\":{},\"maximum_abs_velocity\":{},\"affine_q_error\":{},",
            "\"half_slack_shortfall\":{},\"alpha\":{},\"direction_rounding\":{},",
            "\"baseline_ce\":{},\"fixed_head_target_ce\":{},\"ce_change\":{},",
            "\"exact_arithmetic_bound\":{},\"solve_residual_correction\":{},",
            "\"corrected_bound\":{},\"observed_excess_over_bound\":{}}}"),
            reach_record,
            array(adjusted),
            original_min,
            original_max,
            minimum,
            maximum,
            minimum.min(1.0 - maximum),
            velocity_max,
            affine_error,
            half_slack_shortfall,
            alpha,
            rounding,
            baseline_ce,
            target_ce,
            target_ce - baseline_ce,
            exact_bound,
            correction,
            exact_bound + correction,
            target_ce - baseline_ce - exact_bound - correction
        );
        counts.examples_completed += 1;
        Ok(())
    }
}
impl Templates {
    pub fn new() -> Self {
        let u: [f64; TICKS] = std::array::from_fn(|t| (t + 1) as f64 / TICKS as f64);
        let mean_u = u.iter().sum::<f64>() / TICKS as f64;
        let mean_shape = u.iter().map(|x| x * (1.0 - x)).sum::<f64>() / TICKS as f64;
        let phi = u.map(|x| x * (1.0 - x) / mean_shape);
        let psi = std::array::from_fn(|t| u[t] - mean_u * phi[t]);
        Self { phi, psi }
    }
    pub fn displacement(&self, delta: &Vector, time: usize, upper: usize) -> f64 {
        SPAN / 2.0 * (delta[upper] * self.phi[time] + delta[upper + 4] * self.psi[time])
    }
}

#[derive(Default)]
pub(super) struct TargetCounts {
    pub head: SolveCounts,
    pub examples_attempted: usize,
    pub examples_completed: usize,
    pub constraints: usize,
    pub replay_rows: usize,
    pub zero_beta: usize,
    pub output_error_evaluations: usize,
    pub head_affine_readouts: usize,
    pub head_ce_evaluations: usize,
    pub q_rows: Vec<[f64; 2]>,
    pub records: Vec<String>,
}
impl TargetCounts {
    pub fn json(&self) -> String {
        format!(concat!("{{\"head_solves\":{},\"examples_attempted\":{},\"examples_completed\":{},",
            "\"constraint_rows\":{},\"boundary_only_replay_rows\":{},\"zero_beta_examples\":{},",
            "\"output_error_evaluations\":{},\"head_affine_readouts\":{},\"head_ce_evaluations\":{},",
            "\"finite_q_displacement_rows_retained\":{}}}"),
            self.head.json(), self.examples_attempted, self.examples_completed,
            self.constraints, self.replay_rows, self.zero_beta, self.output_error_evaluations,
            self.head_affine_readouts, self.head_ce_evaluations, self.q_rows.len())
    }
}

pub(super) struct Head {
    weights: [[f64; 10]; 8],
    system: Matrix,
    factor: Cholesky,
}

fn ce(logits: &[f64; 10], label: usize) -> f64 {
    let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    // Cancel the common logit offset before adding the small log-sum term.
    logits.iter().map(|x| (x - maximum).exp()).sum::<f64>().ln() - (logits[label] - maximum)
}

impl Head {
    pub fn new(net: &Network, counts: &mut TargetCounts) -> Result<Self, String> {
        let weights =
            std::array::from_fn(|i| std::array::from_fn(|j| net.parameters()[76 + 10 * i + j]));
        let mut system = [[0.0; 8]; 8];
        for i in 0..8 {
            for j in 0..8 {
                system[i][j] = (0..10).map(|k| weights[i][k] * weights[j][k]).sum::<f64>()
                    + if i == j { 1.0 } else { 0.0 };
            }
        }
        let factor = Cholesky::factor(&system, 8, &mut counts.head)?;
        Ok(Self {
            weights,
            system,
            factor,
        })
    }

    pub fn target(
        &self,
        primal: &Forward,
        initial: &State,
        label: usize,
        shape: &Templates,
        counts: &mut TargetCounts,
    ) -> Result<Vector, Failure> {
        let position = counts.examples_attempted;
        counts.examples_attempted += 1;
        counts
            .records
            .push(format!("{{\"position\":{position},\"stage\":\"started\"}}"));
        if label >= 10
            || primal.trace.len() != TICKS
            || primal
                .logits
                .iter()
                .chain(primal.features.iter())
                .any(|x| !x.is_finite())
        {
            return Err(Failure::Invariant(
                "invalid label, primal values, or retained trace length".to_owned(),
            ));
        }
        let maximum = primal
            .logits
            .iter()
            .copied()
            .fold(f64::NEG_INFINITY, f64::max);
        let exponential = primal.logits.map(|x| (x - maximum).exp());
        let denominator = exponential.iter().sum::<f64>();
        // Use the computed analytic CE error directly; no class recentering.
        counts.output_error_evaluations += 1;
        let output_error: [f64; 10] = std::array::from_fn(|j| {
            (if j == label { 1.0 } else { 0.0 }) - exponential[j] / denominator
        });
        let rhs: Vector =
            std::array::from_fn(|i| (0..10).map(|j| self.weights[i][j] * output_error[j]).sum());
        let direction = self
            .factor
            .solve(&rhs, &mut counts.head)
            .map_err(Failure::Infeasible)?;
        let residual: Vector = std::array::from_fn(|i| {
            (0..8)
                .map(|j| self.system[i][j] * direction[j])
                .sum::<f64>()
                - rhs[i]
        });
        let relative_residual = residual.iter().fold(0.0_f64, |a, x| a.max(x.abs()))
            / (1.0 + rhs.iter().fold(0.0_f64, |a, x| a.max(x.abs())));
        if residual.iter().any(|x| !x.is_finite())
            || !relative_residual.is_finite()
            || relative_residual > HEAD_RESIDUAL_LIMIT
        {
            return Err(Failure::Infeasible(format!(
                "head solve relative residual {relative_residual} exceeds limit"
            )));
        }
        let norm = direction.iter().fold(0.0_f64, |a, x| a.max(x.abs()));
        let cap = if norm > FEATURE_CAP {
            FEATURE_CAP / norm
        } else {
            1.0
        };
        let delta = direction.map(|x| cap * x);
        let head_record = format!(
            concat!(
                "\"position\":{},\"label\":{},\"uncapped_direction\":{},",
                "\"feature_cap_factor\":{},\"head_relative_residual\":{},",
                "\"output_error\":{},\"head_solve_residual\":{}"
            ),
            position,
            label,
            array(&direction),
            cap,
            relative_residual,
            array(&output_error),
            array(&residual)
        );
        counts.records[position] = format!("{{{head_record},\"stage\":\"head_solved\"}}");
        self.reachable(
            primal,
            initial,
            label,
            shape,
            counts,
            position,
            &direction,
            &residual,
            &delta,
            cap,
            &head_record,
        )
    }
}

#[cfg(test)]
#[path = "direct_targets_ce_tests.rs"]
mod ce_tests;
