//! Fixed 768-example upper-32 raw-coordinate SGD reference for inverse-force editing.
//! This is a standalone rustc driver; it does not modify the original runtime.
mod baseline_common;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../qvi_sensitivity_20261221/reverse.rs"]
mod reverse;
#[path = "../qvi_sensitivity_20261221/tangent.rs"]
mod tangent;
#[path = "../qvi_sensitivity_20261221/training_common.rs"]
mod training_common;

use baseline_common::evaluate_indices;
use baseline_common::sha256;
use baseline_common::verify_file;
use baseline_common::write_predictions;
use hcsn_qvi::Model;
use hcsn_qvi::PARAMETERS;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;
use tangent::Linearization;
use training_common::argmax;
use training_common::cross_entropy;
use training_common::load_data;
use training_common::Counters;

const BODY: usize = 76;
const K: usize = 4;
const EXAMPLES: usize = 1495;
const FIT_EXAMPLES: usize = 5999;
const PANEL: usize = 256;
const STEPS: usize = 24;
const BATCH: usize = 32;
const RATE: f64 = 0.01;
const MUTABLE: [usize; 32] = [
    24, 25, 26, 27, 36, 37, 38, 39, 40, 41, 42, 43, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59,
    60, 61, 62, 63, 64, 65, 66, 67,
];
const RAW_SHA: &str = "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299";
const FIT_SHA: &str = "02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b";
const DEV_SHA: &str = "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6";
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
type Basis = [[f64; PARAMETERS]; K];

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: baseline_reverse fixtures_dir fit_inputs.bin new_output_dir".into());
    }
    let fixtures = Path::new(&args[1]);
    let fit_path = Path::new(&args[2]);
    let output_dir = Path::new(&args[3]);
    std::fs::create_dir_all(output_dir)?;
    if std::fs::read_dir(output_dir)?.next().is_some() {
        return Err("baseline output directory must be empty; preserve previous attempts".into());
    }
    std::fs::write(output_dir.join("STARTED.json"),
                   "{\"schema\":\"hcsn.inverse-force.baseline.started.v1\",\"status\":\"started; completion requires BASELINE_RESULTS.json\"}\n")?;
    std::fs::write(
        output_dir.join("EXECUTED_PROTOCOL.json"),
        include_str!("PROTOCOL.json"),
    )?;
    let raw_path = fixtures.join("trained_raw.hcsnq");
    let development_path = fixtures.join("development_inputs.bin");
    verify_file(&raw_path, RAW_SHA)?;
    verify_file(fit_path, FIT_SHA)?;
    verify_file(&development_path, DEV_SHA)?;
    let raw = Model::decode(&std::fs::read(&raw_path)?)?;
    let fit = load_data(fit_path, FIT_EXAMPLES)?;
    let development = load_data(&development_path, EXAMPLES)?;
    let panel: Vec<_> = (0..PANEL)
        .map(|position| (37 * position + 17) % 1000)
        .collect();
    let development_indices: Vec<_> = (0..EXAMPLES).collect();
    let mut counters = Counters::default();
    let setup_seconds = started.elapsed().as_secs_f64();
    let initial_started = Instant::now();
    let initial_fit = evaluate_indices(&raw, &fit, &panel, &mut counters)?;
    let initial_seconds = initial_started.elapsed().as_secs_f64();
    let mut records = BufWriter::new(std::fs::File::create(output_dir.join("steps.csv"))?);
    write!(
        records,
        "step,preupdate_batch_ce,preupdate_batch_correct,step_seconds"
    )?;
    for prefix in ["gradient", "before", "after"] {
        for index in MUTABLE {
            write!(records, ",{prefix}_raw_{index}")?;
        }
    }
    writeln!(records)?;
    let training_started = Instant::now();
    let mut parameters = *raw.parameters();
    for step in 0..STEPS {
        let step_started = Instant::now();
        let model = Model::from_parameters(parameters)?;
        let before = MUTABLE.map(|index| parameters[index]);
        let mut gradient = [0.0; 32];
        let mut loss = 0.0;
        let mut correct = 0;
        for position in 0..BATCH {
            let panel_position = (step * BATCH + position) % PANEL;
            let sample = panel[panel_position];
            let linear = Linearization::new(&model, &fit.inputs[sample])?;
            counters.retained += 1;
            let (sample_loss, cotangent) = cross_entropy(&linear.primal.logits, fit.labels[sample]);
            if !sample_loss.is_finite() {
                return Err("nonfinite training CE".into());
            }
            let full = linear.vjp(&cotangent)?;
            counters.vjp += 1;
            counters.training += 1;
            for (slot, &index) in MUTABLE.iter().enumerate() {
                gradient[slot] += full.parameters[index];
            }
            loss += sample_loss;
            correct += usize::from(argmax(&linear.primal.logits) == fit.labels[sample]);
        }
        loss /= BATCH as f64;
        for (slot, &index) in MUTABLE.iter().enumerate() {
            gradient[slot] /= BATCH as f64;
            parameters[index] -= RATE * gradient[slot];
        }
        if !loss.is_finite()
            || gradient
                .iter()
                .chain(parameters.iter())
                .any(|x| !x.is_finite())
        {
            return Err("nonfinite SGD update; no clipping or recovery applied".into());
        }
        Model::from_parameters(parameters)?;
        counters.updates += 1;
        let after = MUTABLE.map(|index| parameters[index]);
        write!(
            records,
            "{step},{loss},{correct},{}",
            step_started.elapsed().as_secs_f64()
        )?;
        for values in [&gradient, &before, &after] {
            for value in values {
                write!(records, ",{value}")?;
            }
        }
        writeln!(records)?;
        records.flush()?;
    }
    records.flush()?;
    let training_seconds = training_started.elapsed().as_secs_f64();
    let model = Model::from_parameters(parameters)?;
    let final_fit_started = Instant::now();
    let final_fit = evaluate_indices(&model, &fit, &panel, &mut counters)?;
    let final_fit_seconds = final_fit_started.elapsed().as_secs_f64();
    let development_started = Instant::now();
    let final_development =
        evaluate_indices(&model, &development, &development_indices, &mut counters)?;
    let development_seconds = development_started.elapsed().as_secs_f64();
    let frozen_changes = (0..PARAMETERS)
        .filter(|i| !MUTABLE.contains(i))
        .filter(|&i| parameters[i].to_bits() != raw.parameters()[i].to_bits())
        .count();
    let counters_ok = counters.retained == 768
        && counters.omitted == 2007
        && counters.vjp == 768
        && counters.jvp == 0
        && counters.fd == 0
        && counters.training == 768
        && counters.evaluation == 2007
        && counters.updates == 24;
    let artifact_started = Instant::now();
    let model_path = output_dir.join("baseline_final.hcsnq");
    std::fs::write(&model_path, model.encode())?;
    write_predictions(
        &output_dir.join("initial_fit.csv"),
        "fit_panel",
        &fit,
        &panel,
        &initial_fit,
    )?;
    write_predictions(
        &output_dir.join("final_fit.csv"),
        "fit_panel",
        &fit,
        &panel,
        &final_fit,
    )?;
    write_predictions(
        &output_dir.join("final_development.csv"),
        "exposed_development",
        &development,
        &development_indices,
        &final_development,
    )?;
    let final_sha = sha256(&model_path)?;
    let artifact_seconds = artifact_started.elapsed().as_secs_f64();
    let before_summary = started.elapsed().as_secs_f64();
    let passed = counters_ok && frozen_changes == 0;
    let summary = format!(concat!(
        "{{\"schema\":\"hcsn.inverse-force.baseline.results.v1\",",
        "\"route\":\"reverse_sgd_upper32_raw\",\"mutable_raw_indices\":{:?},",
        "\"steps\":24,\"batch_size\":32,\"learning_rate\":0.01,\"fit_panel_indices\":{:?},",
        "\"initial_fit\":{},\"final_fit\":{},\"final_development\":{},",
        "\"input_sha256\":{{\"raw\":\"{}\",\"fit\":\"{}\",\"development\":\"{}\"}},",
        "\"final_checkpoint_sha256\":\"{}\",\"frozen_parameter_changes\":{},",
        "\"counters_ok\":{},\"counters\":{},",
        "\"seconds\":{{\"setup\":{},\"initial_fit\":{},\"training\":{},\"final_fit\":{},",
        "\"final_development\":{},\"final_artifacts_before_summary\":{},\"before_summary\":{}}},",
        "\"environment\":{{\"os\":\"{}\",\"arch\":\"{}\"}},",
        "\"interpretation\":\"fixed 768-example gradient-query reference; no matched-wall-time or matched-geometry claim\",",
        "\"development_policy\":\"final model evaluated once; exposed development is not an independent test\",",
        "\"production_activation\":false,\"passed\":{}}}\n"),
        MUTABLE, panel, initial_fit.json(), final_fit.json(), final_development.json(),
        RAW_SHA, FIT_SHA, DEV_SHA, final_sha, frozen_changes, counters_ok, counters.json(),
        setup_seconds, initial_seconds, training_seconds, final_fit_seconds, development_seconds,
        artifact_seconds, before_summary, std::env::consts::OS, std::env::consts::ARCH, passed);
    std::fs::write(output_dir.join("BASELINE_RESULTS.json"), summary)?;
    let total_seconds = started.elapsed().as_secs_f64();
    let timing = format!(
        "{{\"wall_seconds\":{total_seconds},\"includes\":\"input verification/loading, every forward and VJP, evaluations, checkpoints, CSVs and BASELINE_RESULTS.json write\",\"excludes\":\"startup before main timer, this final timing receipt write, stdout, compiler/transfer/orchestration\"}}\n"
    );
    std::fs::write(output_dir.join("BASELINE_TIMING.json"), timing)?;
    println!("HCSN_UPPER32_BASELINE passed={passed} seconds={total_seconds}");
    if !passed {
        return Err("baseline counter or frozen-parameter invariant failed".into());
    }
    Ok(())
}
