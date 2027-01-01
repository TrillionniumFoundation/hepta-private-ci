//! Fixed24-update all166-parameter BP pilot after independent VJP qualification.
#![forbid(unsafe_code)]
mod data;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
mod network;
#[path = "../reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
mod reverse;

use data::argmax;
use data::cross_entropy;
use data::read_initializer;
use data::write_parameters;
use data::Data;
use data::Result;
use network::Network;
use network::TraceMode;
use reverse::Linearization;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

struct Metric {
    ce: f64,
    correct: usize,
    examples: usize,
    maximum_mass_error: f64,
}

fn evaluate(net: &Network, data: &Data, indices: &[usize], path: &Path) -> Result<Metric> {
    let mut writer = BufWriter::new(std::fs::File::create(path)?);
    write!(writer, "sample,label,ce,prediction")?;
    for j in 0..8 {
        write!(writer, ",f{j}")?;
    }
    for j in 0..10 {
        write!(writer, ",l{j}")?;
    }
    writeln!(writer)?;
    let mut metric = Metric {
        ce: 0.0,
        correct: 0,
        examples: indices.len(),
        maximum_mass_error: 0.0,
    };
    for &sample in indices {
        let (input, label) = data.sample(sample)?;
        let result = net.forward(&input, TraceMode::Omit)?;
        let ce = cross_entropy(&result.logits, label).0;
        let prediction = argmax(&result.logits);
        metric.ce += ce;
        metric.correct += usize::from(prediction == label);
        metric.maximum_mass_error = metric.maximum_mass_error.max(result.maximum_mass_error);
        write!(writer, "{sample},{label},{ce:.17e},{prediction}")?;
        for value in result.features.iter().chain(result.logits.iter()) {
            write!(writer, ",{value:.17e}")?;
        }
        writeln!(writer)?;
    }
    writer.flush()?;
    metric.ce /= metric.examples as f64;
    Ok(metric)
}

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 4 {
        return Err(
            "usage: pilot INITIALIZER FIT_INPUTS DEVELOPMENT_INPUTS NEW_OUTPUT_DIRECTORY".into(),
        );
    }
    let out = Path::new(&args[3]);
    std::fs::create_dir(out)?;
    let original = read_initializer(Path::new(&args[0]))?;
    let fit = Data::load(Path::new(&args[1]), /*expected*/ 5999)?;
    let development = Data::load(Path::new(&args[2]), /*expected*/ 1495)?;
    let fit_panel: Vec<_> = (0..256).map(|i| (37 * i + 17) % 1000).collect();
    let development_panel: Vec<_> = (0..1495).collect();
    let initial = Network::from_research_initializer(original)?;
    let initial_fit = evaluate(&initial, &fit, &fit_panel, &out.join("INITIAL_FIT.csv"))?;
    let initial_dev = evaluate(
        &initial,
        &development,
        &development_panel,
        &out.join("INITIAL_DEVELOPMENT.csv"),
    )?;
    write_parameters(&out.join("INITIAL.parameters.f64le"), &original)?;
    let mut parameters = original;
    let mut trace = BufWriter::new(std::fs::File::create(out.join("TRAINING_TRACE.csv"))?);
    writeln!(
        trace,
        "update,first_source_index,last_source_index,mean_batch_ce,gradient_l2,parameter_change_l2,maximum_mass_error,reverse_steps,elapsed_train_seconds"
    )?;
    let mut gradient_log = BufWriter::new(std::fs::File::create(out.join("GRADIENTS.csv"))?);
    writeln!(gradient_log, "update,parameter,gradient")?;
    let train_start = Instant::now();
    let mut reverse_steps = 0;
    let mut maximum_mass_error = 0.0_f64;
    for update in 0..24 {
        let net = Network::from_research_initializer(parameters)?;
        let mut mean_gradient = [0.0_f64; 166];
        let mut mean_loss = 0.0;
        for j in 0..32 {
            let sample = (37 * (32 * update + j) + 17) % 1000;
            let (input, label) = fit.sample(sample)?;
            let linear = Linearization::new(&net, &input)?;
            let (ce, seed) = cross_entropy(&linear.primal().logits, label);
            let gradient = linear.pullback(&seed)?;
            mean_loss += ce / 32.0;
            reverse_steps += gradient.reverse_steps;
            maximum_mass_error = maximum_mass_error.max(linear.primal().maximum_mass_error);
            for coordinate in 0..166 {
                mean_gradient[coordinate] += gradient.parameters[coordinate] / 32.0;
            }
        }
        let next = std::array::from_fn(|i| parameters[i] - 0.01 * mean_gradient[i]);
        Network::from_research_initializer(next)?;
        let gradient_l2 = mean_gradient.iter().map(|x| x * x).sum::<f64>().sqrt();
        let change_l2 = parameters
            .iter()
            .zip(next.iter())
            .map(|(a, b)| (a - b).powi(2))
            .sum::<f64>()
            .sqrt();
        for (coordinate, gradient) in mean_gradient.iter().enumerate() {
            writeln!(gradient_log, "{update},{coordinate},{gradient:.17e}")?;
        }
        gradient_log.flush()?;
        parameters = next;
        write_parameters(
            &out.join(format!("UPDATE_{update:02}.parameters.f64le")),
            &parameters,
        )?;
        let first = (37 * (32 * update) + 17) % 1000;
        let last = (37 * (32 * update + 31) + 17) % 1000;
        writeln!(
            trace,
            "{update},{first},{last},{mean_loss:.17e},{gradient_l2:.17e},{change_l2:.17e},{maximum_mass_error:.17e},{reverse_steps},{:.17e}",
            train_start.elapsed().as_secs_f64()
        )?;
        trace.flush()?;
    }
    let train_seconds = train_start.elapsed().as_secs_f64();
    let final_net = Network::from_research_initializer(parameters)?;
    let final_fit = evaluate(&final_net, &fit, &fit_panel, &out.join("FINAL_FIT.csv"))?;
    let final_dev = evaluate(
        &final_net,
        &development,
        &development_panel,
        &out.join("FINAL_DEVELOPMENT.csv"),
    )?;
    write_parameters(&out.join("FINAL.parameters.f64le"), &parameters)?;
    let body_changed = parameters[..76]
        .iter()
        .zip(original[..76].iter())
        .filter(|(a, b)| a.to_bits() != b.to_bits())
        .count();
    let head_changed = parameters[76..]
        .iter()
        .zip(original[76..].iter())
        .filter(|(a, b)| a.to_bits() != b.to_bits())
        .count();
    let mut summary = BufWriter::new(std::fs::File::create(out.join("SUMMARY.tsv"))?);
    let metadata = [
        ("profile", network::PROFILE.to_owned()),
        ("status", "completed_fixed_endpoint".to_owned()),
        ("updates", "24".to_owned()),
        ("batch_size", "32".to_owned()),
        ("learning_rate", "0.01".to_owned()),
        ("optimized_parameters", "166".to_owned()),
        ("body_parameters_changed", body_changed.to_string()),
        ("head_parameters_changed", head_changed.to_string()),
        ("retained_training_forwards", "768".to_owned()),
        ("vjp_calls", "768".to_owned()),
        ("reverse_steps", reverse_steps.to_string()),
        ("omitted_evaluation_forwards", "3502".to_owned()),
        ("development_evaluations", "2".to_owned()),
        ("initial_fit_ce", initial_fit.ce.to_string()),
        ("initial_fit_correct", initial_fit.correct.to_string()),
        ("final_fit_ce", final_fit.ce.to_string()),
        ("final_fit_correct", final_fit.correct.to_string()),
        ("initial_development_ce", initial_dev.ce.to_string()),
        (
            "initial_development_correct",
            initial_dev.correct.to_string(),
        ),
        ("final_development_ce", final_dev.ce.to_string()),
        ("final_development_correct", final_dev.correct.to_string()),
        (
            "maximum_training_mass_error",
            maximum_mass_error.to_string(),
        ),
        (
            "maximum_evaluation_mass_error",
            initial_fit
                .maximum_mass_error
                .max(initial_dev.maximum_mass_error)
                .max(final_fit.maximum_mass_error)
                .max(final_dev.maximum_mass_error)
                .to_string(),
        ),
        ("training_seconds", train_seconds.to_string()),
        (
            "native_seconds_before_summary_write",
            started.elapsed().as_secs_f64().to_string(),
        ),
        (
            "selection",
            "none; final fixed24-update checkpoint retained regardless of development".to_owned(),
        ),
    ];
    for (key, value) in metadata {
        writeln!(summary, "{key}\t{value}")?;
    }
    summary.flush()?;
    println!(
        "reflected all166 BP complete: fit CE {} -> {}, development CE {} -> {}",
        initial_fit.ce, final_fit.ce, initial_dev.ce, final_dev.ce
    );
    Ok(())
}
