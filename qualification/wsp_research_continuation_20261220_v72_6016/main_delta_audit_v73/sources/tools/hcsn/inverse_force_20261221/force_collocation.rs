//! Forced probability-law collocation; no differentiation of the neural body.
use crate::hcsn_qvi::Model;
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::TraceMode;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::RELAXATION;
use crate::hcsn_qvi::SPAN;
use crate::hcsn_qvi::{self as qvi};
use crate::panel_index;
use crate::training_common::load_data;
use crate::Result;
use crate::FIT;
use crate::PANEL;
use crate::TICKS;
use std::path::Path;
use std::time::Instant;

struct Statistics {
    gram: [[[f64; 8]; 8]; 4],
    rhs: [[f64; 8]; 4],
    y_square: [f64; 4],
    rows: [usize; 4],
    forwards: usize,
    forced_steps: usize,
    forced_law_attempts: usize,
    phase_calls: usize,
    lower_error: f64,
    feature_error: f64,
    failure: String,
}
impl Statistics {
    fn finish(&self, path: &Path, scale: f64, started: Instant) -> Result<String> {
        let feasible = self.failure == "null";
        let seconds = started.elapsed().as_secs_f64();
        let report = format!(
            concat!(
                "{{\"operation\":\"collocate\",\"scale\":{},\"feasible\":{},\"failure\":{},",
                "\"rows\":{:?},\"gram\":{:?},\"rhs\":{:?},\"y_square\":{:?},",
                "\"retained_forward_examples\":{},\"omitted_forward_examples\":0,\"forced_steps\":{},\"forced_law_attempts\":{},\"forced_phase_calls\":{},",
                "\"max_lower_state_error\":{},\"max_target_feature_error\":{},\"native_seconds_before_stats_write\":{}}}"
            ),
            scale,
            feasible,
            self.failure,
            self.rows,
            self.gram,
            self.rhs,
            self.y_square,
            self.forwards,
            self.forced_steps,
            self.forced_law_attempts,
            self.phase_calls,
            self.lower_error,
            self.feature_error,
            seconds
        );
        std::fs::write(path, &report)?;
        Ok(format!(
            "{{\"operation\":\"collocate\",\"feasible\":{feasible},\"failure\":{},\"retained_forward_examples\":{},\"omitted_forward_examples\":0,\"forced_steps\":{},\"forced_law_attempts\":{},\"forced_phase_calls\":{},\"native_seconds\":{}}}",
            self.failure,
            self.forwards,
            self.forced_steps,
            self.forced_law_attempts,
            self.phase_calls,
            started.elapsed().as_secs_f64()
        ))
    }
}

fn lower_error(forced: &State, original: &State) -> f64 {
    let mut maximum = 0.0_f64;
    for cell in 0..4 {
        for (a, b) in std::iter::once(&forced.boundary[cell])
            .chain(forced.active[cell].iter())
            .chain(forced.age[cell].iter())
            .chain(std::iter::once(&forced.escape[cell]))
            .zip(
                std::iter::once(&original.boundary[cell])
                    .chain(original.active[cell].iter())
                    .chain(original.age[cell].iter())
                    .chain(std::iter::once(&original.escape[cell])),
            )
        {
            maximum = maximum.max((a - b).abs());
        }
    }
    maximum
}

pub(super) fn collocate(
    model_path: &Path,
    input_path: &Path,
    delta_path: &Path,
    scale: f64,
    output_path: &Path,
) -> Result<String> {
    let started = Instant::now();
    if ![1.0, 0.5, 0.25, 0.125].contains(&scale) {
        return Err("unregistered trajectory scale".into());
    }
    let model = Model::decode(&std::fs::read(model_path)?)?;
    let data = load_data(input_path, FIT)?;
    let delta_text = std::fs::read_to_string(delta_path)?;
    let mut deltas = Vec::new();
    for (position, line) in delta_text.lines().enumerate() {
        let fields: Vec<_> = line.split(',').collect();
        if fields.len() != 9 || fields[0].parse::<usize>()? != panel_index(position) {
            return Err("target file does not match fixed panel order".into());
        }
        let mut row = [0.0; 8];
        for j in 0..8 {
            row[j] = fields[j + 1].parse::<f64>()?;
        }
        if row.iter().any(|x| !x.is_finite() || x.abs() > 0.02 + 1e-14) {
            return Err("feature displacement outside registered cap".into());
        }
        deltas.push(row);
    }
    if deltas.len() != PANEL {
        return Err("wrong target panel length".into());
    }
    let u: [f64; TICKS] = std::array::from_fn(|t| (t + 1) as f64 / TICKS as f64);
    let mean_u = u.iter().sum::<f64>() / TICKS as f64;
    let mean_shape = u.iter().map(|x| x * (1.0 - x)).sum::<f64>() / TICKS as f64;
    let phi = u.map(|x| x * (1.0 - x) / mean_shape);
    let psi: [f64; TICKS] = std::array::from_fn(|t| u[t] - mean_u * phi[t]);
    let mut stats = Statistics {
        gram: [[[0.0; 8]; 8]; 4],
        rhs: [[0.0; 8]; 4],
        y_square: [0.0; 4],
        rows: [0; 4],
        forwards: 0,
        forced_steps: 0,
        forced_law_attempts: 0,
        phase_calls: 0,
        lower_error: 0.0,
        feature_error: 0.0,
        failure: "null".to_string(),
    };
    for (position, delta) in deltas.iter().enumerate() {
        let sample = panel_index(position);
        let original = model.forward(&data.inputs[sample], TraceMode::Retain)?;
        stats.forwards += 1;
        let mut forced = model.initial_state()?;
        let mut mean_boundary = [0.0; 4];
        for time in 0..TICKS {
            let step = &original.trace[time];
            let mut velocity = step.velocity;
            for upper in 0..4 {
                let cell = upper + 4;
                let desired = step.state.boundary[cell]
                    + SPAN / 2.0
                        * scale
                        * (delta[upper] * phi[time] + delta[upper + 4] * psi[time]);
                let v = (desired - forced.boundary[cell]) / DT;
                let q = (forced.boundary[cell] + v / RELAXATION - LOW) / SPAN;
                if !desired.is_finite() || !v.is_finite() || !q.is_finite() {
                    stats.failure = format!(
                        "{{\"reason\":\"nonfinite_target\",\"sample\":{sample},\"time\":{time},\"cell\":{cell}}}"
                    );
                    return stats.finish(output_path, scale, started);
                }
                if !(LOW..=qvi::HIGH).contains(&desired)
                    || v.abs() > RELAXATION * SPAN
                    || q <= 0.0
                    || q >= 1.0
                {
                    stats.failure = format!(
                        "{{\"reason\":\"unreachable_boundary_target\",\"sample\":{sample},\"time\":{time},\"cell\":{cell},\"desired_b\":{desired},\"velocity\":{v},\"sigmoid_target\":{q}}}"
                    );
                    return stats.finish(output_path, scale, started);
                }
                let drive = q.ln() - (-q).ln_1p();
                stats.phase_calls += 1;
                let observations = match qvi::phase_observations(&forced, cell) {
                    Ok(observations) => observations,
                    Err(error) => {
                        stats.failure = format!(
                            "{{\"reason\":\"phase_observation_rejection\",\"sample\":{sample},\"time\":{time},\"cell\":{cell},\"error\":\"{error:?}\"}}"
                        );
                        return stats.finish(output_path, scale, started);
                    }
                };
                let row = [
                    1.0,
                    2.0 * (forced.boundary[cell] - LOW) / SPAN - 1.0,
                    2.0 * (forced.boundary[0] - LOW) / SPAN - 1.0,
                    2.0 * (forced.boundary[1] - LOW) / SPAN - 1.0,
                    2.0 * (forced.boundary[2] - LOW) / SPAN - 1.0,
                    2.0 * (forced.boundary[3] - LOW) / SPAN - 1.0,
                    -observations[0],
                    observations[1],
                ];
                for i in 0..8 {
                    stats.rhs[upper][i] += row[i] * drive;
                    for j in 0..8 {
                        stats.gram[upper][i][j] += row[i] * row[j];
                    }
                }
                stats.y_square[upper] += drive * drive;
                stats.rows[upper] += 1;
                velocity[cell] = v;
            }
            stats.forced_law_attempts += 1;
            match qvi::law_step(&forced, velocity) {
                Ok((next, _)) => forced = next,
                Err(error) => {
                    stats.failure = format!(
                        "{{\"reason\":\"law_step_rejection\",\"sample\":{sample},\"time\":{time},\"error\":\"{error:?}\"}}"
                    );
                    return stats.finish(output_path, scale, started);
                }
            }
            stats.forced_steps += 1;
            stats.lower_error = stats.lower_error.max(lower_error(&forced, &step.state));
            if stats.lower_error > 1e-12 {
                stats.failure = format!(
                    "{{\"reason\":\"lower_state_mismatch\",\"sample\":{sample},\"time\":{time}}}"
                );
                return stats.finish(output_path, scale, started);
            }
            for upper in 0..4 {
                mean_boundary[upper] += 2.0 * (forced.boundary[upper + 4] - LOW) / SPAN - 1.0;
            }
        }
        for upper in 0..4 {
            let actual_mean = mean_boundary[upper] / TICKS as f64;
            let actual_final = 2.0 * (forced.boundary[upper + 4] - LOW) / SPAN - 1.0;
            stats.feature_error = stats
                .feature_error
                .max((actual_mean - original.features[upper] - scale * delta[upper]).abs());
            stats.feature_error = stats.feature_error.max(
                (actual_final - original.features[upper + 4] - scale * delta[upper + 4]).abs(),
            );
        }
        if stats.feature_error > 1e-12 {
            stats.failure =
                format!("{{\"reason\":\"feature_target_mismatch\",\"sample\":{sample}}}");
            return stats.finish(output_path, scale, started);
        }
    }
    stats.finish(output_path, scale, started)
}
