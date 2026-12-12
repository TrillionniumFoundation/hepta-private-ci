#![forbid(unsafe_code)]
//! Qualification-only executable. No real-data command is exposed.

mod certificate;
mod qualification_cases;

use std::fs::{self, OpenOptions};
use std::io::{Read, Write};
use std::path::PathBuf;

fn json_string(value: &str) -> String {
    let mut out = String::from("\"");
    for c in value.chars() {
        match c {
            '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"), '\t' => out.push_str("\\t"),
            c if c.is_control() => out.push_str(&format!("\\u{:04x}", u32::from(c))),
            c => out.push(c),
        }
    }
    out.push('"'); out
}

fn save(path: &std::path::Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?; file.sync_all()?; drop(file);
    let mut readback = Vec::new(); OpenOptions::new().read(true).open(path)?.read_to_end(&mut readback)?;
    if readback != bytes { return Err(std::io::Error::other("complete output readback mismatch")); }
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 || args[1] != "--qualify" {
        eprintln!("Only --qualify <create-only-output-directory> is supported");
        std::process::exit(2);
    }
    let out = PathBuf::from(&args[2]);
    if !out.is_absolute() || fs::create_dir(&out).is_err() {
        eprintln!("Create-only absolute output directory admission failed");
        std::process::exit(2);
    }
    let mut qualification = qualification_cases::Qualification { completed_methods: 0,
        verifier_calls: 0, accepted_calls: 0, rejected_calls: 0, trace: vec![] };
    let result = qualification_cases::run_fixed(&mut qualification);
    let mut error = result.err();
    let trace = qualification.trace.join("\n\n");
    if trace.len() > 4 * 1024 * 1024 {
        error = Some("fixed trace exceeds 4 MiB cap".to_owned());
    } else if let Err(e) = save(&out.join("QUALIFICATION_TRACE.txt"), trace.as_bytes()) {
        error = Some(format!("trace persistence failure: {e}; original={error:?}"));
    }
    let status = if error.is_none() { "PASS_NEW_NDU_Q32_CERTIFICATE_QUALIFICATION" } else { "FAILED" };
    let body = format!(concat!("{{\"schema\":\"hepta.ndu.q32-certificate.qualification.v1\",",
        "\"status\":{},\"completed_methods\":{},\"verifier_calls\":{},",
        "\"accepted_verifier_calls\":{},\"rejected_verifier_calls\":{},",
        "\"direct_RNE_helper_calls_when_complete\":7,\"checked_overflow_calls_when_complete\":3,",
        "\"new_actual_checkpoint_experiments\":0,\"new_actual_worlds\":0,\"new_NN\":0,",
        "\"new_DP\":0,\"new_solver\":0,\"new_gradients\":0,",
        "\"scope\":\"fixed synthetic qualification only; no production checkpoint binding\",\"error\":{}}}\n"),
        json_string(status), qualification.completed_methods, qualification.verifier_calls,
        qualification.accepted_calls, qualification.rejected_calls,
        error.as_ref().map_or("null".to_owned(), |e| json_string(e)));
    let persisted = save(&out.join("RESULT.json"), body.as_bytes());
    if let Err(e) = persisted {
        eprintln!("RESULT persistence failed: {e}; original={error:?}");
        std::process::exit(2);
    }
    match OpenOptions::new().read(true).open(&out).and_then(|f| f.sync_all()) {
        Ok(()) => {},
        Err(e) => { eprintln!("Directory durability failed: {e}"); std::process::exit(2); },
    }
    print!("{body}");
    if error.is_some() { std::process::exit(2); }
}
