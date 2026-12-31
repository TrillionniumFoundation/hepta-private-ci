//! Export frozen original reflected-body features; never edit parameters.
#![forbid(unsafe_code)]

#[path = "native_original/data.rs"]
mod data;
#[path = "native_original/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "native_original/network.rs"]
mod network;
#[path = "native_original/reflected_ops.rs"]
mod reflected_ops;

use std::fs::OpenOptions;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 6 {
        return Err(
            "usage: feature_export initializer input expected_count ids_file output_csv".into(),
        );
    }
    let started = Instant::now();
    let parameters = data::read_initializer(Path::new(&args[1]))?;
    let net = network::Network::from_research_initializer(parameters)?;
    let expected: usize = args[3].parse()?;
    let dataset = data::Data::load(Path::new(&args[2]), expected)?;
    let indices: Vec<usize> = std::fs::read_to_string(&args[4])?
        .lines()
        .map(str::parse)
        .collect::<Result<_, _>>()?;
    if indices.is_empty() {
        return Err("empty requested index list".into());
    }
    let file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[5])?;
    let mut writer = BufWriter::new(file);
    write!(writer, "sample,label")?;
    for index in 0..8 {
        write!(writer, ",f{index}")?;
    }
    for index in 0..10 {
        write!(writer, ",l{index}")?;
    }
    writeln!(writer)?;
    let mut largest_mass_error = 0.0_f64;
    let mut smallest_probability = 1.0_f64;
    for index in &indices {
        let (input, label) = dataset.sample(*index)?;
        let output = net
            .forward(&input, network::TraceMode::Omit)
            .map_err(|error| format!("row {index} forward failed: {error}"))?;
        largest_mass_error = largest_mass_error.max(output.maximum_mass_error);
        smallest_probability = smallest_probability.min(output.minimum_probability);
        write!(writer, "{index},{label}")?;
        for value in output.features.iter().chain(output.logits.iter()) {
            write!(writer, ",{value:.17e}")?;
        }
        writeln!(writer)?;
    }
    writer.flush()?;
    let count = indices.len();
    let steps = 80 * count;
    let wall_seconds = started.elapsed().as_secs_f64();
    println!(
        "{{\"completed_forwards\":{count},\"body_steps\":{steps},\"body_backwards\":0,\"maximum_mass_error\":{largest_mass_error:.17e},\"minimum_probability\":{smallest_probability:.17e},\"wall_seconds\":{wall_seconds:.17e}}}"
    );
    Ok(())
}
