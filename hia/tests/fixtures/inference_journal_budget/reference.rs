//! Independent widened-arithmetic reference for the journal budget contract.
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::io::{self};

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    assert_eq!(input.len() % 80, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for request in input.chunks_exact(80) {
        let mut words = [0_u64; 10];
        for (word, bytes) in words.iter_mut().zip(request.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into()?);
        }
        assert_eq!((words[0], words[9]), (1, 0));
        let total: u128 = words[1..7].iter().map(|word| u128::from(*word)).sum();
        let status: u64 = if total > u128::from(u64::MAX) {
            1
        } else if words[2] > words[7] || total > u128::from(words[8]) {
            2
        } else {
            0
        };
        output.write_all(&status.to_le_bytes())?;
    }
    output.flush()?;
    Ok(())
}
