//! Framing only: the complete fixed Rust converter remains in its own file.

#[path = "fixtures/neuron_f32_q24_v1/f32_q24_input.rs.txt"]
mod original;

use std::io::Read;
use std::io::Write;
use std::io::{self};

fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 4, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for bytes in input.chunks_exact(4) {
        let bits = u32::from_le_bytes(bytes.try_into().unwrap());
        let (status, value) = match original::f32_word_to_q24_v1(bits) {
            Ok(value) => (0_u64, value),
            Err(original::F32Q24InputError::NonFinite) => (1, 0),
            Err(original::F32Q24InputError::OutOfRange) => (2, 0),
        };
        output.write_all(&1_u64.to_le_bytes()).unwrap();
        output.write_all(&status.to_le_bytes()).unwrap();
        output.write_all(&value.to_le_bytes()).unwrap();
        output.write_all(&u64::from(bits).to_le_bytes()).unwrap();
    }
    output.flush().unwrap();
}
