//! Matched native PSD arithmetic comparison. Both paths receive the same G.
//! Input parsing, canonical proof encoding, and stdout are outside timed calls.
//! This does not benchmark training, distributed transport, or crate integration.

use std::io::Read;
use std::str::FromStr;
use std::str::SplitWhitespace;
use std::time::Instant;

#[path = "head_exact_psd_math.rs"]
mod head_exact_psd_math;
#[path = "head_charpoly_psd_math.rs"]
mod head_charpoly_psd_math;

use head_exact_psd_math::HeadPsdIntegerSignV1;
use head_exact_psd_math::HeadPsdIntegerV1;

fn take<T: FromStr>(words: &mut SplitWhitespace<'_>, label: &str) -> Result<T, String> {
    words.next().ok_or_else(|| format!("missing {label}"))?
        .parse().map_err(|_| format!("invalid {label}"))
}

fn integer(words: &mut SplitWhitespace<'_>) -> Result<HeadPsdIntegerV1, String> {
    let sign = match take::<u32>(words, "sign")? {
        0 => HeadPsdIntegerSignV1::Nonnegative,
        1 => HeadPsdIntegerSignV1::Negative,
        _ => return Err("sign must be 0 or 1".into()),
    };
    let length: usize = take(words, "limb count")?;
    if length > 320 {
        return Err("integer exceeds 320 limbs".into());
    }
    let limbs = (0..length).map(|_| take(words, "u32 limb")).collect::<Result<Vec<_>, _>>()?;
    HeadPsdIntegerV1::from_le_words(sign, limbs).map_err(|error| error.to_string())
}

fn run() -> Result<(), String> {
    let mut input = String::new();
    std::io::stdin().take(16_777_217).read_to_string(&mut input).map_err(|error| error.to_string())?;
    if input.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let mut words = input.split_whitespace();
    let width: usize = take(&mut words, "width")?;
    if !(1..=65).contains(&width) {
        return Err("width outside [1,65]".into());
    }
    let gram = (0..width * width).map(|_| take::<i128>(&mut words, "Gram entry")).collect::<Result<Vec<_>, _>>()?;
    let transform = (0..width * width).map(|_| integer(&mut words)).collect::<Result<Vec<_>, _>>()?;
    let diagonal = (0..width).map(|_| integer(&mut words)).collect::<Result<Vec<_>, _>>()?;
    if words.next().is_some() {
        return Err("unexpected trailing input".into());
    }
    let mut encoding = Vec::new();
    let mut canonical_witness_bytes = 0_usize;
    let mut negative_witness_words = 0_usize;
    for value in transform.iter().chain(&diagonal) {
        canonical_witness_bytes += 5 + 4 * value.words_le().len();
        negative_witness_words += usize::from(value.sign() == HeadPsdIntegerSignV1::Negative);
        value.append_canonical(&mut encoding);
    }
    if encoding.len() != canonical_witness_bytes {
        return Err("canonical encoding byte count mismatch".into());
    }
    drop(encoding);
    let mut expected_rank = None;
    for repetition in 1..=3 {
        let begin = Instant::now();
        let check = head_exact_psd_math::verify_exact_psd(width, &gram, &transform, &diagonal)
            .map_err(|error| format!("congruence: {error}"))?;
        let elapsed = begin.elapsed().as_secs_f64();
        if let Some(rank) = expected_rank
            && rank != check.rank
        {
            return Err("congruence rank changed".into());
        }
        expected_rank = Some(check.rank);
        println!(
            "{{\"algorithm\":\"exact_congruence\",\"repetition\":{repetition},\"rank\":{},\"verification_primes\":{},\"residual_bound_bits\":{},\"core_elapsed_seconds\":{elapsed}}}",
            check.rank, check.verification_primes, check.residual_bound_bits
        );
        let begin = Instant::now();
        let check = head_charpoly_psd_math::verify_charpoly_psd(width, &gram)
            .map_err(|error| format!("charpoly: {error}"))?;
        let elapsed = begin.elapsed().as_secs_f64();
        if expected_rank != Some(check.rank) {
            return Err("the two exact paths returned different ranks".into());
        }
        println!(
            "{{\"algorithm\":\"characteristic_polynomial\",\"repetition\":{repetition},\"rank\":{},\"verification_primes\":{},\"coefficient_bound_bits\":{},\"entry_bound_exponent\":{},\"crt_modulus_bits\":{},\"core_elapsed_seconds\":{elapsed}}}",
            check.rank, check.verification_primes, check.coefficient_bound_bits,
            check.entry_bound_exponent, check.crt_modulus_bits
        );
    }
    println!(
        "{{\"summary\":true,\"gram_width\":{width},\"canonical_congruence_witness_bytes\":{canonical_witness_bytes},\"negative_witness_words\":{negative_witness_words},\"charpoly_transmitted_witness_bytes\":0,\"standalone_core_only\":true,\"training_benchmark\":false}}"
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
