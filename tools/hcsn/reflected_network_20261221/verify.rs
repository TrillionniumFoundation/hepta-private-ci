//! Frozen real-input whole-network VJP qualification, without training.
#![forbid(unsafe_code)]
mod data;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
mod local_checks;
mod network;
#[path = "../reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
mod reverse;

use data::cross_entropy;
use data::read_initializer;
use data::Data;
use data::Result;
use network::Network;
use network::TraceMode;
use reverse::Linearization;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

struct Checks {
    file: BufWriter<std::fs::File>,
    comparisons: usize,
    failures: usize,
    maximum_scaled: f64,
    omitted: usize,
    retained: usize,
    vjp: usize,
}
impl Checks {
    fn compare(
        &mut self,
        block: &str,
        index: usize,
        step: f64,
        actual: f64,
        expected: f64,
    ) -> Result<()> {
        let error = (actual - expected).abs() / (1.0 + actual.abs() + expected.abs());
        let passed = error.is_finite() && error <= 5e-6;
        self.comparisons += 1;
        self.failures += usize::from(!passed);
        self.maximum_scaled = self.maximum_scaled.max(error);
        writeln!(
            self.file,
            "{block},{index},{step:.17e},{actual:.17e},{expected:.17e},{error:.17e},{passed}"
        )?;
        Ok(())
    }
}

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 3 {
        return Err("usage: verify INITIALIZER FIT_INPUTS NEW_OUTPUT_DIRECTORY".into());
    }
    let out = Path::new(&args[2]);
    std::fs::create_dir(out)?;
    let parameters = read_initializer(Path::new(&args[0]))?;
    let data = Data::load(Path::new(&args[1]), /*expected*/ 5999)?;
    let (input, label) = data.sample(/*index*/ 17)?;
    let net = Network::from_research_initializer(parameters)?;
    let linear = Linearization::new(&net, &input)?;
    let (loss, seed) = cross_entropy(&linear.primal().logits, label);
    let gradient = linear.pullback(&seed)?;
    let mut checks = Checks {
        file: BufWriter::new(std::fs::File::create(out.join("CHECKS.csv"))?),
        comparisons: 0,
        failures: 0,
        maximum_scaled: 0.0,
        omitted: 0,
        retained: 1,
        vjp: 1,
    };
    writeln!(
        checks.file,
        "block,index,fd_step,analytic,finite_difference,scaled_error,passed"
    )?;
    let mut gradient_file = BufWriter::new(std::fs::File::create(out.join("GRADIENT.csv"))?);
    writeln!(gradient_file, "block,index,value")?;
    for (i, value) in gradient.parameters.iter().enumerate() {
        writeln!(gradient_file, "parameter,{i},{value:.17e}")?;
        for step in [1e-5, 1e-6] {
            let mut high = parameters;
            let mut low = parameters;
            high[i] += step;
            low[i] -= step;
            let plus =
                Network::from_research_initializer(high)?.forward(&input, TraceMode::Omit)?;
            let minus =
                Network::from_research_initializer(low)?.forward(&input, TraceMode::Omit)?;
            checks.omitted += 2;
            let fd = (cross_entropy(&plus.logits, label).0 - cross_entropy(&minus.logits, label).0)
                / (2.0 * step);
            checks.compare("full_parameter", i, step, *value, fd)?;
        }
    }
    for time in 0..80 {
        for feature in 0..5 {
            let index = time * 5 + feature;
            let value = gradient.inputs[time][feature];
            writeln!(gradient_file, "input,{index},{value:.17e}")?;
            let step = 1e-6;
            let mut high = input.clone();
            let mut low = input.clone();
            high[time][feature] += step;
            low[time][feature] -= step;
            let plus = net.forward(&high, TraceMode::Omit)?;
            let minus = net.forward(&low, TraceMode::Omit)?;
            checks.omitted += 2;
            let fd = (cross_entropy(&plus.logits, label).0 - cross_entropy(&minus.logits, label).0)
                / (2.0 * step);
            checks.compare("full_input", index, step, value, fd)?;
        }
    }
    gradient_file.flush()?;
    let omitted = net.forward(&input, TraceMode::Omit)?;
    checks.omitted += 1;
    let same_trace_modes = omitted
        .logits
        .iter()
        .zip(linear.primal().logits.iter())
        .chain(omitted.features.iter().zip(linear.primal().features.iter()))
        .all(|(left, right)| left.to_bits() == right.to_bits());

    let mut knot_parameters = parameters;
    let fraction: f64 = (-0.225 - hcsn_qvi::LOW) / hcsn_qvi::SPAN;
    let raw = (fraction / (1.0 - fraction)).ln();
    knot_parameters[68..76].fill(raw);
    let knot = Network::from_research_initializer(knot_parameters)?;
    let short_input = &input[..16];
    let linear_knot = Linearization::new(&knot, short_input)?;
    let cotangent = std::array::from_fn(|i| (i as f64 - 4.5) / 10.0);
    let kg = linear_knot.pullback(&cotangent)?;
    checks.retained += 1;
    checks.vjp += 1;
    let objective = |logits: &[f64; 10]| {
        logits
            .iter()
            .zip(cotangent.iter())
            .map(|(a, b)| a * b)
            .sum::<f64>()
    };
    for coordinate in 68..76 {
        for step in [1e-5, 1e-6] {
            let mut high = knot_parameters;
            let mut low = knot_parameters;
            high[coordinate] += step;
            low[coordinate] -= step;
            let plus =
                Network::from_research_initializer(high)?.forward(short_input, TraceMode::Omit)?;
            let minus =
                Network::from_research_initializer(low)?.forward(short_input, TraceMode::Omit)?;
            checks.omitted += 2;
            checks.compare(
                "b3_initial",
                coordinate,
                step,
                kg.parameters[coordinate],
                (objective(&plus.logits) - objective(&minus.logits)) / (2.0 * step),
            )?;
        }
    }
    let direction: [f64; 166] = std::array::from_fn(|i| ((i + 1) as f64).cos() * 0.01);
    let input_direction: Vec<[f64; 5]> = (0..16)
        .map(|time| std::array::from_fn(|j| ((5 * time + j + 1) as f64).sin() * 0.01))
        .collect();
    let analytic = kg
        .parameters
        .iter()
        .zip(direction.iter())
        .map(|(a, b)| a * b)
        .sum::<f64>()
        + kg.inputs
            .iter()
            .flatten()
            .zip(input_direction.iter().flatten())
            .map(|(a, b)| a * b)
            .sum::<f64>();
    for step in [1e-5, 1e-6] {
        let high = std::array::from_fn(|i| knot_parameters[i] + step * direction[i]);
        let low = std::array::from_fn(|i| knot_parameters[i] - step * direction[i]);
        let high_input: Vec<[f64; 5]> = short_input
            .iter()
            .zip(input_direction.iter())
            .map(|(x, d)| std::array::from_fn(|j| x[j] + step * d[j]))
            .collect();
        let low_input: Vec<[f64; 5]> = short_input
            .iter()
            .zip(input_direction.iter())
            .map(|(x, d)| std::array::from_fn(|j| x[j] - step * d[j]))
            .collect();
        let plus =
            Network::from_research_initializer(high)?.forward(&high_input, TraceMode::Omit)?;
        let minus =
            Network::from_research_initializer(low)?.forward(&low_input, TraceMode::Omit)?;
        checks.omitted += 2;
        checks.compare(
            "mixed",
            0,
            step,
            analytic,
            (objective(&plus.logits) - objective(&minus.logits)) / (2.0 * step),
        )?;
    }
    let mut saturation_passed = true;
    for extreme in [-80.0, 80.0] {
        let mut p = parameters;
        p[20..28].fill(extreme);
        p[68..76].fill(extreme);
        let result = Network::from_research_initializer(p)?.forward(&input, TraceMode::Omit)?;
        checks.omitted += 1;
        saturation_passed &= result
            .state
            .boundary
            .iter()
            .all(|b| (hcsn_qvi::LOW..=hcsn_qvi::HIGH).contains(b))
            && result.state.escape.iter().all(|mass| *mass == 0.0)
            && result.minimum_probability >= -1e-14
            && result.maximum_mass_error <= 1e-10;
    }
    let (local_report, local_passed) = local_checks::run(out)?;
    std::fs::write(out.join("LOCAL_RESULT.json"), local_report)?;
    checks.file.flush()?;
    let passed = checks.failures == 0
        && checks.comparisons == 750
        && checks.omitted == 1503
        && checks.retained == 2
        && checks.vjp == 2
        && same_trace_modes
        && saturation_passed
        && local_passed
        && gradient.reverse_steps == 80
        && kg.reverse_steps == 16;
    let metadata = [
        ("profile", network::PROFILE.to_owned()),
        ("passed", passed.to_string()),
        ("comparisons", checks.comparisons.to_string()),
        ("failed", checks.failures.to_string()),
        ("maximum_scaled_error", checks.maximum_scaled.to_string()),
        ("initial_ce", loss.to_string()),
        ("sample_index", "17".to_owned()),
        ("label", label.to_string()),
        ("omitted_network_forwards", checks.omitted.to_string()),
        ("retained_network_forwards", checks.retained.to_string()),
        ("vjp_calls", checks.vjp.to_string()),
        (
            "reverse_steps",
            (gradient.reverse_steps + kg.reverse_steps).to_string(),
        ),
        ("trace_modes_identical", same_trace_modes.to_string()),
        ("saturation_passed", saturation_passed.to_string()),
        ("local_passed", local_passed.to_string()),
        ("training_updates", "0".to_owned()),
        (
            "native_seconds_before_metadata_write",
            started.elapsed().as_secs_f64().to_string(),
        ),
    ];
    let mut summary = BufWriter::new(std::fs::File::create(out.join("SUMMARY.tsv"))?);
    for (key, value) in metadata {
        writeln!(summary, "{key}\t{value}")?;
    }
    summary.flush()?;
    println!(
        "reflected-network qualification passed={passed}, comparisons={}, failed={}",
        checks.comparisons, checks.failures
    );
    if !passed {
        return Err("frozen reflected-network qualification failed".into());
    }
    Ok(())
}
