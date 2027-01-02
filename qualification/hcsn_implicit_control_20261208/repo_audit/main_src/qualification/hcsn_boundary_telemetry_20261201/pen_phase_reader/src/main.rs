use hepta_pen_phase_reader::PenPhase;
use hepta_pen_phase_reader::MODEL_BYTES;
use hepta_pen_phase_reader::STEPS;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::path::Path;

const MAX_ROWS: usize = 100_000;
const INPUT_BYTES: usize = 2 * STEPS;

fn parse_pin(pin: &str) -> Result<[u8; 32], &'static str> {
    if pin.len() != 64
        || !pin
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("expected 64 lowercase hexadecimal digits for the model SHA-256");
    }
    let mut out = [0; 32];
    for (i, dest) in out.iter_mut().enumerate() {
        *dest = u8::from_str_radix(&pin[i * 2..i * 2 + 2], 16).map_err(|_| "digest encoding")?;
    }
    Ok(out)
}

fn run(path: &Path, pin: &str) -> Result<(), String> {
    let expected = parse_pin(pin)?;
    let mut bytes = Vec::with_capacity(MODEL_BYTES + 1);
    File::open(path)
        .map_err(|e| e.to_string())?
        .take(MODEL_BYTES as u64 + 1)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    let model = PenPhase::load(&bytes, &expected).map_err(|e| format!("model: {e:?}"))?;
    let mut header = [0; 12];
    let mut input = io::stdin().lock();
    input
        .read_exact(&mut header)
        .map_err(|_| "truncated input header")?;
    if &header[..8] != b"PEN8RAW1" {
        return Err("unknown input format".into());
    }
    let n = u32::from_le_bytes([header[8], header[9], header[10], header[11]]) as usize;
    if !(1..=MAX_ROWS).contains(&n) {
        return Err("invalid row count".into());
    }
    let mut rows = Vec::with_capacity(n * INPUT_BYTES);
    input
        .take((n * INPUT_BYTES + 1) as u64)
        .read_to_end(&mut rows)
        .map_err(|e| e.to_string())?;
    if rows.len() != n * INPUT_BYTES {
        return Err("unexpected input length".into());
    }
    let mut result = Vec::with_capacity(12 + n * 43);
    result.extend(b"PENLOG01");
    result.extend((n as u32).to_le_bytes());
    #[cfg(feature = "aten")]
    let predictions = model
        .predict_batch_aten(&rows)
        .map_err(|e| format!("prediction: {e:?}"))?;
    #[cfg(not(feature = "aten"))]
    let predictions = rows
        .chunks_exact(INPUT_BYTES)
        .map(|r| model.predict(r))
        .collect::<Result<Vec<_>, _>>()
        .map_err(|e| format!("prediction: {e:?}"))?;
    for prediction in predictions {
        result.push(prediction.class());
        result.extend(prediction.spike_count.to_le_bytes());
        for y in prediction.logits {
            result.extend(y.to_le_bytes());
        }
    }
    io::stdout()
        .lock()
        .write_all(&result)
        .map_err(|e| e.to_string())
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let res = match args.as_slice() {
        [path, pin] => pin
            .to_str()
            .ok_or_else(|| "invalid pin".to_owned())
            .and_then(|p| run(Path::new(path), p)),
        _ => Err("usage: hepta-pen-phase-reader MODEL SHA256 < framed-rows > logits".into()),
    };
    if let Err(message) = res {
        eprintln!("{message}");
        std::process::exit(2);
    }
}
