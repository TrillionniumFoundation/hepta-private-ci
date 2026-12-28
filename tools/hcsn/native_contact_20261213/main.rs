//! One row: r, delta, tax, coupon, principal, sigma, liquidity, maturity, x.
//! Output: B, endogenous alpha, equity/B, 1-aggregate_debt/M_infinity; 4x9 AD.
#[path = "../native_value_channels_r22_20261102/dual.rs"]
mod dual;
mod kernel;
mod quadrature;
use std::io::Read;
use std::io::Write;
use std::io::{self};

fn run() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().len() != 1 {
        return Err("no command-line options; pass nine-coordinate rows on stdin".into());
    }
    let mut text = String::new();
    io::stdin().take(1_048_577).read_to_string(&mut text)?;
    if text.len() > 1_048_576 {
        return Err("input capacity".into());
    }
    let mut output = Vec::new();
    for line in text.lines() {
        let words: Vec<&str> = line.split_whitespace().collect();
        if words.len() != 9 || output.len() >= 128 {
            return Err("row capacity or arity".into());
        }
        let mut values = [0.0; 9];
        for (value, word) in values.iter_mut().zip(words) {
            *value = word.parse()?;
        }
        output.push(kernel::evaluate(values)?);
    }
    if output.is_empty() {
        return Err("empty batch".into());
    }
    let mut stream = io::BufWriter::new(io::stdout().lock());
    for values in output {
        write!(stream, "{{\"values\":[")?;
        for (index, value) in values.iter().enumerate() {
            if index != 0 {
                write!(stream, ",")?;
            }
            write!(stream, "{:.17e}", value.v)?;
        }
        write!(stream, "],\"jacobian\":[")?;
        for (index, value) in values.iter().enumerate() {
            if index != 0 {
                write!(stream, ",")?;
            }
            write!(stream, "[")?;
            for (coordinate, tangent) in value.g[..9].iter().enumerate() {
                if coordinate != 0 {
                    write!(stream, ",")?;
                }
                write!(stream, "{tangent:.17e}")?;
            }
            write!(stream, "]")?;
        }
        writeln!(stream, "]}}")?;
    }
    stream.flush()?;
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(2);
    }
}
