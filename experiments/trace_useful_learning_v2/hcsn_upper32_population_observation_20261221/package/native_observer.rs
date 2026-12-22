//! New bounded observations of the fixed, already evaluated round-0 candidates.
//! The imported native files are copied byte-for-byte from the original archive.
//! No target solve, optimizer, candidate installation, VJP, JVP, or CE evaluation.
#![forbid(unsafe_code)]

#[path = "inputs/original/provenance/source/codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "inputs/original/provenance/source/tools/hcsn/reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
#[path = "inputs/original/provenance/source/tools/hcsn/reflected_network_20261221/network.rs"]
mod network;
#[path = "inputs/original/provenance/source/tools/hcsn/reflected_network_20261221/data.rs"]
mod data;
#[path = "inputs/original/provenance/source/tools/hcsn/reflected_comparison_20261221/coordinates.rs"]
mod coordinates;

use hcsn_qvi::{ACTIVE, AGE, CELLS, DT, HIGH, LOW, RELAXATION, SPAN, State};
use network::{Forward, Network, Step, TraceMode};
use std::fs::{self, File, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::Instant;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const BATCH: usize = 32;
const TICKS: usize = 80;
const STATE_WIDTH: usize = 56;
const STEP_WIDTH: usize = 6;
const EXPERIMENT: &str = "upper32-native-population-round0-d01ae8c518bc-v1";

#[derive(Default)]
struct Counts {
    baseline_attempts: usize,
    baseline_completed: usize,
    candidate_attempts: usize,
    candidate_completed: usize,
    body_completed_trace_steps: usize,
    explicit_initial_attempts: usize,
    explicit_initial_completed: usize,
    forced_attempts: usize,
    forced_completed: usize,
    forced_phase_attempts: usize,
    forced_phase_completed: usize,
    forced_law_attempts: usize,
    forced_law_completed: usize,
    collocation_rows: usize,
    lower_bit_comparisons: usize,
    lower_bit_mismatches: usize,
    lower_override_files: usize,
    completed_examples: usize,
}

fn quote(value: &str) -> String {
    let mut result = String::from("\"");
    for c in value.chars() {
        match c {
            '"' => result.push_str("\\\""),
            '\\' => result.push_str("\\\\"),
            '\n' => result.push_str("\\n"),
            '\r' => result.push_str("\\r"),
            '\t' => result.push_str("\\t"),
            c if (c as u32) < 32 => result.push_str(&format!("\\u{:04x}", c as u32)),
            _ => result.push(c),
        }
    }
    result.push('"');
    result
}

impl Counts {
    fn json(&self, status: &str, error: Option<&str>, wall: f64) -> String {
        format!(concat!(
            "{{\"experiment_id\":{},\"status\":{},\"error\":{},\"native_wall_seconds\":{:.17e},",
            "\"baseline_forward_attempts\":{},\"baseline_forward_completed\":{},",
            "\"candidate_forward_attempts\":{},\"candidate_forward_completed\":{},",
            "\"completed_body_trace_steps\":{},\"explicit_initial_state_attempts\":{},\"explicit_initial_state_completed\":{},",
            "\"forced_example_attempts\":{},\"forced_example_completed\":{},",
            "\"forced_phase_attempts\":{},\"forced_phase_completed\":{},",
            "\"forced_law_attempts\":{},\"forced_law_completed\":{},\"collocation_rows\":{},",
            "\"lower_bit_comparisons\":{},\"lower_bit_mismatches\":{},\"lower_override_files\":{},",
            "\"completed_examples\":{},\"body_vjp\":0,\"body_jvp\":0,\"target_solves\":0,",
            "\"regression_solves\":0,\"training_updates\":0,\"ce_evaluations\":0,\"development_examples\":0,",
            "\"counter_scope\":\"Explicit call attempts/completions and completed returned traces; partial internal work of any failed Network::forward is not imputed\"}}\n"),
            quote(EXPERIMENT), quote(status), error.map(quote).unwrap_or_else(|| "null".to_owned()), wall,
            self.baseline_attempts, self.baseline_completed, self.candidate_attempts,
            self.candidate_completed, self.body_completed_trace_steps, self.explicit_initial_attempts,
            self.explicit_initial_completed, self.forced_attempts, self.forced_completed,
            self.forced_phase_attempts, self.forced_phase_completed, self.forced_law_attempts,
            self.forced_law_completed, self.collocation_rows, self.lower_bit_comparisons,
            self.lower_bit_mismatches, self.lower_override_files, self.completed_examples)
    }
}

fn create(path: &Path) -> Result<BufWriter<File>> {
    Ok(BufWriter::new(OpenOptions::new().write(true).create_new(true).open(path)?))
}
fn put(writer: &mut BufWriter<File>, values: &[f64]) -> Result<()> {
    for value in values {
        if !value.is_finite() {
            return Err("attempt to record a nonfinite scalar".into());
        }
        writer.write_all(&value.to_le_bytes())?;
    }
    Ok(())
}
fn sync(writer: &mut BufWriter<File>) -> Result<()> {
    writer.flush()?;
    writer.get_ref().sync_all()?;
    Ok(())
}

fn state_values(state: &State, cell: usize) -> [f64; STATE_WIDTH] {
    let mut values = [0.0; STATE_WIDTH];
    values[0] = state.boundary[cell];
    values[1..1 + ACTIVE].copy_from_slice(&state.active[cell]);
    values[1 + ACTIVE..1 + ACTIVE + AGE].copy_from_slice(&state.age[cell]);
    values[49] = state.escape[cell];
    values[50] = state.active[cell].iter().sum();
    values[51] = state.age[cell].iter().sum();
    values[52] = state.age[cell][0];
    values[53] = state.mass(cell);
    values[54] = values[53] - 1.0;
    values[55] = state.active[cell].iter().chain(state.age[cell].iter())
        .chain(std::iter::once(&state.escape[cell])).copied().fold(f64::INFINITY, f64::min);
    values
}
fn step_values(step: &Step, cell: usize) -> [f64; STEP_WIDTH] {
    [step.drive[cell], step.velocity[cell], step.observations[cell][0],
     step.observations[cell][1], step.events[cell], step.returned_upper[cell]]
}

struct Stream {
    state: BufWriter<File>,
    step: BufWriter<File>,
}
impl Stream {
    fn new(root: &Path, name: &str) -> Result<Self> {
        Ok(Self { state: create(&root.join(format!("{name}-state.f64le")))?,
                  step: create(&root.join(format!("{name}-step.f64le")))? })
    }
    fn append(&mut self, initial: &State, trace: &[Step], start_cell: usize) -> Result<()> {
        if trace.len() != TICKS || start_cell > 4 {
            return Err("unexpected native trace shape".into());
        }
        for cell in start_cell..start_cell + 4 {
            put(&mut self.state, &state_values(initial, cell))?;
        }
        for step in trace {
            for cell in start_cell..start_cell + 4 {
                put(&mut self.state, &state_values(&step.state, cell))?;
                put(&mut self.step, &step_values(step, cell))?;
            }
        }
        Ok(())
    }
    fn finish(&mut self) -> Result<()> {
        sync(&mut self.state)?;
        sync(&mut self.step)
    }
}

// Exact scalar order copied from direct_targets.rs::Templates; no head solve.
struct Templates { phi: [f64; TICKS], psi: [f64; TICKS] }
impl Templates {
    fn new() -> Self {
        let u: [f64; TICKS] = std::array::from_fn(|t| (t + 1) as f64 / TICKS as f64);
        let mean_u = u.iter().sum::<f64>() / TICKS as f64;
        let mean_shape = u.iter().map(|x| x * (1.0 - x)).sum::<f64>() / TICKS as f64;
        let phi = u.map(|x| x * (1.0 - x) / mean_shape);
        let psi = std::array::from_fn(|t| u[t] - mean_u * phi[t]);
        Self { phi, psi }
    }
    fn displacement(&self, delta: &[f64; 8], time: usize, upper: usize) -> f64 {
        SPAN / 2.0 * (delta[upper] * self.phi[time] + delta[upper + 4] * self.psi[time])
    }
}
struct Forced { trace: Vec<Step>, features: [f64; 8], rows: Vec<[f64; 9]> }

// The original direct.rs::force_example computes velocity before recording
// logit(q). Do not replace this with a saved-drive sigmoid round trip.
fn force(net: &Network, initial: &State, primal: &Forward, delta: &[f64; 8],
         shape: &Templates, counts: &mut Counts) -> Result<Forced> {
    let mut forced = initial.clone();
    let mut mean = [0.0; 4];
    let mut trace = Vec::with_capacity(TICKS);
    let mut rows = Vec::with_capacity(TICKS * 4);
    for time in 0..TICKS {
        let original = &primal.trace[time];
        let mut velocity = original.velocity;
        let mut drive = original.drive;
        let mut target = original.target;
        let mut observations = original.observations;
        for upper in 0..4 {
            let cell = upper + 4;
            let desired = original.state.boundary[cell] + shape.displacement(delta, time, upper);
            let v = (desired - forced.boundary[cell]) / DT;
            let q = (forced.boundary[cell] + v / RELAXATION - LOW) / SPAN;
            if !desired.is_finite() || !v.is_finite() || !q.is_finite()
                || !(LOW..=HIGH).contains(&desired) || v.abs() > RELAXATION * SPAN
                || q <= 0.0 || q >= 1.0 {
                return Err(format!("original forced replay infeasible at time={time},cell={cell}").into());
            }
            drive[cell] = q.ln() - (-q).ln_1p();
            counts.forced_phase_attempts += 1;
            observations[cell] = net.fields().observations(&forced, cell)?;
            counts.forced_phase_completed += 1;
            rows.push([
                1.0,
                2.0 * (forced.boundary[cell] - LOW) / SPAN - 1.0,
                2.0 * (forced.boundary[0] - LOW) / SPAN - 1.0,
                2.0 * (forced.boundary[1] - LOW) / SPAN - 1.0,
                2.0 * (forced.boundary[2] - LOW) / SPAN - 1.0,
                2.0 * (forced.boundary[3] - LOW) / SPAN - 1.0,
                -observations[cell][0], observations[cell][1], drive[cell],
            ]);
            counts.collocation_rows += 1;
            velocity[cell] = v;
            // This field is not serialized for the forced trace. It is only a
            // derived scalar, unlike the original free Step::target value.
            target[cell] = forced.boundary[cell] + v / RELAXATION;
        }
        counts.forced_law_attempts += 1;
        let next = reflected_ops::reflected_law_step(&forced, velocity)?;
        counts.forced_law_completed += 1;
        forced = next.state;
        for upper in 0..4 {
            mean[upper] += 2.0 * (forced.boundary[upper + 4] - LOW) / SPAN - 1.0;
        }
        trace.push(Step { state: forced.clone(), observations, drive, target, velocity,
                          events: next.lower_events, returned_upper: next.returned_upper });
    }
    let features = std::array::from_fn(|j| {
        if j < 4 { mean[j] / TICKS as f64 }
        else { 2.0 * (forced.boundary[j] - LOW) / SPAN - 1.0 }
    });
    Ok(Forced { trace, features, rows })
}

fn progress(file: &mut BufWriter<File>, kind: &str, candidate: i32,
            position: usize, sample: usize, phase: &str) -> Result<()> {
    writeln!(file, "{{\"kind\":{},\"candidate\":{candidate},\"position\":{position},\"sample\":{sample},\"phase\":{}}}",
             quote(kind), quote(phase))?;
    file.flush()?;
    Ok(())
}

fn compare_lower(initial: &State, trace: &[Step], reference_initial: &State,
                 reference: &[Step]) -> (usize, usize, f64) {
    let mut checked = 0;
    let mut different = 0;
    let mut maximum = 0.0_f64;
    let mut one = |x: f64, y: f64| {
        checked += 1;
        if x.to_bits() != y.to_bits() { different += 1; }
        maximum = maximum.max((x - y).abs());
    };
    for (left, right) in std::iter::once(initial).chain(trace.iter().map(|x| &x.state))
        .zip(std::iter::once(reference_initial).chain(reference.iter().map(|x| &x.state))) {
        for cell in 0..4 {
            // Includes all probability entries, boundary, escape, and the
            // explicit mass diagnostics; no tolerance licenses deduplication.
            for (x, y) in state_values(left, cell).into_iter().zip(state_values(right, cell)) {
                one(x, y);
            }
        }
    }
    for (left, right) in trace.iter().zip(reference) {
        for cell in 0..4 {
            for (x, y) in step_values(left, cell).into_iter().zip(step_values(right, cell)) {
                one(x, y);
            }
            one(left.target[cell], right.target[cell]);
        }
    }
    (checked, different, maximum)
}

fn keep_lower(out: &Path, kind: &str, candidate: i32, position: usize,
              initial: &State, trace: &[Step], reference_initial: &State,
              reference: &[Step], log: &mut BufWriter<File>, counts: &mut Counts) -> Result<()> {
    let (checked, different, maximum) = compare_lower(initial, trace, reference_initial, reference);
    counts.lower_bit_comparisons += checked;
    counts.lower_bit_mismatches += different;
    let name = format!("{kind}-{candidate}-{position}");
    if different > 0 {
        // A mismatch cannot silently share the baseline lower populations.
        // Preserve the actual complete lower trace as an explicit override.
        let dir = out.join("lower_overrides");
        fs::create_dir_all(&dir)?;
        let mut stream = Stream::new(&dir, &name)?;
        stream.append(initial, trace, 0)?;
        stream.finish()?;
        counts.lower_override_files += 2;
    }
    writeln!(log, "{kind},{candidate},{position},{checked},{different},{maximum:.17e},{}",
             if different > 0 { name.as_str() } else { "" })?;
    log.flush()?;
    Ok(())
}

fn free_record(file: &mut BufWriter<File>, kind: &str, candidate: i32,
               position: usize, sample: usize, label: usize, forward: &Forward) -> Result<()> {
    write!(file, "{kind},{candidate},{position},{sample},{label}")?;
    for x in forward.features.iter().chain(forward.logits.iter()) { write!(file, ",{x:.17e}")?; }
    writeln!(file, ",{:.17e},{:.17e}", forward.maximum_mass_error, forward.minimum_probability)?;
    file.flush()?;
    Ok(())
}

fn read_samples(root: &Path) -> Result<Vec<(usize, usize)>> {
    let bytes = fs::read(root.join("inputs/derived/samples.u32le"))?;
    if bytes.len() != BATCH * 8 { return Err("sample manifest length".into()); }
    let mut result = Vec::with_capacity(BATCH);
    for (position, pair) in bytes.chunks_exact(8).enumerate() {
        let sample = u32::from_le_bytes(pair[..4].try_into()?) as usize;
        let label = u32::from_le_bytes(pair[4..].try_into()?) as usize;
        if sample != (37 * position + 17) % 1000 || label >= 10 {
            return Err("sample selection changed".into());
        }
        result.push((sample, label));
    }
    Ok(result)
}
fn read_targets(root: &Path) -> Result<Vec<[f64; 8]>> {
    let bytes = fs::read(root.join("inputs/derived/adjusted_targets.f64le"))?;
    if bytes.len() != BATCH * 8 * 8 { return Err("target record length".into()); }
    let mut result = Vec::with_capacity(BATCH);
    for row in bytes.chunks_exact(64) {
        let mut values = [0.0; 8];
        for (i, raw) in row.chunks_exact(8).enumerate() {
            values[i] = f64::from_le_bytes(raw.try_into()?);
            if !values[i].is_finite() { return Err("nonfinite saved target".into()); }
        }
        result.push(values);
    }
    Ok(result)
}

fn run(root: &Path, out: &Path, counts: &mut Counts) -> Result<()> {
    fs::create_dir(out)?;
    // Actual Linux process observations, not a claim based only on requested limits.
    fs::write(out.join("proc-self-status.txt"), fs::read("/proc/self/status")?)?;
    fs::write(out.join("proc-self-limits.txt"), fs::read("/proc/self/limits")?)?;
    let original = root.join("inputs/original");
    let samples = read_samples(root)?;
    let targets = read_targets(root)?;
    let dataset = data::Data::load(&original.join("inputs/fit_inputs.bin"), 5999)?;
    let baseline_parameters = data::read_initializer(&original.join("direct_search/INITIAL.f64le"))?;
    let mut nets = Vec::with_capacity(9);
    nets.push(Network::from_research_initializer(baseline_parameters)?);
    for candidate in 0..8 {
        let parameters = data::read_initializer(&original.join(format!(
            "direct_search/round_00/candidate_{candidate}/PARAMETERS.f64le")))?;
        if !coordinates::frozen_equal(&baseline_parameters, &parameters) {
            return Err(format!("candidate {candidate} changed frozen134").into());
        }
        nets.push(Network::from_research_initializer(parameters)?);
    }
    let mut initials = Vec::with_capacity(9);
    let mut effective = create(&out.join("effective.csv"))?;
    writeln!(effective, "candidate,upper,column,value")?;
    for (index, net) in nets.iter().enumerate() {
        counts.explicit_initial_attempts += 1;
        initials.push(net.initial_state()?);
        counts.explicit_initial_completed += 1;
        for (upper, row) in coordinates::extract(net.parameters())?.iter().enumerate() {
            for (column, value) in row.iter().enumerate() {
                writeln!(effective, "{},{upper},{column},{value:.17e}", index as i32 - 1)?;
            }
        }
    }
    for initial in &initials[1..] {
        for cell in 0..CELLS {
            if state_values(initial, cell).into_iter().zip(state_values(&initials[0], cell))
                .any(|(x, y)| x.to_bits() != y.to_bits()) {
                return Err("candidate initial state differs from common native initial state".into());
            }
        }
    }
    sync(&mut effective)?;
    let mut common_lower = Stream::new(out, "common-lower")?;
    let mut baseline_upper = Stream::new(out, "baseline-upper")?;
    let mut reference_upper = Stream::new(out, "reference-upper")?;
    let mut candidate_streams = Vec::with_capacity(8);
    for candidate in 0..8 { candidate_streams.push(Stream::new(out, &format!("candidate-{candidate:02}-upper"))?); }
    let mut free = create(&out.join("free_features.csv"))?;
    write!(free, "kind,candidate,position,sample,label")?;
    for i in 0..8 { write!(free, ",f{i}")?; }
    for i in 0..10 { write!(free, ",l{i}")?; }
    writeln!(free, ",maximum_mass_error,minimum_probability")?;
    let mut forced_features = create(&out.join("reference_features.csv"))?;
    writeln!(forced_features, "position,sample,label,f0,f1,f2,f3,f4,f5,f6,f7")?;
    let mut rows = create(&out.join("replayed_collocation_rows.f64le"))?;
    let mut lower = create(&out.join("lower_parity.csv"))?;
    writeln!(lower, "kind,candidate,position,checked,mismatches,max_abs,override_prefix")?;
    let mut progress_file = create(&out.join("progress.jsonl"))?;
    let shape = Templates::new();
    for (position, &(sample, label)) in samples.iter().enumerate() {
        let (inputs, actual_label) = dataset.sample(sample)?;
        if actual_label != label || inputs.len() != TICKS { return Err("native dataset binding mismatch".into()); }
        progress(&mut progress_file, "baseline", -1, position, sample, "started")?;
        counts.baseline_attempts += 1;
        let baseline = nets[0].forward(&inputs, TraceMode::Retain)?;
        counts.baseline_completed += 1;
        counts.body_completed_trace_steps += baseline.trace.len();
        common_lower.append(&initials[0], &baseline.trace, 0)?;
        baseline_upper.append(&initials[0], &baseline.trace, 4)?;
        free_record(&mut free, "baseline", -1, position, sample, label, &baseline)?;
        progress(&mut progress_file, "baseline", -1, position, sample, "complete")?;
        progress(&mut progress_file, "reference", -1, position, sample, "started")?;
        counts.forced_attempts += 1;
        let forced = force(&nets[0], &initials[0], &baseline, &targets[position], &shape, counts)?;
        counts.forced_completed += 1;
        reference_upper.append(&initials[0], &forced.trace, 4)?;
        keep_lower(out, "reference", -1, position, &initials[0], &forced.trace,
                   &initials[0], &baseline.trace, &mut lower, counts)?;
        for row in &forced.rows { put(&mut rows, row)?; }
        write!(forced_features, "{position},{sample},{label}")?;
        for value in forced.features { write!(forced_features, ",{value:.17e}")?; }
        writeln!(forced_features)?;
        forced_features.flush()?;
        progress(&mut progress_file, "reference", -1, position, sample, "complete")?;
        for candidate in 0..8 {
            progress(&mut progress_file, "candidate", candidate as i32, position, sample, "started")?;
            counts.candidate_attempts += 1;
            let actual = nets[candidate + 1].forward(&inputs, TraceMode::Retain)?;
            counts.candidate_completed += 1;
            counts.body_completed_trace_steps += actual.trace.len();
            candidate_streams[candidate].append(&initials[candidate + 1], &actual.trace, 4)?;
            keep_lower(out, "candidate", candidate as i32, position, &initials[candidate + 1],
                       &actual.trace, &initials[0], &baseline.trace, &mut lower, counts)?;
            free_record(&mut free, "candidate", candidate as i32, position, sample, label, &actual)?;
            progress(&mut progress_file, "candidate", candidate as i32, position, sample, "complete")?;
        }
        counts.completed_examples += 1;
    }
    common_lower.finish()?;
    baseline_upper.finish()?;
    reference_upper.finish()?;
    for stream in &mut candidate_streams { stream.finish()?; }
    for file in [&mut free, &mut forced_features, &mut rows, &mut lower, &mut progress_file] { sync(file)?; }
    if counts.lower_bit_mismatches != 0 {
        return Err("native lower traces differed; actual override traces retained; common-lower qualification failed".into());
    }
    Ok(())
}

fn main() -> std::process::ExitCode {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: native-observer INPUT_PROJECT_ROOT NEW_OUTPUT_DIRECTORY");
        return std::process::ExitCode::from(2);
    }
    if Path::new(&args[2]).exists() {
        eprintln!("create-only output directory already exists; no files changed");
        return std::process::ExitCode::from(2);
    }
    let started = Instant::now();
    let mut counts = Counts::default();
    let result = run(Path::new(&args[1]), Path::new(&args[2]), &mut counts);
    let error = result.as_ref().err().map(|x| x.to_string());
    let status = if result.is_ok() { "observed_unqualified_pending_independent_parity" } else { "failed" };
    let receipt = counts.json(status, error.as_deref(), started.elapsed().as_secs_f64());
    let receipt_path = Path::new(&args[2]).join("NATIVE_RESULT.json");
    if Path::new(&args[2]).is_dir() {
        match OpenOptions::new().write(true).create_new(true).open(&receipt_path) {
            Ok(mut file) => { if file.write_all(receipt.as_bytes()).and_then(|_| file.sync_all()).is_err() {
                eprintln!("native result receipt could not be saved");
                return std::process::ExitCode::FAILURE;
            } }
            Err(_) => { eprintln!("native result receipt path already exists or is unavailable");
                        return std::process::ExitCode::FAILURE; }
        }
    }
    print!("{receipt}");
    if result.is_ok() { std::process::ExitCode::SUCCESS } else { std::process::ExitCode::FAILURE }
}
