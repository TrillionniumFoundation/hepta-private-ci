//! A posterior-error-aware terminal permutation. This does not edit base weights.
use std::env;
use std::fs;

#[derive(Clone, Copy, Debug)]
struct Envelope {
    lower: f64,
    upper: f64,
}

fn widen(p: Envelope, error: f64) -> Result<Envelope, &'static str> {
    if !p.lower.is_finite()
        || !p.upper.is_finite()
        || p.lower > p.upper
        || p.upper < 0.0
        || p.lower > 1.0
        || !error.is_finite()
        || !(0.0..=0.5).contains(&error)
    {
        return Err("invalid posterior envelope or error radius");
    }
    let lower = if error == 0.0 {
        p.lower
    } else {
        (p.lower - error).next_down()
    };
    let upper = if error == 0.0 {
        p.upper
    } else {
        (p.upper + error).next_up()
    };
    Ok(Envelope {
        lower: lower.max(0.0),
        upper: upper.min(1.0),
    })
}

fn guard(
    mut scores: [f64; 6],
    envelope: Envelope,
    error: f64,
) -> Result<([f64; 6], Envelope, u8), &'static str> {
    if scores.iter().any(|x| !x.is_finite()) || scores[0] != 0.0 || scores[4] != -scores[5] {
        return Err("incompatible terminal score contract");
    }
    let p = widen(envelope, error)?;
    let swap = (p.lower > 0.5 && scores[4] > scores[5]) || (p.upper < 0.5 && scores[5] > scores[4]);
    if swap {
        scores.swap(4, 5);
    }
    Ok((scores, p, u8::from(swap)))
}

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 {
        return Err("usage: robust_terminal INPUT OUTPUT".into());
    }
    let data = fs::read(&args[1]).map_err(|e| e.to_string())?;
    if data.len() < 16 || data.len() > 64 * 1024 * 1024 || &data[..8] != b"RSGATE01" {
        return Err("invalid input size or magic".into());
    }
    let n = u32::from_le_bytes(data[8..12].try_into().unwrap()) as usize;
    let r = u32::from_le_bytes(data[12..16].try_into().unwrap()) as usize;
    if n == 0 || n > 1_000_000 || r == 0 || r > 16 {
        return Err("input count limit".into());
    }
    let expected = 16 + r * 8 + n * 64;
    let output_size = 16 + r * 8 + n * r * 65;
    if data.len() != expected || output_size > 256 * 1024 * 1024 {
        return Err("input shape or output budget".into());
    }
    let word = |at: usize| f64::from_le_bytes(data[at..at + 8].try_into().unwrap());
    let radii: Vec<f64> = (0..r).map(|i| word(16 + 8 * i)).collect();
    let mut output = Vec::with_capacity(output_size);
    output.extend_from_slice(b"RSGOUT01");
    output.extend_from_slice(&(n as u32).to_le_bytes());
    output.extend_from_slice(&(r as u32).to_le_bytes());
    output.extend_from_slice(&data[16..16 + 8 * r]);
    for error in radii {
        for row in 0..n {
            let start = 16 + 8 * r + 64 * row;
            let p = Envelope {
                lower: word(start),
                upper: word(start + 8),
            };
            let scores = std::array::from_fn(|i| word(start + 16 + 8 * i));
            let (changed, widened, flag) = guard(scores, p, error)?;
            output.extend_from_slice(&widened.lower.to_le_bytes());
            output.extend_from_slice(&widened.upper.to_le_bytes());
            for value in changed {
                output.extend_from_slice(&value.to_le_bytes());
            }
            output.push(flag);
        }
    }
    fs::write(&args[2], output).map_err(|e| e.to_string())?;
    println!("rows={n} radii={r} base_weight_edits=0");
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(2);
    }
}
