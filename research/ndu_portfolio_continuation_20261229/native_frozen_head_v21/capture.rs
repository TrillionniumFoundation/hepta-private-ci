//! Additive native endpoint capture; fixed six inputs and no optimization.
#![forbid(unsafe_code)]
#[path = "hcsn_qvi.rs"]
mod native;
use std::fs::{self, OpenOptions};
use std::io::Write;

const IDS: [&str; 6] = ["dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
    "teacher_input_0", "teacher_input_1"];
const TICKS: [usize; 6] = [80, 80, 80, 80, 16, 16];
const NATIVE_SHA: &str = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28";

fn quoted(value: &str) -> String {
    let mut out = String::from("\"");
    for c in value.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '"' => out.push_str("\\\""),
            c if (c as u32) < 32 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn bits(values: &[f64]) -> String {
    format!("[{}]", values.iter().map(|v| quoted(&format!("{:016x}", v.to_bits())))
        .collect::<Vec<_>>().join(","))
}
fn run() -> Result<(), String> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: capture MODEL INPUTS OUTPUT".into());
    }
    let raw_model = fs::read(&args[1]).map_err(|e| e.to_string())?;
    let model = native::Model::decode(&raw_model).map_err(|e| format!("{e:?}"))?;
    let raw = fs::read(&args[2]).map_err(|e| e.to_string())?;
    if raw.len() != 14112 || &raw[..8] != b"HEADIN01" {
        return Err("fixed packed input shape".into());
    }
    for (j, ticks) in TICKS.iter().enumerate() {
        let n = u32::from_be_bytes(raw[8+4*j..12+4*j].try_into().map_err(|_| "ticks")?);
        if n as usize != *ticks { return Err("fixed input ticks".into()); }
    }
    let mut pos = 32;
    let mut cases = Vec::new();
    for ticks in TICKS {
        let mut rows = Vec::new();
        for _ in 0..ticks {
            let mut row = [0.0; 5];
            for value in &mut row {
                let word = u64::from_le_bytes(raw[pos..pos+8].try_into().map_err(|_| "word")?);
                pos += 8;
                *value = f64::from_bits(word);
                if !value.is_finite() { return Err("nonfinite fixed input".into()); }
            }
            rows.push(row);
        }
        cases.push(rows);
    }
    if pos != raw.len() { return Err("trailing input bytes".into()); }
    let mut records = Vec::new();
    let mut successful = 0;
    let mut completed_ticks = 0;
    for (j, inputs) in cases.iter().enumerate() {
        let input_bits = inputs.iter().map(|v| bits(v)).collect::<Vec<_>>().join(",");
        let prefix = format!(r#"{{"case_id":"{}","ticks":{},"input_bits":[{}],"#,
            IDS[j], TICKS[j], input_bits);
        match model.forward(inputs, native::TraceMode::Omit) {
            Ok(out) => {
                if !out.features.iter().chain(out.logits.iter()).all(|x| x.is_finite()) {
                    records.push(prefix + r#""status":"NONFINITE_OUTPUT"}"#);
                    continue;
                }
                successful += 1;
                completed_ticks += TICKS[j];
                records.push(prefix + &format!(r#""status":"OK","features_bits":{},"logits_bits":{}}}"#,
                    bits(&out.features), bits(&out.logits)));
            }
            Err(error) => {
                records.push(prefix + &format!(r#""status":"NATIVE_ERROR","error":{}}}"#,
                    quoted(&format!("{error:?}"))));
            }
        }
    }
    let text = format!(
        r#"{{"schema":"hepta.native_head.capture.v1","native_source_sha256":"{}","parameters_bits":{},"native_forward_calls":6,"successful_forward_calls":{},"native_ticks":{},"failed_partial_ticks_unknown":{},"cases":[{}]}}"#,
        NATIVE_SHA, bits(model.parameters()), successful, completed_ticks,
        successful != 6, records.join(",")) + "\n";
    let mut file = OpenOptions::new().write(true).create_new(true).open(&args[3])
        .map_err(|e| e.to_string())?;
    file.write_all(text.as_bytes()).map_err(|e| e.to_string())?;
    file.sync_all().map_err(|e| e.to_string())?;
    if successful != 6 { return Err("native endpoint failed; full cases preserved".into()); }
    Ok(())
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
