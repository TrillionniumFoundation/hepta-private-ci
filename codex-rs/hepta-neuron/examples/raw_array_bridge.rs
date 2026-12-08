//! Read existing typed state bytes through the public native API; no model run.

use std::error::Error;
use std::fs;

use codex_hepta_neuron::CellRawArrayBundleV1;
use codex_hepta_types::Digest32;

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 3 {
        return Err("expected INDEX.json ARRAYS.bin original-npz-sha256".into());
    }
    let bundle = CellRawArrayBundleV1::from_parts(fs::read(&args[0])?, fs::read(&args[1])?)?;
    let expected: Digest32 = args[2].parse()?;
    if bundle.source_digest() != expected {
        return Err("original NPZ identity changed".into());
    }
    println!(
        "{}",
        serde_json::json!({
            "schema": "hepta.native-raw-array-bridge.v1",
            "arrays": bundle.arrays().len(),
            "payload_bytes": bundle.encoded_parts().1.len(),
            "source_sha256": bundle.source_digest().to_string(),
            "bundle_digest": bundle.digest().to_string(),
            "anchor_posture": "UNANCHORED",
            "state_steps": 0,
            "kernel_calls": 0,
        })
    );
    Ok(())
}
