//! Private literal pairs only. Numeric class codes are deliberately opaque.
#![forbid(unsafe_code)]
use codex_hepta_neuron::run_private_draft_fixture;
use serde_json::{Value, json};
use std::io::{self, Read};
fn run() -> Result<Value, &'static str> {
    let args: Vec<_> = std::env::args().collect();
    let [_, op, number, flag] = args.as_slice() else {
        return Err("arguments");
    };
    let g = number.parse().map_err(|_| "generation_range")?;
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take(4097)
        .read_to_end(&mut bytes)
        .map_err(|_| "input")?;
    if bytes.len() > 4096 {
        return Err("too_large");
    }
    let rows: Vec<[u8; 2]> = serde_json::from_slice(&bytes).map_err(|_| "bad_rows")?;
    run_private_draft_fixture(op, g, flag, &rows)
}
fn main() {
    let mut out = run().unwrap_or_else(|reason| json!({"error":reason}));
    out["ok"] = json!(out.get("error").is_none());
    out["external_actions"] = json!(0);
    println!("{out}");
    if out["ok"] != true {
        std::process::exit(2)
    }
}
