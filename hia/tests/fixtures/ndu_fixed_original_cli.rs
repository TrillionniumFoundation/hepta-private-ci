//! Binary adapter around the actual, separately compiled original crates.
//! Input is a sequence of two little-endian i64 words. Output is version,
//! arithmetic status and raw i64 bits, each a little-endian u64 word.
//! No NDU arithmetic, replacement type, or replacement error is defined here.

use codex_hepta_ndu::mul_q32_ties_even;
use codex_hepta_ndu::NduError;
use codex_hepta_types::FixedQ32;
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::io::{self};

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input)?;
    if input.len() % 16 != 0 {
        return Err("original oracle input is not a complete pair sequence".into());
    }
    let mut output = io::BufWriter::new(io::stdout().lock());
    for pair in input.chunks_exact(16) {
        let left = i64::from_le_bytes(pair[..8].try_into()?);
        let right = i64::from_le_bytes(pair[8..].try_into()?);
        let (status, raw) =
            match mul_q32_ties_even(FixedQ32::from_raw(left), FixedQ32::from_raw(right)) {
                Ok(value) => (0_u64, value.raw()),
                Err(NduError::Arithmetic) => (1_u64, 0_i64),
                Err(error) => return Err(error.into()),
            };
        output.write_all(&1_u64.to_le_bytes())?;
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&raw.to_le_bytes())?;
    }
    output.flush()?;
    Ok(())
}
