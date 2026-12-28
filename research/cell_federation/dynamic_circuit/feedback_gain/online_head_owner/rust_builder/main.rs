//! Finite editable-feedback bridge; external owner holds all use authority.
mod binding;
mod compare;
#[path = "../../../../memory_router_adapter/rust_builder/files.rs"]
mod files;
mod gain;
mod journal;
#[allow(dead_code)]
#[path = "../../../../memory_router_adapter/rust_builder/wire.rs"]
mod shared_wire;
mod wire;

use std::env;
use std::io::Write;
use std::path::PathBuf;
use std::process::ExitCode;

use serde_json::json;
use serde_json::Value;

use binding::Loaded;
use binding::Role;
use files::read_bounded;
use files::MAX_REQUEST_BYTES;
use journal::Journal;
use wire::Payload;
use wire::Request;
use wire::REQUEST_SCHEMA;

fn build(request: &Request, journal: &mut Journal) -> Result<Value, String> {
    match &request.payload {
        Payload::Compare(arguments) => compare::run(arguments, &request.execution_id, journal),
        Payload::Anchor(arguments) | Payload::Readout(arguments) => {
            let anchor = matches!(&request.payload, Payload::Anchor(_));
            if !compare::valid_identity(&arguments.model_identity)
                || (anchor && arguments.endpoint.query_bytes != wire::witness_query())
            {
                return Err("invalid_single_model_or_anchor_query".to_owned());
            }
            let loaded = Loaded::load(&arguments.endpoint, Role::Initial, journal)?;
            let readout = loaded.readout(&request.execution_id, journal)?;
            let derived = if anchor {
                // The actual projection is already in [-Q,Q], inside i32.
                Some(gain::derive(
                    &loaded,
                    readout.drive_q24.map(|word| word as i32),
                    journal,
                )?)
            } else {
                None
            };
            Ok(json!({
                "status": if anchor { "anchor_ready" } else { "readout_ready" },
                "model_identity": arguments.model_identity,
                "origin": readout.origin, "drive_q24": readout.drive_q24,
                "raw_predict_call_id": readout.call_id, "gain": derived,
                "owner_adoption_authorized": false,
            }))
        }
    }
}

fn run() -> Result<(), String> {
    let mut args = env::args_os().skip(1);
    let request_path = PathBuf::from(args.next().ok_or("missing_request_path")?);
    let directory = PathBuf::from(args.next().ok_or("missing_output_directory")?);
    if args.next().is_some()
        || !request_path.is_absolute()
        || !directory.is_absolute()
        || directory.as_os_str().len() > 4096
    {
        return Err("expected_two_absolute_paths".to_owned());
    }
    let raw = read_bounded(&request_path, MAX_REQUEST_BYTES)?;
    let request: Request =
        serde_json::from_slice(&raw).map_err(|error| format!("request_decode:{error}"))?;
    if request.schema != REQUEST_SCHEMA
        || request.execution_id.is_empty()
        || request.execution_id.len() > 128
        || !request
            .execution_id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
    {
        return Err("request_schema_or_execution_identity".to_owned());
    }
    let mut journal = Journal::create(&directory, &request.execution_id, &raw)?;
    let outcome = match build(&request, &mut journal) {
        Ok(value) => value,
        Err(reason) => json!({"status": "fatal", "reason": reason,
                             "owner_adoption_authorized": false}),
    };
    let result = journal.finish(outcome)?;
    let summary = json!({"execution_id": request.execution_id,
        "status": result["outcome"]["status"],
        "result_path": directory.join("RESULT.json"), "counters": result["counters"]});
    let mut line =
        serde_json::to_vec(&summary).map_err(|error| format!("stdout_encode:{error}"))?;
    line.push(b'\n');
    std::io::stdout()
        .lock()
        .write_all(&line)
        .map_err(|error| format!("stdout_write:{error}"))
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("editable_feedback_builder_failed:{error}");
            ExitCode::from(2)
        }
    }
}
