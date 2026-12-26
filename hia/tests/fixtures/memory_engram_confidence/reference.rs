//! Execute the frozen original confidence function with the original Q32 types.
//! The two-field node is its complete read projection, not a product-owner mock.
#![allow(dead_code)]

#[path = "fixed.rs"]
mod fixed;

use fixed::FixedQ32;
use fixed::ProbabilityQ32;
use std::io::Read;
use std::io::Write;
use std::io::{self};

#[derive(Debug)]
enum EngramErrorV1 {
    Arithmetic,
}

struct ActiveEngramNodeV1 {
    activation: FixedQ32,
    confidence: ProbabilityQ32,
}

include!("active_confidence.rs");

fn word(input: &[u8], offset: usize) -> Result<u64, &'static str> {
    let bytes: [u8; 8] = input
        .get(offset..offset + 8)
        .ok_or("truncated word")?
        .try_into()
        .map_err(|_| "word extent")?;
    Ok(u64::from_le_bytes(bytes))
}

fn run(input: &[u8]) -> Result<Vec<u8>, &'static str> {
    let mut cursor = 0usize;
    let mut output = Vec::new();
    while cursor < input.len() {
        let header = input.get(cursor..cursor + 32).ok_or("truncated header")?;
        let count = usize::try_from(word(header, 8)?).map_err(|_| "node count")?;
        if word(header, 0)? != 1 || count > 448 || word(header, 16)? != 0 || word(header, 24)? != 0
        {
            return Err("invalid bounded frame");
        }
        let end = cursor + 32 + count * 16;
        let frame = input.get(cursor..end).ok_or("truncated rows")?;
        let mut nodes = Vec::with_capacity(count);
        for index in 0..count {
            let activation = word(frame, 32 + index * 16)?;
            let confidence = word(frame, 40 + index * 16)?;
            if activation > ProbabilityQ32::ONE.raw() {
                return Err("activation out of range");
            }
            nodes.push(ActiveEngramNodeV1 {
                activation: FixedQ32::from_raw(
                    i64::try_from(activation).map_err(|_| "activation")?,
                ),
                confidence: ProbabilityQ32::from_raw(confidence).map_err(|_| "probability")?,
            });
        }
        let (tag, value) = match active_confidence(&nodes) {
            Ok(probability) => (0u64, probability.raw()),
            Err(EngramErrorV1::Arithmetic) => (1u64, 0u64),
        };
        for value in [1u64, tag, value] {
            output.extend_from_slice(&value.to_le_bytes());
        }
        cursor = end;
    }
    Ok(output)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let output = run(&input).map_err(io::Error::other)?;
    io::stdout().write_all(&output)?;
    Ok(())
}
