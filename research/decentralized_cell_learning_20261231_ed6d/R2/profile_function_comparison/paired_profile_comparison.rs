//! Compare pinned absorbing/reflected profiles without editing any parameter.
#![forbid(unsafe_code)]
mod data;
mod hcsn_qvi;
mod network;
mod reflected_ops;
use std::collections::HashSet;
use std::fs::OpenOptions;
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::Instant;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 8 {
        return Err("usage: paired_profile_comparison initializer model input dataset_count ids selected_count output_csv".into());
    }
    let started = Instant::now();
    let parameters = data::read_initializer(Path::new(&args[1]))?;
    let model_bytes = std::fs::read(&args[2])?;
    let absorbing = hcsn_qvi::Model::decode(&model_bytes)?;
    if absorbing.encode() != model_bytes
        || absorbing.parameters().iter().zip(parameters.iter())
            .any(|(a,b)| a.to_bits() != b.to_bits()) {
        return Err("original model and initializer parameters differ".into());
    }
    let reflected = network::Network::from_research_initializer(parameters)?;
    if reflected.parameters().iter().zip(absorbing.parameters().iter())
        .any(|(a,b)| a.to_bits() != b.to_bits()) {
        return Err("profile parameter identity failed".into());
    }
    let expected: usize = args[4].parse()?;
    let dataset = data::Data::load(Path::new(&args[3]),expected)?;
    let indices: Vec<usize> = std::fs::read_to_string(&args[5])?
        .lines().map(str::parse).collect::<Result<_,_>>()?;
    let selected: usize = args[6].parse()?;
    if indices.is_empty() || indices.len() != selected
        || indices.iter().copied().collect::<HashSet<_>>().len() != selected {
        return Err("invalid, duplicate or incomplete selected indices".into());
    }
    let file = OpenOptions::new().write(true).create_new(true).open(&args[7])?;
    let mut writer = BufWriter::new(file);
    write!(writer,"sample,label,absorbing_prediction,reflected_prediction,absorbing_ce,reflected_ce")?;
    for prefix in ["af","rf"] {
        for i in 0..8 { write!(writer,",{prefix}{i}")?; }
    }
    for prefix in ["al","rl"] {
        for i in 0..10 { write!(writer,",{prefix}{i}")?; }
    }
    writeln!(writer)?;
    let mut absorbing_mass_error = 0.0_f64;
    let mut reflected_mass_error = 0.0_f64;
    let mut absorbing_minimum_probability = 1.0_f64;
    let mut reflected_minimum_probability = 1.0_f64;
    let mut absorbing_escape_max = 0.0_f64;
    let mut reflected_returned_upper_max = 0.0_f64;
    for index in &indices {
        let (input,label) = dataset.sample(*index)?;
        let a = absorbing.forward(&input,hcsn_qvi::TraceMode::Omit)
            .map_err(|e| format!("absorbing row {index}: {e}"))?;
        let r = reflected.forward(&input,network::TraceMode::Omit)
            .map_err(|e| format!("reflected row {index}: {e}"))?;
        let ap = data::argmax(&a.logits);
        let rp = data::argmax(&r.logits);
        let ac = data::cross_entropy(&a.logits,label).0;
        let rc = data::cross_entropy(&r.logits,label).0;
        if !ac.is_finite() || !rc.is_finite() { return Err("nonfinite loss".into()); }
        absorbing_mass_error = absorbing_mass_error.max(a.maximum_mass_error);
        reflected_mass_error = reflected_mass_error.max(r.maximum_mass_error);
        absorbing_minimum_probability = absorbing_minimum_probability.min(a.minimum_probability);
        reflected_minimum_probability = reflected_minimum_probability.min(r.minimum_probability);
        absorbing_escape_max = absorbing_escape_max.max(a.state.escape.iter().copied().fold(0.0,f64::max));
        reflected_returned_upper_max = reflected_returned_upper_max.max(r.returned_upper_total.iter().copied().fold(0.0,f64::max));
        write!(writer,"{index},{label},{ap},{rp},{ac:.17e},{rc:.17e}")?;
        for value in a.features.iter().chain(r.features.iter()).chain(a.logits.iter()).chain(r.logits.iter()) {
            write!(writer,",{value:.17e}")?;
        }
        writeln!(writer)?;
    }
    writer.flush()?;
    let n = indices.len();
    println!("{{\"schema\":\"hepta.profile-function-comparison.v1\",\"samples\":{n},\"model_forwards\":{},\"body_steps\":{},\"training_steps\":0,\"parameter_writes\":0,\"all_166_parameters_equal\":true,\"absorbing_mass_error\":{absorbing_mass_error:.17e},\"reflected_mass_error\":{reflected_mass_error:.17e},\"absorbing_minimum_probability\":{absorbing_minimum_probability:.17e},\"reflected_minimum_probability\":{reflected_minimum_probability:.17e},\"absorbing_escape_max\":{absorbing_escape_max:.17e},\"reflected_returned_upper_max\":{reflected_returned_upper_max:.17e},\"wall_seconds\":{:.17e}}}",2*n,160*n,started.elapsed().as_secs_f64());
    Ok(())
}
