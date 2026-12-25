//! Declared local finite-difference qualification; no model or training data.
use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::reflected_ops::reflected_law_step;
use crate::reflected_ops::Fields;
use crate::reflected_ops::ReflectedStep;
use crate::reverse::reverse_law::law_pullback;
use crate::reverse::reverse_law::StateCotangent;
use crate::reverse::reverse_phase::phase_pullback;
use std::error::Error;
use std::fmt::Write as FmtWrite;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

const STEPS: [f64; 2] = [1e-5, 1e-6];
const TOLERANCE: f64 = 5e-6;

struct Ledger {
    csv: BufWriter<File>,
    checks: usize,
    failures: usize,
    nonfinite_checks: usize,
    maximum_scaled_error: f64,
    maximum_direction_mass: f64,
    minimum_input_probability: f64,
    minimum_input_top_mass: f64,
    maximum_input_mass_error: f64,
    law_attempts: usize,
    law_successes: usize,
    law_pullbacks: usize,
    law_pullback_successes: usize,
    observation_attempts: usize,
    observation_successes: usize,
    phase_pullbacks: usize,
    phase_pullback_successes: usize,
}
impl Ledger {
    fn new(directory: &Path) -> Result<Self, Box<dyn Error>> {
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(directory.join("local_checks.csv"))?;
        let mut csv = BufWriter::new(file);
        writeln!(
            csv,
            "kind,cell,channel,direction,step,analytic,finite_difference,scaled_error,passed"
        )?;
        Ok(Self {
            csv,
            checks: 0,
            failures: 0,
            nonfinite_checks: 0,
            maximum_scaled_error: 0.0,
            maximum_direction_mass: 0.0,
            minimum_input_probability: 1.0,
            minimum_input_top_mass: 1.0,
            maximum_input_mass_error: 0.0,
            law_attempts: 0,
            law_successes: 0,
            law_pullbacks: 0,
            law_pullback_successes: 0,
            observation_attempts: 0,
            observation_successes: 0,
            phase_pullbacks: 0,
            phase_pullback_successes: 0,
        })
    }
    fn law(
        &mut self,
        state: &State,
        velocity: [f64; CELLS],
    ) -> Result<ReflectedStep, Box<dyn Error>> {
        self.inspect(state);
        self.law_attempts += 1;
        let result = reflected_law_step(state, velocity)?;
        self.law_successes += 1;
        Ok(result)
    }
    fn observation(
        &mut self,
        fields: &Fields,
        state: &State,
        cell: usize,
    ) -> Result<[f64; 2], Box<dyn Error>> {
        self.inspect(state);
        self.observation_attempts += 1;
        let result = fields.observations(state, cell)?;
        self.observation_successes += 1;
        Ok(result)
    }
    fn inspect(&mut self, state: &State) {
        for cell in 0..CELLS {
            self.minimum_input_top_mass = self
                .minimum_input_top_mass
                .min(state.active[cell][ACTIVE - 1]);
            self.maximum_input_mass_error = self
                .maximum_input_mass_error
                .max((state.mass(cell) - 1.0).abs());
            for value in state.active[cell].iter().chain(state.age[cell].iter()) {
                self.minimum_input_probability = self.minimum_input_probability.min(*value);
            }
        }
    }
    fn record(
        &mut self,
        prefix: &str,
        step: f64,
        analytic: f64,
        finite_difference: f64,
    ) -> Result<(), Box<dyn Error>> {
        let scaled = (analytic - finite_difference).abs()
            / (1.0 + analytic.abs().max(finite_difference.abs()));
        let finite = analytic.is_finite() && finite_difference.is_finite() && scaled.is_finite();
        let passed = finite && scaled <= TOLERANCE;
        self.checks += 1;
        self.failures += usize::from(!passed);
        self.nonfinite_checks += usize::from(!finite);
        if finite {
            self.maximum_scaled_error = self.maximum_scaled_error.max(scaled);
        }
        writeln!(
            self.csv,
            "{prefix},{step:.17e},{analytic:.17e},{finite_difference:.17e},{scaled:.17e},{passed}"
        )?;
        Ok(())
    }
}

fn base_state() -> State {
    let mut state = State {
        boundary: [-0.40, -0.36, -0.32, -0.28, -0.24, -0.20, -0.16, -0.12],
        active: [[0.0; ACTIVE]; CELLS],
        age: [[0.0; AGE]; CELLS],
        escape: [0.0; CELLS],
    };
    for cell in 0..CELLS {
        for j in 0..ACTIVE - 1 {
            state.active[cell][j] = 0.4 * (j + 1) as f64 / 780.0;
        }
        state.active[cell][ACTIVE - 1] = 0.4;
        for j in 0..AGE {
            state.age[cell][j] = 0.2 * (j + 1) as f64 / 36.0;
        }
    }
    state
}

fn direction(index: usize) -> (StateCotangent, [f64; CELLS]) {
    let mut direction = StateCotangent::zero();
    let mut velocity = [0.0_f64; CELLS];
    let order = [39, 40]
        .into_iter()
        .chain(0..39)
        .chain(41..48)
        .collect::<Vec<_>>();
    for cell in 0..CELLS {
        direction.boundary[cell] = 0.02 * ((index + 1) as f64 * (cell + 1) as f64 * 0.43).sin();
        velocity[cell] = 0.025 * ((index + 1) as f64 * (cell + 1) as f64 * 0.37).cos();
        let mut flat = [0.0_f64; ACTIVE + AGE];
        for pair in 0..24 {
            let value =
                0.01 * ((index + 1) as f64 * (pair + 1) as f64 * 0.23 + cell as f64 * 0.31).sin();
            flat[order[2 * pair]] = value;
            flat[order[2 * pair + 1]] = -value;
        }
        direction.active[cell].copy_from_slice(&flat[..ACTIVE]);
        direction.age[cell].copy_from_slice(&flat[ACTIVE..]);
    }
    (direction, velocity)
}

fn shifted(state: &State, direction: &StateCotangent, scale: f64) -> State {
    let mut result = state.clone();
    for cell in 0..CELLS {
        result.boundary[cell] += scale * direction.boundary[cell];
        for j in 0..ACTIVE {
            result.active[cell][j] += scale * direction.active[cell][j];
        }
        for j in 0..AGE {
            result.age[cell][j] += scale * direction.age[cell][j];
        }
    }
    result
}

fn dot(
    seed: &StateCotangent,
    boundary: &[f64; CELLS],
    active: &[[f64; ACTIVE]; CELLS],
    age: &[[f64; AGE]; CELLS],
) -> f64 {
    let mut value = 0.0_f64;
    for cell in 0..CELLS {
        value += seed.boundary[cell] * boundary[cell];
        for j in 0..ACTIVE {
            value += seed.active[cell][j] * active[cell][j];
        }
        for j in 0..AGE {
            value += seed.age[cell][j] * age[cell][j];
        }
    }
    value
}

fn evaluate(ledger: &mut Ledger) -> Result<(), Box<dyn Error>> {
    let state = base_state();
    let velocity: [f64; CELLS] = std::array::from_fn(|cell| 0.08 * ((cell + 1) as f64 * 0.7).sin());
    let mut seed = StateCotangent::zero();
    for cell in 0..CELLS {
        seed.boundary[cell] = ((cell + 1) as f64 * 0.41).cos();
        for j in 0..ACTIVE {
            seed.active[cell][j] =
                ((1 + cell * ACTIVE + j) as f64 * 0.17).sin() + 0.1 * j as f64 / ACTIVE as f64;
        }
        for j in 0..AGE {
            seed.age[cell][j] = ((1 + cell * AGE + j) as f64 * 0.29).cos();
        }
    }
    let primal = ledger.law(&state, velocity)?;
    ledger.law_pullbacks += 1;
    let (previous, velocity_bar) = law_pullback(&state, &primal.state, &velocity, &seed)?;
    ledger.law_pullback_successes += 1;
    for index in 0..3 {
        let (direction, dv) = direction(index);
        for cell in 0..CELLS {
            let mass = direction.active[cell].iter().sum::<f64>()
                + direction.age[cell].iter().sum::<f64>();
            ledger.maximum_direction_mass = ledger.maximum_direction_mass.max(mass.abs());
        }
        let analytic = dot(
            &previous,
            &direction.boundary,
            &direction.active,
            &direction.age,
        ) + velocity_bar
            .iter()
            .zip(dv)
            .map(|(bar, value)| bar * value)
            .sum::<f64>();
        for step in STEPS {
            let plus_velocity = std::array::from_fn(|cell| velocity[cell] + step * dv[cell]);
            let minus_velocity = std::array::from_fn(|cell| velocity[cell] - step * dv[cell]);
            let plus = ledger.law(&shifted(&state, &direction, step), plus_velocity)?;
            let minus = ledger.law(&shifted(&state, &direction, -step), minus_velocity)?;
            let high = dot(
                &seed,
                &plus.state.boundary,
                &plus.state.active,
                &plus.state.age,
            );
            let low = dot(
                &seed,
                &minus.state.boundary,
                &minus.state.active,
                &minus.state.age,
            );
            ledger.record(
                &format!("law,-1,-1,{index}"),
                step,
                analytic,
                (high - low) / (2.0 * step),
            )?;
        }
    }
    let fields = Fields::new()?;
    for cell in 0..CELLS {
        for channel in 0..2 {
            let mut seed = [0.0_f64; 2];
            seed[channel] = 1.0;
            ledger.phase_pullbacks += 1;
            let pullback = phase_pullback(&fields, &state, cell, seed)?;
            ledger.phase_pullback_successes += 1;
            for index in 0..4 {
                let mut perturbation = StateCotangent::zero();
                if index == 0 {
                    perturbation.boundary[cell] = 1.0;
                } else {
                    let (probability, _) = direction(index - 1);
                    perturbation.active[cell] = probability.active[cell];
                    perturbation.age[cell] = probability.age[cell];
                }
                let analytic = pullback.boundary * perturbation.boundary[cell]
                    + pullback
                        .active
                        .iter()
                        .zip(perturbation.active[cell])
                        .map(|(bar, value)| bar * value)
                        .sum::<f64>()
                    + pullback
                        .age
                        .iter()
                        .zip(perturbation.age[cell])
                        .map(|(bar, value)| bar * value)
                        .sum::<f64>();
                for step in STEPS {
                    let plus =
                        ledger.observation(&fields, &shifted(&state, &perturbation, step), cell)?;
                    let minus = ledger.observation(
                        &fields,
                        &shifted(&state, &perturbation, -step),
                        cell,
                    )?;
                    ledger.record(
                        &format!("phase,{cell},{channel},{index}"),
                        step,
                        analytic,
                        (plus[channel] - minus[channel]) / (2.0 * step),
                    )?;
                }
            }
        }
    }
    Ok(())
}

fn quoted(value: &str) -> String {
    let mut result = String::from("\"");
    for character in value.chars() {
        match character {
            '\\' => result.push_str("\\\\"),
            '"' => result.push_str("\\\""),
            '\n' => result.push_str("\\n"),
            '\r' => result.push_str("\\r"),
            '\t' => result.push_str("\\t"),
            control if control < ' ' => {
                let _ = write!(result, "\\u{:04x}", control as u32);
            }
            other => result.push(other),
        }
    }
    result.push('"');
    result
}

/// Save every local comparison and a summary; this function performs no training.
pub fn run(output_dir: &Path) -> Result<(String, bool), Box<dyn Error>> {
    let started = Instant::now();
    let mut ledger = Ledger::new(output_dir)?;
    let failure = evaluate(&mut ledger).err().map(|error| error.to_string());
    ledger.csv.flush()?;
    let completed = failure.is_none();
    let counts_passed = ledger.checks == 134
        && ledger.law_attempts == 13
        && ledger.law_successes == 13
        && ledger.law_pullbacks == 1
        && ledger.law_pullback_successes == 1
        && ledger.observation_attempts == 256
        && ledger.observation_successes == 256
        && ledger.phase_pullbacks == 16
        && ledger.phase_pullback_successes == 16;
    let invariants_passed = ledger.maximum_direction_mass <= 1e-14
        && ledger.minimum_input_probability > 0.0
        && ledger.minimum_input_top_mass >= 0.35
        && ledger.maximum_input_mass_error <= 1e-12;
    let passed = completed && counts_passed && invariants_passed && ledger.failures == 0;
    let elapsed = started.elapsed().as_secs_f64();
    let failure_json = failure
        .as_deref()
        .map(quoted)
        .unwrap_or_else(|| "null".to_owned());
    let mut summary = String::from("{\"schema\":\"hepta.hcsn.reflected-network.local-checks.v1\"");
    write!(
        summary,
        ",\"passed\":{passed},\"completed\":{completed},\"counts_passed\":{counts_passed},\"invariants_passed\":{invariants_passed},\"failure\":{failure_json},\"tolerance\":{TOLERANCE:.17e}"
    )?;
    write!(
        summary,
        ",\"checks\":{},\"failures\":{},\"nonfinite_checks\":{},\"maximum_scaled_error\":{:.17e}",
        ledger.checks, ledger.failures, ledger.nonfinite_checks, ledger.maximum_scaled_error
    )?;
    write!(
        summary,
        ",\"maximum_direction_mass\":{:.17e},\"minimum_input_probability\":{:.17e},\"minimum_input_top_mass\":{:.17e},\"maximum_input_mass_error\":{:.17e}",
        ledger.maximum_direction_mass,
        ledger.minimum_input_probability,
        ledger.minimum_input_top_mass,
        ledger.maximum_input_mass_error
    )?;
    write!(
        summary,
        ",\"law_forward_attempts\":{},\"law_forward_successes\":{},\"law_pullback_attempts\":{},\"law_pullback_successes\":{}",
        ledger.law_attempts,
        ledger.law_successes,
        ledger.law_pullbacks,
        ledger.law_pullback_successes
    )?;
    write!(
        summary,
        ",\"phase_observation_attempts\":{},\"phase_observation_successes\":{},\"phase_pullback_attempts\":{},\"phase_pullback_successes\":{}",
        ledger.observation_attempts,
        ledger.observation_successes,
        ledger.phase_pullbacks,
        ledger.phase_pullback_successes
    )?;
    write!(
        summary,
        ",\"elapsed_seconds_before_summary_write\":{elapsed:.17e}"
    )?;
    summary.push('}');
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("local_checks_summary.json"))?;
    writeln!(file, "{summary}")?;
    Ok((summary, passed))
}
