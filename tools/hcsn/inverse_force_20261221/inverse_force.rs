//! Forward-only worker for preregistered inverse-force regression editing.
mod force_collocation;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../qvi_sensitivity_20261221/training_common.rs"]
mod training_common;

use hcsn_qvi::Model;
use hcsn_qvi::TraceMode;
use hcsn_qvi::PARAMETERS;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;
use training_common::argmax;
use training_common::cross_entropy;
use training_common::load_data;

// The shared fixture/CE module also declares unused pilot helpers requiring
// these aliases. No tangent, reverse or autodiff module is imported here.
const BODY: usize = 76;
const K: usize = 4;
const EXAMPLES: usize = 1495;
const FIT: usize = 5999;
const PANEL: usize = 256;
const TICKS: usize = 80;
const GAIN_MIN: f64 = 1e-8;
type Basis = [[f64; PARAMETERS]; K];
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn panel_index(position: usize) -> usize {
    (37 * position + 17) % 1000
}

enum Dataset {
    FitPanel,
    Development,
}

fn features(
    model_path: &Path,
    input_path: &Path,
    output_path: &Path,
    dataset: Dataset,
) -> Result<String> {
    let started = Instant::now();
    let model = Model::decode(&std::fs::read(model_path)?)?;
    let (expected, count, name) = match dataset {
        Dataset::FitPanel => (FIT, PANEL, "fit_panel"),
        Dataset::Development => (EXAMPLES, EXAMPLES, "development"),
    };
    let data = load_data(input_path, expected)?;
    let mut writer = BufWriter::new(std::fs::File::create(output_path)?);
    writeln!(
        writer,
        "sample,label,f0,f1,f2,f3,f4,f5,f6,f7,l0,l1,l2,l3,l4,l5,l6,l7,l8,l9"
    )?;
    let mut loss = 0.0;
    let mut correct = 0;
    let mut max_mass = 0.0_f64;
    for position in 0..count {
        let sample = match dataset {
            Dataset::FitPanel => panel_index(position),
            Dataset::Development => position,
        };
        let output = model.forward(&data.inputs[sample], TraceMode::Omit)?;
        let label = data.labels[sample];
        loss += cross_entropy(&output.logits, label).0;
        correct += usize::from(argmax(&output.logits) == label);
        max_mass = max_mass.max(output.maximum_mass_error);
        write!(writer, "{sample},{label}")?;
        for value in output.features.iter().chain(output.logits.iter()) {
            write!(writer, ",{value}")?;
        }
        writeln!(writer)?;
    }
    writer.flush()?;
    let mean_ce = loss / count as f64;
    let accuracy = correct as f64 / count as f64;
    let seconds = started.elapsed().as_secs_f64();
    Ok(format!(
        "{{\"operation\":\"features\",\"dataset\":\"{name}\",\"examples\":{count},\"mean_ce\":{mean_ce},\"correct\":{correct},\"accuracy\":{accuracy},\"maximum_mass_error\":{max_mass},\"omitted_forward_examples\":{count},\"retained_forward_examples\":0,\"forced_steps\":0,\"forced_phase_calls\":0,\"native_seconds\":{seconds}}}"
    ))
}

fn patch(model_path: &Path, coefficients_path: &Path, output_path: &Path) -> Result<String> {
    let started = Instant::now();
    let model = Model::decode(&std::fs::read(model_path)?)?;
    let coefficients: Vec<f64> = std::fs::read_to_string(coefficients_path)?
        .split_whitespace()
        .map(str::parse)
        .collect::<std::result::Result<_, _>>()?;
    if coefficients.len() != 32 || coefficients.iter().any(|x| !x.is_finite()) {
        return Err("expected 32 finite effective coefficients".into());
    }
    let mut parameters = *model.parameters();
    let mut allowed = [false; PARAMETERS];
    for upper in 0..4 {
        let cell = upper + 4;
        let row = &coefficients[upper * 8..upper * 8 + 8];
        let mut indices = [0; 8];
        indices[0] = 20 + cell;
        indices[1] = 44 + cell;
        for lower in 0..4 {
            indices[2 + lower] = 52 + 4 * upper + lower;
        }
        indices[6] = 28 + 2 * cell;
        indices[7] = 29 + 2 * cell;
        for j in 0..8 {
            let value = if j < 6 {
                row[j]
            } else {
                if row[j] < GAIN_MIN {
                    return Err("effective gain below registered bound".into());
                }
                if row[j] > 20.0 {
                    row[j] + (-(-row[j]).exp()).ln_1p()
                } else {
                    row[j].exp_m1().ln()
                }
            };
            parameters[indices[j]] = value;
            allowed[indices[j]] = true;
        }
    }
    let updated = Model::from_parameters(parameters)?;
    let forbidden_changes = (0..PARAMETERS)
        .filter(|&i| {
            !allowed[i] && updated.parameters()[i].to_bits() != model.parameters()[i].to_bits()
        })
        .count();
    if forbidden_changes != 0 {
        return Err("frozen parameter changed".into());
    }
    std::fs::write(output_path, updated.encode())?;
    let seconds = started.elapsed().as_secs_f64();
    Ok(format!(
        "{{\"operation\":\"patch\",\"mutable_parameters\":32,\"forbidden_changes\":{forbidden_changes},\"native_seconds\":{seconds}}}"
    ))
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let arg = |index| {
        args.get(index)
            .map(String::as_str)
            .ok_or("missing worker argument")
    };
    let operation = arg(1)?;
    let report = match operation {
        "inspect" => {
            let model = Model::decode(&std::fs::read(arg(2)?)?)?;
            let report = format!(
                "{{\"operation\":\"inspect\",\"parameters\":{:?}}}",
                model.parameters()
            );
            std::fs::write(arg(3)?, &report)?;
            report
        }
        "features" => features(
            Path::new(arg(2)?),
            Path::new(arg(3)?),
            Path::new(arg(4)?),
            Dataset::FitPanel,
        )?,
        "evaluate" => features(
            Path::new(arg(2)?),
            Path::new(arg(3)?),
            Path::new(arg(4)?),
            Dataset::Development,
        )?,
        "patch" => patch(Path::new(arg(2)?), Path::new(arg(3)?), Path::new(arg(4)?))?,
        "collocate" => force_collocation::collocate(
            Path::new(arg(2)?),
            Path::new(arg(3)?),
            Path::new(arg(4)?),
            arg(5)?.parse()?,
            Path::new(arg(6)?),
        )?,
        _ => return Err("unknown inverse-force worker operation".into()),
    };
    println!("{report}");
    Ok(())
}
