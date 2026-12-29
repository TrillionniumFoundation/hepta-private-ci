//! One bounded native producer. Current source authority is held by its caller.
mod candidate;
mod encode;
#[path = "../../../../memory_router_adapter/rust_builder/files.rs"]
mod files;
mod journal;
#[allow(dead_code)]
#[path = "../../../../memory_router_adapter/rust_builder/wire.rs"]
mod shared_wire;
mod source;
mod train;
mod wire;

use std::env;
use std::io::Write;
use std::path::PathBuf;
use std::process::ExitCode;

use serde_json::json;
use wire::Request;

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
    let raw = files::read_bounded(&request_path, files::MAX_REQUEST_BYTES)?;
    let request: Request =
        serde_json::from_slice(&raw).map_err(|error| format!("request_decode:{error}"))?;
    request.validate()?;
    let mut journal = journal::Journal::create(&directory, &request.execution_id, &raw)?;
    let (outcome, original_error) = match train::run(&request, &mut journal) {
        Ok(value) => (value, None),
        Err(error) => {
            eprintln!("ridge_original_operation_error:{error}");
            (
                json!({"status": "fatal", "reason": error.clone(),
                "owner_adoption_authorized": false, "source_use_authority_granted": false}),
                Some(error),
            )
        }
    };
    let result = match journal.finish(outcome) {
        Ok(result) => result,
        Err(secondary) => {
            if let Some(primary) = original_error {
                eprintln!("ridge_secondary_journal_error:{secondary}");
                return Err(primary);
            }
            return Err(secondary);
        }
    };
    let mut line = serde_json::to_vec(&json!({
        "schema": "hepta.memory-ridge.producer.stdout.v1",
        "execution_id": request.execution_id,
        "status": result["outcome"]["status"],
        "result_path": directory.join("RESULT.json"),
        "counters": result["counters"],
        "api_source_commit": wire::API_SOURCE_COMMIT,
    }))
    .map_err(|error| format!("stdout_encode:{error}"))?;
    line.push(b'\n');
    if let Err(error) = std::io::stdout().lock().write_all(&line) {
        if let Some(primary) = original_error {
            eprintln!("ridge_secondary_stdout_error:{error}");
            return Err(primary);
        }
        return Err(format!("stdout_write:{error}"));
    }
    match original_error {
        Some(error) => Err(error),
        None => Ok(()),
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("memory_ridge_producer_failed:{error}");
            ExitCode::from(2)
        }
    }
}
