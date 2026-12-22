//! Reflected-profile inverse-force proposal, with no body JVP or VJP calls.
#[path = "direct_solver.rs"]
mod solver;
#[path = "direct_targets.rs"]
mod targets;

use crate::coordinates::Effective;
use crate::coordinates::GAIN_MIN;
use crate::coordinates::{self};
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::HIGH;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::RELAXATION;
use crate::hcsn_qvi::SPAN;
use crate::network::Forward;
use crate::network::Network;
use crate::network::{self};
use crate::reflected_ops::reflected_law_step;
use solver::array;
use solver::number;
use solver::quote;
use solver::Moments;
use solver::SolveCounts;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;
use targets::Head;
use targets::TargetCounts;
use targets::Templates;
use targets::TICKS;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const BATCH: usize = 32;
const STATE_ERROR_LIMIT: f64 = 1e-12;

pub struct Proposal {
    pub direction: Effective,
    pub usable: bool,
    pub reason: String,
    pub counters_json: String,
}

pub(super) enum Failure {
    Infeasible(String),
    Invariant(String),
}

#[derive(Default)]
struct Work {
    cached_primals_received: usize,
    targets: TargetCounts,
    regression: SolveCounts,
    moments: [Moments; 4],
    initial_attempts: usize,
    initial_completed: usize,
    phase_attempts: usize,
    phase_completed: usize,
    law_attempts: usize,
    law_completed: usize,
    forced_examples: usize,
    regression_cells: usize,
    lower_error: f64,
    feature_error: f64,
    returned_upper_mass: f64,
    forced_records: Vec<String>,
    regression_records: Vec<String>,
    collocation_rows: Vec<[f64; 9]>,
}
impl Work {
    fn counters(&self) -> String {
        format!(concat!("{{\"additional_task_forwards\":0,\"cached_retained_primals_received\":{},",
            "\"body_vjp_calls\":0,\"body_jvp_calls\":0,\"initial_state_attempts\":{},",
            "\"initial_state_completed\":{},\"targets\":{},\"forced_phase_attempts\":{},",
            "\"forced_phase_completed\":{},\"forced_law_attempts\":{},\"forced_steps\":{},",
            "\"forced_examples_completed\":{},\"regression_cells_attempted\":{},",
            "\"collocation_rows_per_cell\":{:?},\"finite_design_drive_rows_retained\":{},\"ridge_solves\":{}}}"),
            self.cached_primals_received, self.initial_attempts, self.initial_completed, self.targets.json(),
            self.phase_attempts, self.phase_completed, self.law_attempts, self.law_completed,
            self.forced_examples, self.regression_cells,
            self.moments.each_ref().map(|cell| cell.rows), self.collocation_rows.len(), self.regression.json())
    }
}

fn lower_error(left: &State, right: &State) -> f64 {
    let mut error = 0.0_f64;
    for cell in 0..4 {
        error = error
            .max((left.boundary[cell] - right.boundary[cell]).abs())
            .max((left.escape[cell] - right.escape[cell]).abs());
        for (x, y) in left.active[cell]
            .iter()
            .chain(left.age[cell].iter())
            .zip(right.active[cell].iter().chain(right.age[cell].iter()))
        {
            error = error.max((x - y).abs());
        }
    }
    error
}

fn force_example(
    net: &Network,
    initial: &State,
    primal: &Forward,
    delta: &[f64; 8],
    shape: &Templates,
    position: usize,
    work: &mut Work,
) -> std::result::Result<(), Failure> {
    let mut forced = initial.clone();
    let mut mean = [0.0; 4];
    let mut minimum_q = f64::INFINITY;
    let mut maximum_q = f64::NEG_INFINITY;
    for time in 0..TICKS {
        let original = &primal.trace[time];
        let mut velocity = original.velocity;
        for upper in 0..4 {
            let cell = upper + 4;
            let desired = original.state.boundary[cell] + shape.displacement(delta, time, upper);
            let v = (desired - forced.boundary[cell]) / DT;
            let q = (forced.boundary[cell] + v / RELAXATION - LOW) / SPAN;
            if !desired.is_finite()
                || !v.is_finite()
                || !q.is_finite()
                || !(LOW..=HIGH).contains(&desired)
                || v.abs() > RELAXATION * SPAN
                || q <= 0.0
                || q >= 1.0
            {
                return Err(Failure::Infeasible(format!("forced target rejected: example={position},time={time},cell={cell},b={desired},v={v},q={q}")));
            }
            let drive = q.ln() - (-q).ln_1p();
            work.phase_attempts += 1;
            let observations = net
                .fields()
                .observations(&forced, cell)
                .map_err(|error| Failure::Invariant(format!("forced phase rejected: {error}")))?;
            work.phase_completed += 1;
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
            if !drive.is_finite() || row.iter().any(|x| !x.is_finite()) {
                return Err(Failure::Invariant(
                    "nonfinite forced regression row".to_owned(),
                ));
            }
            work.moments[upper].add(&row, drive);
            work.collocation_rows
                .push(std::array::from_fn(|j| if j < 8 { row[j] } else { drive }));
            velocity[cell] = v;
            minimum_q = minimum_q.min(q);
            maximum_q = maximum_q.max(q);
        }
        work.law_attempts += 1;
        let next = reflected_law_step(&forced, velocity).map_err(|error| {
            Failure::Invariant(format!("forced reflected law rejected: {error}"))
        })?;
        work.law_completed += 1;
        work.returned_upper_mass += next.returned_upper.iter().sum::<f64>();
        forced = next.state;
        work.lower_error = work.lower_error.max(lower_error(&forced, &original.state));
        if work.lower_error > STATE_ERROR_LIMIT {
            return Err(Failure::Invariant(format!(
                "forced lower-state mismatch: example={position},time={time}"
            )));
        }
        for upper in 0..4 {
            mean[upper] += 2.0 * (forced.boundary[upper + 4] - LOW) / SPAN - 1.0;
        }
    }
    let actual: [f64; 8] = std::array::from_fn(|j| {
        if j < 4 {
            mean[j] / TICKS as f64
        } else {
            2.0 * (forced.boundary[j] - LOW) / SPAN - 1.0
        }
    });
    for j in 0..8 {
        work.feature_error = work
            .feature_error
            .max((actual[j] - primal.features[j] - delta[j]).abs());
    }
    work.forced_records.push(format!(
        concat!(
            "{{\"position\":{},\"actual_features\":{},",
            "\"baseline_features\":{},\"target_displacement\":{},\"q_min\":{},\"q_max\":{}}}"
        ),
        position,
        array(&actual),
        array(&primal.features),
        array(delta),
        minimum_q,
        maximum_q
    ));
    if work.feature_error > STATE_ERROR_LIMIT {
        return Err(Failure::Invariant(format!(
            "forced mean/final feature mismatch: example={position}"
        )));
    }
    work.forced_examples += 1;
    Ok(())
}

fn generate(
    net: &Network,
    current: &Effective,
    labels: &[usize],
    primals: &[Forward],
    work: &mut Work,
) -> std::result::Result<Effective, Failure> {
    work.initial_attempts += 1;
    let initial = net
        .initial_state()
        .map_err(|error| Failure::Invariant(format!("initial state rejected: {error}")))?;
    work.initial_completed += 1;
    let shape = Templates::new();
    let head = Head::new(net, &mut work.targets).map_err(Failure::Infeasible)?;
    let mut deltas = Vec::with_capacity(BATCH);
    // Complete reachability before any forced population-law evaluation.
    for (position, primal) in primals.iter().enumerate() {
        deltas.push(head.target(
            primal,
            &initial,
            labels[position],
            &shape,
            &mut work.targets,
        )?);
    }
    for (position, primal) in primals.iter().enumerate() {
        force_example(
            net,
            &initial,
            primal,
            &deltas[position],
            &shape,
            position,
            work,
        )?;
    }
    if work.moments.iter().any(|cell| cell.rows != BATCH * TICKS) {
        return Err(Failure::Invariant(
            "incomplete collocation cannot enter regression".to_owned(),
        ));
    }
    let mut fitted = [[0.0; 8]; 4];
    let mut successful = true;
    for upper in 0..4 {
        work.regression_cells += 1;
        let result = solver::fit_cell(&work.moments[upper], &current[upper], &mut work.regression);
        work.regression_records.push(result.json);
        if let Some(coefficients) = result.coefficients {
            fitted[upper] = coefficients;
        } else {
            successful = false;
        }
    }
    if !successful {
        return Err(Failure::Infeasible(
            "at least one upper cell has no KKT-valid ridge solution".to_owned(),
        ));
    }
    let direction: Effective =
        std::array::from_fn(|upper| std::array::from_fn(|j| fitted[upper][j] - current[upper][j]));
    if direction.iter().flatten().any(|x| !x.is_finite()) {
        return Err(Failure::Infeasible(
            "nonfinite effective coefficient proposal".to_owned(),
        ));
    }
    Ok(direction)
}

/// Produce an unscaled coefficient direction from the driver's 32 cached primals.
/// Task forwards, common direction capping, eight probes and selection stay in the driver.
pub fn propose(
    net: &Network,
    current: &Effective,
    labels: &[usize],
    primals: &[network::Forward],
    out: &Path,
) -> Result<Proposal> {
    let started = Instant::now();
    let anchor_feasible = coordinates::validate(current).is_ok();
    let checked = (|| -> Result<()> {
        coordinates::validate(current)?;
        let actual = coordinates::extract(net.parameters())?;
        if labels.len() != BATCH
            || primals.len() != BATCH
            || labels.iter().any(|label| *label >= 10)
            || primals
                .iter()
                .any(|primal| primal.profile != network::PROFILE || primal.trace.len() != TICKS)
            || actual
                .iter()
                .flatten()
                .zip(current.iter().flatten())
                .any(|(a, b)| a.to_bits() != b.to_bits())
        {
            return Err("direct API requires 32 matching reflected primals, labels and current effective coefficients".into());
        }
        Ok(())
    })();
    let mut work = Work {
        cached_primals_received: primals.len(),
        ..Work::default()
    };
    let outcome = match checked {
        Ok(()) => generate(net, current, labels, primals, &mut work),
        Err(error) => Err(Failure::Invariant(error.to_string())),
    };
    let (direction, usable, fatal, reason) = match outcome {
        Ok(direction) => (
            direction,
            true,
            false,
            "current-anchor constrained inverse-force proposal completed".to_owned(),
        ),
        Err(Failure::Infeasible(reason)) => ([[0.0; 8]; 4], false, false, reason),
        Err(Failure::Invariant(reason)) => ([[0.0; 8]; 4], false, true, reason),
    };
    let binary_started = Instant::now();
    write_rows(&out.join("Q_ROWS.f64le"), &work.targets.q_rows)?;
    write_rows(&out.join("COLLOCATION_ROWS.f64le"), &work.collocation_rows)?;
    std::fs::write(out.join("EVIDENCE_ROWS.json"), format!(concat!(
        "{{\"schema\":\"hepta.reflected-comparison.direct-row-evidence.v1\",",
        "\"scalar_encoding\":\"IEEE754 binary64 little-endian; no header\",",
        "\"order\":\"example outermost, time middle, upper cell innermost; zero-based\",",
        "\"upper_cells\":[4,5,6,7],\"steps_per_example\":80,\"expected_full_rows\":10240,",
        "\"q_rows\":{{\"file\":\"Q_ROWS.f64le\",\"width\":2,\"columns\":[\"q0\",\"delta_q\"],\"rows\":{},",
        "\"scope\":\"Valid q0 and finite delta_q prefix; failed constraint attempts can exceed this count\"}},",
        "\"collocation_rows\":{{\"file\":\"COLLOCATION_ROWS.f64le\",\"width\":9,\"rows\":{},",
        "\"columns\":[\"1\",\"self\",\"lower0\",\"lower1\",\"lower2\",\"lower3\",\"negative_Call\",\"Risk\",\"drive\"],",
        "\"scope\":\"Finite design/drive prefix, including rows produced before any subsequently rejected law step\"}},",
        "\"partial_prefix_semantics\":true,\"binary_write_seconds\":{}}}"),
        work.targets.q_rows.len(), work.collocation_rows.len(), binary_started.elapsed().as_secs_f64()))?;
    std::fs::write(
        out.join("TARGETS.json"),
        format!(
            concat!("{{\"profile\":{},",
        "\"lambda_f\":1,\"feature_infinity_cap\":0.02,\"trajectory_scale\":1,",
        "\"output_error\":\"analytic e_y-softmax; no body VJP/JVP\",",
        "\"numeric_scope\":\"binary64 diagnostics; no interval or free-rollout descent claim\",",
        "\"examples\":[{}]}}"),
            quote(network::PROFILE),
            work.targets.records.join(",")
        ),
    )?;
    std::fs::write(
        out.join("COLLOCATION.json"),
        format!(
            concat!(
                "{{\"profile\":{},",
                "\"maximum_lower_state_error\":{},\"maximum_mean_final_feature_error\":{},",
                "\"returned_upper_mass_sum\":{},\"cells\":[{}],\"examples\":[{}]}}"
            ),
            quote(network::PROFILE),
            number(work.lower_error),
            number(work.feature_error),
            number(work.returned_upper_mass),
            work.moments
                .iter()
                .map(Moments::json)
                .collect::<Vec<_>>()
                .join(","),
            work.forced_records.join(",")
        ),
    )?;
    std::fs::write(
        out.join("REGRESSION.json"),
        format!(
            concat!(
                "{{\"lambda_drive\":1,",
                "\"anchor\":\"current effective coefficients\",\"current_anchor_feasible\":{},",
                "\"absolute_gain_floor\":{},\"cells\":[{}]}}"
            ),
            anchor_feasible,
            GAIN_MIN,
            work.regression_records.join(",")
        ),
    )?;
    let counts = work.counters();
    let direction_json = format!(
        "[{}]",
        direction
            .iter()
            .map(|row| array(row))
            .collect::<Vec<_>>()
            .join(",")
    );
    std::fs::write(out.join("DIRECT_SUMMARY.json"), format!(concat!("{{\"schema\":",
        "\"hepta.reflected-comparison.direct.v1\",\"usable\":{},\"fatal_invariant_failure\":{},\"reason\":{},",
        "\"uncapped_effective_direction\":{},\"counters\":{},\"seconds_before_summary_write\":{}}}"),
        usable, fatal, quote(&reason), direction_json, counts, started.elapsed().as_secs_f64()))?;
    let counters_json = format!(
        "{{\"operations\":{counts},\"seconds_including_diagnostic_writes\":{}}}",
        started.elapsed().as_secs_f64()
    );
    if fatal {
        return Err(
            format!("direct invariant failure; partial diagnostics saved: {reason}").into(),
        );
    }
    Ok(Proposal {
        direction,
        usable,
        reason,
        counters_json,
    })
}

fn write_rows<const WIDTH: usize>(path: &Path, rows: &[[f64; WIDTH]]) -> Result<()> {
    let mut writer = BufWriter::new(std::fs::File::create(path)?);
    for row in rows {
        for value in row {
            writer.write_all(&value.to_le_bytes())?;
        }
    }
    writer.flush()?;
    Ok(())
}
