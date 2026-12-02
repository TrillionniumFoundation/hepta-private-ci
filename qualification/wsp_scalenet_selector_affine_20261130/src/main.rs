// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
use selector_affine::BIAS_WORDS;
use selector_affine::TARGET_WORDS;
use selector_affine::compile_affine;
use std::io::Read;
use std::io::Write;
use std::io::{self};

fn run() -> Result<(), String> {
    const EXPECTED: usize = 8 + 4 * (TARGET_WORDS + BIAS_WORDS);
    let mut input = Vec::with_capacity(EXPECTED + 1);
    io::stdin()
        .take((EXPECTED + 1) as u64)
        .read_to_end(&mut input)
        .map_err(|e| e.to_string())?;
    if input.len() != EXPECTED || &input[..8] != b"HSAC0001" {
        return Err("invalid exact wire length or magic".to_owned());
    }
    let words: Vec<u32> = input[8..]
        .chunks_exact(4)
        .map(|b| u32::from_le_bytes(b.try_into().unwrap()))
        .collect();
    let value = compile_affine(&words[..TARGET_WORDS], &words[TARGET_WORDS..])
        .map_err(|e| format!("{e:?}"))?;
    let mut output = Vec::with_capacity(190216);
    output.extend_from_slice(b"HSACOUT1");
    for words in [value.projection(), value.heads(), value.centers()] {
        for word in words {
            output.extend_from_slice(&word.to_le_bytes());
        }
    }
    io::stdout().write_all(&output).map_err(|e| e.to_string())
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(2);
    }
}
