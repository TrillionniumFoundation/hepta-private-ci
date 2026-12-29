// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
// Modified test composition. Contains check_inputs and calculate, unchanged,
// from hepta-runtime 28bcc3cf2a51cd0614c21a414a2e81b784299f82,
// src/mcp/weight_forward.rs:126..189. See LICENSE-APACHE-2.0.
// Standalone fixture for pinned local files. No network, subprocess or file writes.
// The caller must check full-file SHA256 first. No runtime or artifact publication.
use std::time::{Instant, Duration};
type Result<T> = std::result::Result<T, &'static str>;
macro_rules! bail {
    ($msg:literal) => { return Err($msg) };
}
const MAX_WEIGHTS: u64 = 1_048_576;
const MAX_MACS: u64 = 16_777_216;
const MAX_OUTPUT_VALUES: u64 = 16_384;

fn check_inputs(
	inputs: &[Vec<f32>],
	bias: Option<&[f32]>,
	outputs: usize,
	columns: usize,
) -> Result<u64> {
	if !(1..=4096).contains(&outputs)
		|| !(1..=4096).contains(&columns)
		|| !(1..=64).contains(&inputs.len())
		|| inputs
			.iter()
			.any(|row| row.len() != columns || row.iter().any(|value| !value.is_finite()))
		|| bias.is_some_and(|bias| {
			bias.len() != outputs || bias.iter().any(|value| !value.is_finite())
		}) {
		bail!("native linear inputs and bias must be finite and match the selected dimensions");
	}
	let count = (outputs as u64) * (columns as u64);
	let macs = (inputs.len() as u64) * count;
	if count > MAX_WEIGHTS
		|| macs > MAX_MACS
		|| (inputs.len() as u64) * (outputs as u64) > MAX_OUTPUT_VALUES
	{
		bail!("native linear batch exceeds the weight, 16777216 multiply-add or 16384 output-value budget");
	}
	Ok(macs)
}

fn calculate(
	weights: &[f32],
	inputs: &[Vec<f32>],
	bias: Option<&[f32]>,
	outputs: usize,
	columns: usize,
	deadline: Instant,
) -> Result<Vec<Vec<f32>>> {
	check_inputs(inputs, bias, outputs, columns)?;
	if weights.len() != outputs * columns || weights.iter().any(|value| !value.is_finite()) {
		bail!("native linear weights must be finite and match the selected dimensions");
	}
	let mut result = Vec::with_capacity(inputs.len());
	for input in inputs {
		let mut row = Vec::with_capacity(outputs);
		for (output, output_weights) in weights.chunks_exact(columns).enumerate() {
			if Instant::now() >= deadline {
				bail!("native linear computation exceeded its operation deadline");
			}
			let mut sum = 0_f32;
			for (weight, value) in output_weights.iter().zip(input) {
				sum += weight * value;
			}
			if let Some(bias) = bias {
				sum += bias[output];
			}
			if !sum.is_finite() {
				bail!("native linear result overflowed F32");
			}
			row.push(sum);
		}
		result.push(row);
	}
	Ok(result)
}

// The only accepted input is the canonical single-tensor HCSN research fixture.
fn decode(raw: &[u8], columns: usize) -> Vec<f32> {
    let length = 28 * columns * 4;
    let expected = format!(
        "{{\"hepta.cell.head\":{{\"dtype\":\"F32\",\"shape\":[28,{columns}],\"data_offsets\":[0,{length}]}}}} "
    );
    assert_eq!(expected.len(), 80);
    assert_eq!(raw.len(), 88 + length);
    assert_eq!(raw[..8], 80_u64.to_le_bytes());
    assert_eq!(&raw[8..88], expected.as_bytes());
    let values: Vec<_> = raw[88..].chunks_exact(4).map(|word|
        f32::from_le_bytes(word.try_into().expect("word length"))).collect();
    assert!(values.iter().all(|v| v.is_finite()));
    values
}

fn linear(raw: &[u8], columns: usize) -> Vec<Vec<u32>> {
    let weights = decode(raw, columns);
    let mut x = vec![vec![0.0; columns]; 12];
    for (n, row) in x.iter_mut().enumerate() {
        if n >= 4 {
            for (j, value) in row[..columns-2].iter_mut().enumerate() {
                *value = (((j*13+n*17)%127) as f32 - 63.0) / 128.0;
            }
            row[columns-2] = 1.0; // The trained head already includes a bias column.
        }
        row[columns-1] = [1.0, 0.5, 0.0, 0.375][n%4];
    }
    let outputs = calculate(&weights, &x, None, 28, columns,
        Instant::now() + Duration::from_secs(60)).expect("bounded F32 forward");
    outputs.into_iter().map(|row| row.into_iter().map(f32::to_bits).collect()).collect()
}

fn replace(parent: &[u8], offset: usize, from: f32, to: f32) -> Vec<u8> {
    let mut next = parent.to_vec();
    assert_eq!(parent[offset..offset+4], from.to_le_bytes());
    next[offset..offset+4].copy_from_slice(&to.to_le_bytes());
    assert_eq!(parent.iter().zip(&next).filter(|(a,b)| a!=b).count(), 1);
    next
}

fn main() {
    let paths: Vec<_> = std::env::args_os().skip(1).collect();
    assert_eq!(paths.len(), 3, "three SHA256-checked files in size order");
    for (path, cols) in paths.iter().zip([1026_usize, 2050, 2562]) {
        let source = std::fs::read(path).expect("read registered fixture");
        let original = linear(&source, cols);
        let offset = 88 + 4*(25*cols-1);
        let edited = replace(&source, offset, 0.0625, 0.03125);
        let modified = linear(&edited, cols);
        let restored = replace(&edited, offset, 0.03125, 0.0625);
        assert_eq!(restored, source);
        assert_eq!(linear(&restored, cols), original);
        for i in 0..12 {
            for j in 0..28 {
                if j != 24 || i%4 == 2 {
                    assert_eq!(original[i][j], modified[i][j]);
                } else {
                    assert_ne!(original[i][j], modified[i][j]);
                }
            }
        }
        assert_eq!(original[0][24], 0.0625_f32.to_bits());
        assert_eq!(modified[0][24], 0.03125_f32.to_bits());
        assert_eq!(std::fs::read(path).expect("re-read source"), source);
        // One line of exact F32 bit patterns per size. Compare with reference.json.
        print!("{cols}");
        for outputs in [&original, &modified] {
            for row in outputs {
                for word in row { print!(" {word:08x}"); }
            }
        }
        println!();
    }
}
