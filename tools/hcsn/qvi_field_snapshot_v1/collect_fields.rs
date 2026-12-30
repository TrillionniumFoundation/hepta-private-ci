//! Collect one fresh parameter-independent native PhaseFields instance.
//! No Model construction, forward, derivative, sampling, training, or provider.
#![forbid(unsafe_code)]
#[allow(dead_code)]
mod hcsn_qvi;

use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;

const BEFORE_SHA: &str = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28";
const STAGED_SHA: &str = "cd487fb910f2009c1354a077506d4f61406049715e2ac7e74da4cfed6fd68286";
const CAP_BYTES: usize = 16_384;
const PHYSICAL: [&str; 11] = [
    "mu", "sigma", "rate", "q", "reset", "tau", "low", "high", "relax", "length", "spacing",
];

fn exact_hex(value: f64) -> Result<String, String> {
    if !value.is_finite() {
        return Err("nonfinite native field; no output published".into());
    }
    let bits = value.to_bits();
    let sign = if bits >> 63 == 0 { "" } else { "-" };
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let mantissa = bits & ((1_u64 << 52) - 1);
    if exponent == 0 {
        Ok(format!("{sign}0x0.{mantissa:013x}p-1022"))
    } else {
        let unbiased = exponent - 1023;
        Ok(format!("{sign}0x1.{mantissa:013x}p{unbiased:+}"))
    }
}

fn array_hex(values: &[f64]) -> Result<String, String> {
    let parts: Result<Vec<String>, String> = values
        .iter()
        .map(|&x| exact_hex(x).map(|s| format!("\"{s}\"")))
        .collect();
    Ok(format!("[{}]", parts?.join(", ")))
}

fn json_snapshot(snapshot: &hcsn_qvi::certificate_snapshot::Snapshot) -> Result<String, String> {
    let mut text = String::from("{\n");
    text.push_str("  \"schema\": \"hepta.qvi.native-frozen-fields.v1\",\n");
    text.push_str("  \"capture_status\": \"NEW_NATIVE_CONSTRUCTOR_INSTANCE_CAPTURED\",\n");
    text.push_str(&format!("  \"native_forward_sha256\": \"{BEFORE_SHA}\",\n"));
    text.push_str(&format!("  \"staged_native_sha256\": \"{STAGED_SHA}\",\n"));
    text.push_str("  \"physical_f64_hex\": {");
    for (i, name) in PHYSICAL.iter().enumerate() {
        if i > 0 {
            text.push_str(", ");
        }
        text.push_str(&format!("\"{name}\": \"{}\"", exact_hex(snapshot.physical[i])?));
    }
    text.push_str("},\n");
    let scalars = [
        ("span_f64_hex", snapshot.span),
        ("dt_f64_hex", snapshot.dt),
        ("k_f64_hex", snapshot.k),
        ("call_scale_f64_hex", snapshot.call_scale),
        ("delta_f64_hex", snapshot.delta),
        ("missing_f64_hex", snapshot.missing),
    ];
    for (name, value) in scalars {
        text.push_str(&format!("  \"{name}\": \"{}\",\n", exact_hex(value)?));
    }
    text.push_str(&format!("  \"call_f64_hex\": {},\n", array_hex(&snapshot.call)?));
    text.push_str(&format!("  \"psi_f64_hex\": {},\n", array_hex(&snapshot.psi)?));
    text.push_str(&format!("  \"waiting_f64_hex\": {},\n", array_hex(&snapshot.waiting)?));
    let mut values = Vec::with_capacity(105);
    values.extend_from_slice(&snapshot.physical);
    values.extend(scalars.iter().map(|(_, value)| *value));
    values.extend_from_slice(&snapshot.call);
    values.extend_from_slice(&snapshot.psi);
    values.extend_from_slice(&snapshot.waiting);
    if values.len() != 105 {
        return Err("complete field count is not 105".into());
    }
    let bits: Vec<String> = values.iter().map(|x| format!("\"{:016x}\"", x.to_bits())).collect();
    text.push_str(&format!("  \"ordered_f64_bits\": [{}],\n", bits.join(", ")));
    text.push_str("  \"ordered_layout\": {\"physical\": 11, \"scalars\": 6, \"call\": 40, \"psi\": 40, \"waiting\": 8},\n");
    text.push_str("  \"source_level_call_receipt\": {\"fresh_fields_constructor\": 1, \"from_model\": 0, \"model_instances\": 0, \"model_forward\": 0, \"derivatives\": 0, \"training\": 0, \"sampling\": 0, \"provider\": 0},\n");
    text.push_str("  \"capture_origin\": \"fresh call of the pinned native PhaseFields::new; no previous run field recovery\",\n");
    text.push_str("  \"prior_native_run_field_identity_claimed\": false,\n");
    text.push_str("  \"external_source_build_and_collection_identity_required\": true,\n");
    text.push_str("  \"floating_or_libm_error_certificate\": null\n");
    text.push_str("}\n");
    if text.len() > CAP_BYTES {
        return Err("snapshot exceeds fixed 16 KiB cap".into());
    }
    Ok(text)
}

fn main() -> Result<(), String> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 2 {
        return Err("usage: qvi_fields_collect FRESH_OUTPUT_JSON".into());
    }
    let snapshot = hcsn_qvi::certificate_snapshot::capture_fresh();
    let text = json_snapshot(&snapshot)?;
    let output = Path::new(&args[1]);
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)
        .map_err(|e| e.to_string())?;
    file.write_all(text.as_bytes()).map_err(|e| e.to_string())?;
    file.sync_all().map_err(|e| e.to_string())?;
    drop(file);
    let actual = std::fs::read(output).map_err(|e| e.to_string())?;
    if actual != text.as_bytes() {
        return Err("fresh snapshot full byte readback mismatch".into());
    }
    println!(
        "{{\"status\":\"NEW_NATIVE_CONSTRUCTOR_INSTANCE_CAPTURED\",\"snapshot_bytes\":{},\"f64_values\":105,\"model_forward_calls\":0,\"prior_run_identity_claimed\":false}}",
        text.len()
    );
    Ok(())
}
