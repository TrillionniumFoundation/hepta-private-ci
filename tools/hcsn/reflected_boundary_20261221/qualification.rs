//! Numeric qualification only: no checkpoint, data set, training, or controller.
#![forbid(unsafe_code)]

#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
mod reflected_ops;

use hcsn_qvi::State;
use hcsn_qvi::ACTIVE;
use hcsn_qvi::AGE;
use hcsn_qvi::CELLS;
use hcsn_qvi::DT;
use hcsn_qvi::HIGH;
use hcsn_qvi::LOW;
use hcsn_qvi::RESET;
use hcsn_qvi::SPACING;
use reflected_ops::reflected_law_step;
use reflected_ops::Fields;
use reflected_ops::PROFILE;
use std::error::Error;
use std::time::Instant;

const B_VALUES: [f64; 5] = [-0.45, -0.35, -0.25, -0.15, -0.05];
const Y_VALUES: [f64; 11] = [
    0.0, 1e-12, 1e-8, 0.005, 0.025, 0.25, 0.45, 0.65, 1.0, 1.975, 2.0,
];
const SCHEMA: &str = "hepta.hcsn.reflected-boundary.native-qualification.v1";

fn initial_state(boundary: f64) -> Result<State, Box<dyn Error>> {
    if !boundary.is_finite() || !(LOW..=HIGH).contains(&boundary) {
        return Err("boundary must be finite and in [LOW,HIGH]".into());
    }
    let state = State {
        boundary: [boundary; CELLS],
        active: [hcsn_qvi::deposit(boundary)?; CELLS],
        age: [[0.0; AGE]; CELLS],
        escape: [0.0; CELLS],
    };
    reflected_ops::validate_reflected_state(&state)?;
    Ok(state)
}

fn field_table() -> Result<(), Box<dyn Error>> {
    let fields = Fields::new()?;
    println!(
        "b,y,call,call_dy,call_dyy,hit,hit_dy,hit_dyy,one_minus_hit,risk_shape,risk_shape_dy,risk_shape_dyy,intercept,reset_cost,amplitude,mfpt_reset,event_rate,reset_cost_db,event_rate_db,call_scale"
    );
    for boundary in B_VALUES {
        let phase = fields.phase(boundary)?;
        for y in Y_VALUES {
            let point = fields.point(y)?;
            let values = [
                boundary,
                y,
                point.call,
                point.call_dy,
                point.call_dyy,
                point.hit,
                point.hit_dy,
                point.hit_dyy,
                point.one_minus_hit,
                point.risk_shape,
                point.risk_shape_dy,
                point.risk_shape_dyy,
                phase.intercept,
                phase.reset_cost,
                phase.amplitude,
                phase.mfpt_reset,
                phase.event_rate,
                phase.reset_cost_db,
                phase.event_rate_db,
                fields.call_scale,
            ];
            println!(
                "{}",
                values
                    .iter()
                    .map(|value| format!("{value:.17e}"))
                    .collect::<Vec<_>>()
                    .join(",")
            );
        }
    }
    Ok(())
}

fn phase_fields(boundary: f64) -> Result<(), Box<dyn Error>> {
    let fields = Fields::new()?;
    let phase = fields.phase(boundary)?;
    println!(
        "{{\"schema\":\"{SCHEMA}\",\"profile\":\"{PROFILE}\",\"boundary\":{boundary:.17e},\"call_scale\":{:.17e},\"intercept\":{:.17e},\"reset_value\":{:.17e},\"reset_cost\":{:.17e},\"amplitude\":{:.17e},\"call_active\":{:?},\"risk_active\":{:?},\"call_age\":{:?},\"risk_age\":{:?}}}",
        fields.call_scale,
        phase.intercept,
        phase.reset_value,
        phase.reset_cost,
        phase.amplitude,
        phase.call_active,
        phase.risk_active,
        phase.call_age,
        phase.risk_age
    );
    Ok(())
}

#[derive(Clone, Copy, Debug)]
enum Mode {
    Constant,
    UpperEdge,
    Moving,
}
impl Mode {
    fn name(self) -> &'static str {
        match self {
            Self::Constant => "constant",
            Self::UpperEdge => "upper-edge",
            Self::Moving => "moving",
        }
    }
}

struct Metrics {
    event_count: f64,
    returned_upper_total: f64,
    last_events: f64,
    last_returned_upper: f64,
    tail_events: f64,
    maximum_mass_error: f64,
    minimum_probability: f64,
    maximum_abs_velocity: f64,
    maximum_escape: f64,
    max_cell_disagreement: f64,
    b3_interval_changes: usize,
}
impl Metrics {
    fn new() -> Self {
        Self {
            event_count: 0.0,
            returned_upper_total: 0.0,
            last_events: 0.0,
            last_returned_upper: 0.0,
            tail_events: 0.0,
            maximum_mass_error: 0.0,
            minimum_probability: 1.0,
            maximum_abs_velocity: 0.0,
            maximum_escape: 0.0,
            max_cell_disagreement: 0.0,
            b3_interval_changes: 0,
        }
    }
    fn observe(&mut self, state: &State) {
        for cell in 0..CELLS {
            self.maximum_mass_error = self.maximum_mass_error.max((state.mass(cell) - 1.0).abs());
            self.maximum_escape = self.maximum_escape.max(state.escape[cell].abs());
            self.max_cell_disagreement = self
                .max_cell_disagreement
                .max((state.boundary[cell] - state.boundary[0]).abs());
            for (value, first) in state.active[cell]
                .iter()
                .chain(state.age[cell].iter())
                .chain(std::iter::once(&state.escape[cell]))
                .zip(
                    state.active[0]
                        .iter()
                        .chain(state.age[0].iter())
                        .chain(std::iter::once(&state.escape[0])),
                )
            {
                self.minimum_probability = self.minimum_probability.min(*value);
                self.max_cell_disagreement = self.max_cell_disagreement.max((value - first).abs());
            }
        }
    }
}

fn run_law(mode: Mode, boundary: f64, steps: usize) -> Result<(), Box<dyn Error>> {
    let started = Instant::now();
    if steps == 0 || steps > 1_000_000 {
        return Err("steps must be in 1..=1000000".into());
    }
    let mut state = initial_state(boundary)?;
    if matches!(mode, Mode::UpperEdge) {
        state.active = [[0.0; ACTIVE]; CELLS];
        for cell in 0..CELLS {
            state.active[cell][ACTIVE - 1] = 1.0;
        }
    }
    let mut metrics = Metrics::new();
    metrics.observe(&state);
    let tail_steps = steps.min(1024);
    let mut law_attempts = 0_usize;
    for n in 1..=steps {
        let old_boundary = state.boundary[0];
        let target = match mode {
            Mode::Moving => -0.25 + 0.15 * (std::f64::consts::TAU * n as f64 / 512.0).sin(),
            Mode::Constant | Mode::UpperEdge => old_boundary,
        };
        let velocity = (target - old_boundary) / DT;
        metrics.maximum_abs_velocity = metrics.maximum_abs_velocity.max(velocity.abs());
        law_attempts += 1;
        let result = match reflected_law_step(&state, [velocity; CELLS]) {
            Ok(result) => result,
            Err(error) => {
                let completed_steps = n - 1;
                let elapsed_seconds = started.elapsed().as_secs_f64();
                println!(
                    "{{\"schema\":\"{SCHEMA}\",\"profile\":\"{PROFILE}\",\"status\":\"failed\",\"completed_steps\":{completed_steps},\"law_attempts\":{law_attempts},\"law_successes\":{completed_steps},\"elapsed_seconds\":{elapsed_seconds:.17e},\"error\":\"{error}\"}}"
                );
                return Err(error.into());
            }
        };
        state = result.state;
        metrics.last_events = result.lower_events[0];
        metrics.last_returned_upper = result.returned_upper[0];
        metrics.event_count += metrics.last_events;
        metrics.returned_upper_total += metrics.last_returned_upper;
        if n > steps - tail_steps {
            metrics.tail_events += metrics.last_events;
        }
        let old_interval = ((RESET - old_boundary) / SPACING - 0.5).floor();
        let new_interval = ((RESET - state.boundary[0]) / SPACING - 0.5).floor();
        metrics.b3_interval_changes += usize::from(old_interval != new_interval);
        metrics.observe(&state);
    }
    let observations = Fields::new()?.observations(&state, /*cell*/ 0)?;
    let elapsed_seconds = started.elapsed().as_secs_f64();
    let mode_name = mode.name();
    let tail_rate = metrics.tail_events / (tail_steps as f64 * DT);
    println!(
        concat!(
            "{{\"schema\":\"{}\",\"profile\":\"{}\",\"status\":\"completed\",\"mode\":\"{}\",",
            "\"steps\":{},\"completed_steps\":{},\"law_attempts\":{},\"law_successes\":{},\"dt\":{:.17e},",
            "\"initial_boundary\":{:.17e},\"final_boundary\":{:.17e},\"active\":{:?},\"age\":{:?},\"escape\":{:.17e},",
            "\"event_count\":{:.17e},\"returned_upper_total\":{:.17e},\"last_events\":{:.17e},\"last_returned_upper\":{:.17e},",
            "\"tail_steps\":{},\"tail_events\":{:.17e},\"tail_rate\":{:.17e},\"maximum_mass_error\":{:.17e},",
            "\"minimum_probability\":{:.17e},\"maximum_abs_velocity\":{:.17e},\"maximum_escape\":{:.17e},",
            "\"max_cell_disagreement\":{:.17e},\"b3_interval_changes\":{},\"observation_call\":{:.17e},",
            "\"observation_risk\":{:.17e},\"elapsed_seconds\":{:.17e}}}"
        ),
        SCHEMA,
        PROFILE,
        mode_name,
        steps,
        steps,
        law_attempts,
        steps,
        DT,
        boundary,
        state.boundary[0],
        state.active[0],
        state.age[0],
        state.escape[0],
        metrics.event_count,
        metrics.returned_upper_total,
        metrics.last_events,
        metrics.last_returned_upper,
        tail_steps,
        metrics.tail_events,
        tail_rate,
        metrics.maximum_mass_error,
        metrics.minimum_probability,
        metrics.maximum_abs_velocity,
        metrics.maximum_escape,
        metrics.max_cell_disagreement,
        metrics.b3_interval_changes,
        observations[0],
        observations[1],
        elapsed_seconds
    );
    Ok(())
}

fn transition_matrix(boundary: f64) -> Result<(), Box<dyn Error>> {
    println!("source,target,probability,lower_event,returned_upper");
    for source in 0..ACTIVE + AGE {
        let mut state = initial_state(boundary)?;
        state.active = [[0.0; ACTIVE]; CELLS];
        for cell in 0..CELLS {
            if source < ACTIVE {
                state.active[cell][source] = 1.0;
            } else {
                state.age[cell][source - ACTIVE] = 1.0;
            }
        }
        let result = reflected_law_step(&state, /*velocity*/ [0.0; CELLS])?;
        for (target, value) in result.state.active[0]
            .iter()
            .chain(result.state.age[0].iter())
            .enumerate()
        {
            println!(
                "{source},{target},{value:.17e},{:.17e},{:.17e}",
                result.lower_events[0], result.returned_upper[0]
            );
        }
    }
    Ok(())
}

fn reject_escape() -> Result<(), Box<dyn Error>> {
    let state = State {
        boundary: [-0.25; CELLS],
        active: [[0.0; ACTIVE]; CELLS],
        age: [[0.0; AGE]; CELLS],
        escape: [1.0; CELLS],
    };
    state.validate()?;
    let before = state.clone();
    let rejection = reflected_law_step(&state, /*velocity*/ [0.0; CELLS]);
    if !matches!(rejection, Err(reflected_ops::Error::NonzeroEscape)) {
        return Err("nonzero escape was not rejected before pinned law_step".into());
    }
    let state_unchanged = (0..CELLS).all(|cell| {
        state.boundary[cell].to_bits() == before.boundary[cell].to_bits()
            && state.escape[cell].to_bits() == before.escape[cell].to_bits()
            && state.active[cell]
                .iter()
                .zip(before.active[cell].iter())
                .chain(state.age[cell].iter().zip(before.age[cell].iter()))
                .all(|(left, right)| left.to_bits() == right.to_bits())
    });
    if !state_unchanged {
        return Err("escape rejection mutated its input state".into());
    }
    println!(
        "{{\"schema\":\"{SCHEMA}\",\"profile\":\"{PROFILE}\",\"status\":\"rejected\",\"reason\":\"NonzeroEscape\",\"state_unchanged\":{state_unchanged},\"law_attempts\":0,\"law_successes\":0}}"
    );
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let arguments = std::env::args().skip(1).collect::<Vec<_>>();
    match arguments.as_slice() {
        [mode] if mode == "fields" => field_table(),
        [mode] if mode == "reject-escape" => reject_escape(),
        [mode, boundary] if mode == "phase" => phase_fields(boundary.parse::<f64>()?),
        [mode, boundary] if mode == "matrix" => transition_matrix(boundary.parse::<f64>()?),
        [mode, boundary] if mode == "upper-edge" => run_law(Mode::UpperEdge, boundary.parse::<f64>()?, /*steps*/ 1),
        [mode, boundary, steps] if mode == "constant" => run_law(Mode::Constant, boundary.parse::<f64>()?, steps.parse::<usize>()?),
        [mode, steps] if mode == "moving" => run_law(Mode::Moving, /*boundary*/ -0.25, steps.parse::<usize>()?),
        _ => Err("usage: qualification fields | phase B | matrix B | upper-edge B | constant B STEPS | moving STEPS | reject-escape".into()),
    }
}
