//! Standalone arithmetic qualification harness; this is not crate integration.
//! Input: width, followed by exactly width*width signed i128 Gram entries.

use std::io::Read;
use std::time::Instant;

#[path = "head_charpoly_psd_math.rs"]
mod head_charpoly_psd_math;

fn run() -> Result<(), String> {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).map_err(|error| error.to_string())?;
    let mut words = input.split_whitespace();
    let width: usize = words.next().ok_or("missing width")?.parse().map_err(|_| "invalid width")?;
    if !(1..=65).contains(&width) {
        return Err("width outside [1,65]".into());
    }
    let mut gram = Vec::with_capacity(width * width);
    for _ in 0..width * width {
        gram.push(words.next().ok_or("missing Gram entry")?.parse::<i128>().map_err(|_| "invalid Gram entry")?);
    }
    if words.next().is_some() {
        return Err("unexpected trailing input".into());
    }
    let begin = Instant::now();
    let check = head_charpoly_psd_math::verify_charpoly_psd(width, &gram).map_err(|error| error.to_string())?;
    let elapsed = begin.elapsed().as_secs_f64();
    println!(
        "{{\"schema\":\"hepta.pft.charpoly-native-core-harness.v1\",\"rank\":{},\"verification_primes\":{},\"coefficient_bound_bits\":{},\"entry_bound_exponent\":{},\"crt_modulus_bits\":{},\"core_elapsed_seconds\":{},\"transmitted_witness_bytes\":0,\"crate_integration_claimed\":false}}",
        check.rank,
        check.verification_primes,
        check.coefficient_bound_bits,
        check.entry_bound_exponent,
        check.crt_modulus_bits,
        elapsed,
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}

