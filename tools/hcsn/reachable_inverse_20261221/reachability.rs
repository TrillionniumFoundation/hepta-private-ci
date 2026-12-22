//! Forward-only reachability contraction before the unchanged v2 worker.
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../qvi_sensitivity_20261221/training_common.rs"]
mod training_common;

use hcsn_qvi::Model;
use hcsn_qvi::TraceMode;
use hcsn_qvi::DT;
use hcsn_qvi::HIGH;
use hcsn_qvi::LOW;
use hcsn_qvi::PARAMETERS;
use hcsn_qvi::RELAXATION;
use hcsn_qvi::SPAN;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

// Shared unused pilot helpers require aliases, but no derivative module is imported.
const BODY: usize = 76;
const K: usize = 4;
const EXAMPLES: usize = 1495;
const FIT: usize = 5999;
const PANEL: usize = 256;
const TICKS: usize = 80;
const SCALES: [f64; 4] = [1.0, 0.5, 0.25, 0.125];
type Basis = [[f64; PARAMETERS]; K];
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn panel_index(position: usize) -> usize {
    (37 * position + 17) % 1000
}
fn number(value: f64) -> String {
    if value.is_finite() {
        value.to_string()
    } else {
        "null".to_owned()
    }
}
fn array(values: &[f64]) -> String {
    format!(
        "[{}]",
        values
            .iter()
            .map(|&x| number(x))
            .collect::<Vec<_>>()
            .join(",")
    )
}
fn quote(value: &str) -> String {
    format!(
        "\"{}\"",
        value
            .replace('\\', "\\\\")
            .replace('"', "\\\"")
            .replace('\n', "\\n")
            .replace('\r', "\\r")
            .replace('\t', "\\t")
    )
}

#[derive(Default)]
struct Accounting {
    attempts: usize,
    forwards: usize,
    constraints: usize,
    replay: usize,
    records: Vec<String>,
    adjusted: Vec<[f64; 8]>,
    failure: Option<String>,
}
impl Accounting {
    fn finish(&self, stats_path: &Path, delta_path: &Path, started: Instant) -> Result<String> {
        let feasible = self.failure.is_none();
        if feasible {
            let mut writer = std::io::BufWriter::new(std::fs::File::create(delta_path)?);
            for (position, delta) in self.adjusted.iter().enumerate() {
                write!(writer, "{}", panel_index(position))?;
                for value in delta {
                    write!(writer, ",{value:.17e}")?;
                }
                writeln!(writer)?;
            }
            writer.flush()?;
        }
        let failure = self.failure.as_deref().unwrap_or("null");
        let summary = format!(
            concat!(
                "\"operation\":\"reachability\",\"feasible\":{},\"failure\":{},",
                "\"retained_forward_examples\":{},\"omitted_forward_examples\":0,",
                "\"reachability_forward_attempts\":{},\"reachability_constraint_rows\":{},\"reachability_replay_rows\":{},",
                "\"completed_examples\":{},\"forced_steps\":0,\"forced_law_attempts\":0,\"forced_phase_calls\":0"
            ),
            feasible,
            failure,
            self.forwards,
            self.attempts,
            self.constraints,
            self.replay,
            self.adjusted.len()
        );
        std::fs::write(
            stats_path,
            format!(
                "{{{summary},\"examples\":[{}],\"native_seconds_before_stats_write\":{}}}",
                self.records.join(","),
                started.elapsed().as_secs_f64()
            ),
        )?;
        Ok(format!(
            "{{{summary},\"native_seconds\":{}}}",
            started.elapsed().as_secs_f64()
        ))
    }
}

fn load_deltas(path: &Path) -> Result<Vec<[f64; 8]>> {
    let mut result = Vec::new();
    for (position, line) in std::fs::read_to_string(path)?.lines().enumerate() {
        let fields: Vec<_> = line.split(',').collect();
        if fields.len() != 9 || fields[0].parse::<usize>()? != panel_index(position) {
            return Err("target file does not match registered panel".into());
        }
        let mut delta = [0.0_f64; 8];
        for j in 0..8 {
            delta[j] = fields[j + 1].parse()?;
        }
        if delta
            .iter()
            .any(|x| !x.is_finite() || x.abs() > 0.02 + 1e-14)
        {
            return Err("invalid capped feature displacement".into());
        }
        result.push(delta);
    }
    if result.len() != PANEL {
        return Err("wrong target panel length".into());
    }
    Ok(result)
}

fn reachability(
    model_path: &Path,
    input_path: &Path,
    delta_path: &Path,
    adjusted_path: &Path,
    stats_path: &Path,
) -> Result<String> {
    let started = Instant::now();
    let model = Model::decode(&std::fs::read(model_path)?)?;
    let data = training_common::load_data(input_path, FIT)?;
    let deltas = load_deltas(delta_path)?;
    let initial = model.initial_state()?;
    let u: [f64; TICKS] = std::array::from_fn(|t| (t + 1) as f64 / TICKS as f64);
    let mean_u = u.iter().sum::<f64>() / TICKS as f64;
    let mean_shape = u.iter().map(|x| x * (1.0 - x)).sum::<f64>() / TICKS as f64;
    let phi = u.map(|x| x * (1.0 - x) / mean_shape);
    let psi: [f64; TICKS] = std::array::from_fn(|t| u[t] - mean_u * phi[t]);
    let mut accounting = Accounting::default();
    for (position, delta) in deltas.iter().enumerate() {
        let sample = panel_index(position);
        accounting.attempts += 1;
        let original = match model.forward(&data.inputs[sample], TraceMode::Retain) {
            Ok(output) => output,
            Err(error) => {
                accounting.failure = Some(format!(
                    "{{\"reason\":\"original_forward_rejection\",\"sample\":{sample},\"error\":{}}}",
                    quote(&format!("{error:?}"))
                ));
                return accounting.finish(stats_path, adjusted_path, started);
            }
        };
        accounting.forwards += 1;
        if original.trace.len() != TICKS {
            accounting.failure = Some(format!(
                "{{\"reason\":\"unexpected_trace_length\",\"sample\":{sample}}}"
            ));
            return accounting.finish(stats_path, adjusted_path, started);
        }
        let mut q0 = [[0.0; 4]; TICKS];
        let mut dq = [[0.0; 4]; TICKS];
        let mut bound = f64::INFINITY;
        let mut limiting = "null".to_owned();
        let mut q0_min = f64::INFINITY;
        let mut q0_max = f64::NEG_INFINITY;
        for time in 0..TICKS {
            for upper in 0..4 {
                accounting.constraints += 1;
                let cell = upper + 4;
                let old = if time == 0 {
                    initial.boundary[cell]
                } else {
                    original.trace[time - 1].state.boundary[cell]
                };
                let original_q =
                    (old + original.trace[time].velocity[cell] / RELAXATION - LOW) / SPAN;
                if !original_q.is_finite() || original_q <= 0.0 || original_q >= 1.0 {
                    accounting.failure = Some(format!(
                        "{{\"reason\":\"original_q_not_strict\",\"sample\":{sample},\"time\":{time},\"cell\":{cell},\"q0\":{}}}",
                        number(original_q)
                    ));
                    return accounting.finish(stats_path, adjusted_path, started);
                }
                let next_delta =
                    SPAN / 2.0 * (delta[upper] * phi[time] + delta[upper + 4] * psi[time]);
                let old_delta = if time == 0 {
                    0.0
                } else {
                    SPAN / 2.0 * (delta[upper] * phi[time - 1] + delta[upper + 4] * psi[time - 1])
                };
                let delta_q = (old_delta + (next_delta - old_delta) / (RELAXATION * DT)) / SPAN;
                if !delta_q.is_finite() {
                    accounting.failure = Some(format!(
                        "{{\"reason\":\"nonfinite_delta_q\",\"sample\":{sample},\"time\":{time},\"cell\":{cell}}}"
                    ));
                    return accounting.finish(stats_path, adjusted_path, started);
                }
                q0[time][upper] = original_q;
                dq[time][upper] = delta_q;
                q0_min = q0_min.min(original_q);
                q0_max = q0_max.max(original_q);
                let (ratio, constraint) = if delta_q > 0.0 {
                    ((1.0 - original_q) / delta_q, "upper")
                } else if delta_q < 0.0 {
                    (-original_q / delta_q, "lower")
                } else {
                    (f64::INFINITY, "none")
                };
                if ratio < bound {
                    bound = ratio;
                    limiting = format!(
                        "{{\"sample\":{sample},\"time\":{time},\"cell\":{cell},\"constraint\":\"{constraint}\",\"q0\":{original_q},\"delta_q\":{delta_q},\"bound\":{ratio}}}"
                    );
                }
            }
        }
        // Infinity has no finite restricting row. A beta underflow is never floored.
        let beta = (0.5 * bound).min(1.0);
        let adjusted = delta.map(|x| beta * x);
        let mut q_min = [f64::INFINITY; 4];
        let mut q_max = [f64::NEG_INFINITY; 4];
        let mut velocity_max = [0.0_f64; 4];
        let mut affine_error = [0.0_f64; 4];
        let mut half_slack_shortfall = [0.0_f64; 4];
        for (scale_index, scale) in SCALES.iter().copied().enumerate() {
            let mut current: [f64; 4] = std::array::from_fn(|upper| initial.boundary[upper + 4]);
            for time in 0..TICKS {
                for upper in 0..4 {
                    accounting.replay += 1;
                    let cell = upper + 4;
                    // Same arithmetic ordering as the sealed v2 collocation worker.
                    let desired = original.trace[time].state.boundary[cell]
                        + SPAN / 2.0
                            * scale
                            * (adjusted[upper] * phi[time] + adjusted[upper + 4] * psi[time]);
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
                        accounting.failure = Some(format!(
                            concat!(
                                "{{\"reason\":\"contracted_target_not_strict\",\"sample\":{},\"time\":{},\"cell\":{},",
                                "\"scale\":{},\"beta\":{},\"desired_b\":{},\"velocity\":{},\"q\":{}}}"
                            ),
                            sample,
                            time,
                            cell,
                            scale,
                            beta,
                            number(desired),
                            number(velocity),
                            number(q)
                        ));
                        accounting.records.push(format!(
                            "{{\"sample\":{sample},\"beta\":{beta},\"bound\":{},\"limiting\":{limiting},\"complete\":false}}", number(bound)));
                        return accounting.finish(stats_path, adjusted_path, started);
                    }
                    q_min[scale_index] = q_min[scale_index].min(q);
                    q_max[scale_index] = q_max[scale_index].max(q);
                    velocity_max[scale_index] = velocity_max[scale_index].max(velocity.abs());
                    affine_error[scale_index] = affine_error[scale_index]
                        .max((q - (q0[time][upper] + scale * beta * dq[time][upper])).abs());
                    half_slack_shortfall[scale_index] = half_slack_shortfall[scale_index]
                        .max(0.5 * q0[time][upper] - q)
                        .max(0.5 * (1.0 - q0[time][upper]) - (1.0 - q));
                    current[upper] += DT * velocity;
                }
            }
        }
        let margin: [f64; 4] = std::array::from_fn(|j| q_min[j].min(1.0 - q_max[j]));
        accounting.records.push(format!(concat!(
            "{{\"sample\":{},\"beta\":{},\"beta_zero\":{},\"bound\":{},\"limiting\":{},\"complete\":true,",
            "\"original_q_min\":{},\"original_q_max\":{},\"scales\":{:?},\"actual_q_min\":{},\"actual_q_max\":{},",
            "\"actual_q_margin\":{},\"maximum_abs_velocity\":{},\"maximum_affine_q_discrepancy\":{},\"maximum_half_slack_shortfall\":{}}}"),
            sample, beta, beta == 0.0, number(bound), limiting, q0_min, q0_max, SCALES,
            array(&q_min), array(&q_max), array(&margin), array(&velocity_max), array(&affine_error), array(&half_slack_shortfall)));
        accounting.adjusted.push(adjusted);
    }
    accounting.finish(stats_path, adjusted_path, started)
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 7 || args[1] != "reachability" {
        return Err("usage: reachability reachability model fit_inputs raw_deltas adjusted_deltas stats_json".into());
    }
    println!(
        "{}",
        reachability(
            Path::new(&args[2]),
            Path::new(&args[3]),
            Path::new(&args[4]),
            Path::new(&args[5]),
            Path::new(&args[6])
        )?
    );
    Ok(())
}
