//! New-coordinate CE qualification only; no training or development access.
use crate::batch::Arm;
use crate::batch::Sample;
use crate::batch::{self};
use crate::coordinates;
use crate::data::Data;
use crate::data::Result;
use crate::data::{self};
use crate::network::Network;
use crate::network::TraceMode;
use crate::records::Ledger;
use crate::records::Metric;
use crate::records::{self};
use std::fs::File;
use std::fs::{self};
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;

const LIMIT: f64 = 5e-6;
const SAMPLE: usize = 17;

pub fn run(initializer: &Path, fit_path: &Path, ledger: &mut Ledger) -> Result<(String, bool)> {
    let parameters = data::read_initializer(initializer)?;
    let effective = coordinates::extract(&parameters)?;
    let installed = coordinates::install(&parameters, &effective)?;
    let shifted = coordinates::shifted(&parameters, &[[0.0; 8]; 4], 1.0)?;
    let identity_install = parameters
        .iter()
        .zip(installed)
        .all(|(x, y)| x.to_bits() == y.to_bits());
    let identity_shift = parameters
        .iter()
        .zip(shifted)
        .all(|(x, y)| x.to_bits() == y.to_bits());
    let directory = ledger.directory.clone();
    fs::copy(initializer, directory.join("INITIALIZER.f64le"))?;
    records::save_json(
        &directory.join("IDENTITY.json"),
        &records::object(&[
            ("install_extracted_full166", identity_install.to_string()),
            ("zero_direction_full166", identity_shift.to_string()),
            ("initial_effective", batch::effective_json(&effective)),
        ]),
    )?;
    if !identity_install || !identity_shift {
        return Err("zero-edit raw identity failed".into());
    }
    let fit = Data::load(fit_path, 5999)?;
    let (inputs, label) = fit.sample(SAMPLE)?;
    if label != 2 || inputs.len() != 80 {
        return Err("registered preflight sample mismatch".into());
    }
    let samples = [Sample {
        index: SAMPLE,
        label,
        inputs,
    }];
    let network = Network::from_research_initializer(parameters)?;
    let baseline = batch::baseline(&network, &samples, Arm::BpSearch, &directory, ledger)?;
    let gradient = baseline
        .effective_gradient
        .ok_or("missing preflight effective gradient")?;
    fs::create_dir(directory.join("perturbations"))?;
    let mut writer = BufWriter::new(File::create(directory.join("CHECKS.csv"))?);
    writeln!(writer, "check,upper,column,raw_parameter_index,step,current_effective,requested_plus,requested_minus,installed_plus,installed_minus,analytic_effective_gradient,plus_CE,minus_CE,central_difference,scaled_error,passed,plus_frozen134,minus_frozen134")?;
    let mut predictions = records::prediction_writer(&directory.join("PERTURBED_PREDICTIONS.csv"))?;
    let mut prediction_metric = Metric::default();
    let mut checks = 0;
    let mut failures = 0;
    let mut maximum_error = 0.0_f64;
    for upper in 0..4 {
        for column in 0..8 {
            for step in [1e-5_f64, 1e-6_f64] {
                let mut plus = effective;
                plus[upper][column] += step;
                let mut minus = effective;
                minus[upper][column] -= step;
                let plus_parameters = coordinates::install(&parameters, &plus)?;
                let minus_parameters = coordinates::install(&parameters, &minus)?;
                let plus_effective = coordinates::extract(&plus_parameters)?;
                let minus_effective = coordinates::extract(&minus_parameters)?;
                let plus_frozen = coordinates::frozen_equal(&parameters, &plus_parameters);
                let minus_frozen = coordinates::frozen_equal(&parameters, &minus_parameters);
                let base = directory.join("perturbations").join(format!("{checks:02}"));
                data::write_parameters(&base.with_extension("plus.f64le"), &plus_parameters)?;
                data::write_parameters(&base.with_extension("minus.f64le"), &minus_parameters)?;
                let plus_network = Network::from_research_initializer(plus_parameters)?;
                let minus_network = Network::from_research_initializer(minus_parameters)?;
                let plus_output =
                    ledger.forward(&plus_network, &samples[0].inputs, TraceMode::Omit)?;
                let minus_output =
                    ledger.forward(&minus_network, &samples[0].inputs, TraceMode::Omit)?;
                records::record_prediction(
                    &mut predictions,
                    &mut prediction_metric,
                    SAMPLE,
                    label,
                    &plus_output,
                )?;
                records::record_prediction(
                    &mut predictions,
                    &mut prediction_metric,
                    SAMPLE,
                    label,
                    &minus_output,
                )?;
                let plus_loss = data::cross_entropy(&plus_output.logits, label).0;
                let minus_loss = data::cross_entropy(&minus_output.logits, label).0;
                let finite_difference = (plus_loss - minus_loss) / (2.0 * step);
                let analytic = gradient[upper][column];
                let error = (analytic - finite_difference).abs()
                    / (1.0 + analytic.abs() + finite_difference.abs());
                let passed = error.is_finite() && error <= LIMIT && plus_frozen && minus_frozen;
                if !passed {
                    failures += 1;
                }
                if error.is_finite() {
                    maximum_error = maximum_error.max(error);
                }
                let index = coordinates::parameter_index(upper, column);
                writeln!(writer, "{checks},{upper},{column},{index},{step:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{analytic:.17e},{plus_loss:.17e},{minus_loss:.17e},{finite_difference:.17e},{error:.17e},{passed},{plus_frozen},{minus_frozen}",
                    effective[upper][column], plus[upper][column], minus[upper][column], plus_effective[upper][column], minus_effective[upper][column])?;
                checks += 1;
                writer.flush()?;
                predictions.flush()?;
            }
        }
    }
    let passed = checks == 64 && failures == 0;
    Ok((
        records::object(&[
            ("checks", checks.to_string()),
            ("failures", failures.to_string()),
            ("maximum_scaled_error", records::number(maximum_error)),
            ("limit", records::number(LIMIT)),
            ("baseline", baseline.metric.json()),
            ("zero_edit_full166_identity", "true".to_owned()),
            (
                "prediction_order",
                records::quote("Two rows per CHECKS row: plus then minus"),
            ),
        ]),
        passed,
    ))
}
