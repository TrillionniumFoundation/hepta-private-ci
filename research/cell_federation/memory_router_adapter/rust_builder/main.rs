//! Finite research builder; model-use authority is held by its external owner.

mod binding;
mod files;
mod journal;
mod wire;

use std::env;
use std::io::Write;
use std::path::PathBuf;
use std::process::ExitCode;

use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use binding::Loaded;
use binding::Role;
use files::read_bounded;
use files::MAX_REQUEST_BYTES;
use journal::Journal;
use wire::Compare;
use wire::ComparisonScope;
use wire::Payload;
use wire::Request;
use wire::Scheduler;
use wire::Q24;
use wire::REQUEST_SCHEMA;

const NU_NUMERATOR: u64 = 3_276_775;
const MODE_DENOMINATOR: u64 = 64 * Q24 as u64;

fn valid_identity(value: &str) -> bool {
    value
        .parse::<Digest32>()
        .is_ok_and(|digest| !digest.is_zero() && digest.to_string() == value)
}

fn within_budget(distance_q24: i64, scheduler: &Scheduler) -> bool {
    (0..=2 * Q24).contains(&distance_q24)
        && 3 * distance_q24 as u128 * u128::from(scheduler.nu_denominator())
            <= u128::from(NU_NUMERATOR) * u128::from(MODE_DENOMINATOR)
}

fn budget(distance_q24: i64, scheduler: &Scheduler) -> Value {
    json!({
        "distance_q24": distance_q24,
        "functional_bound_numerator": 3 * distance_q24,
        "functional_bound_denominator": MODE_DENOMINATOR,
        "nu_numerator": NU_NUMERATOR,
        "nu_denominator": scheduler.nu_denominator(),
        "within_budget": within_budget(distance_q24, scheduler),
    })
}

fn compare(request: &Request, arguments: &Compare, journal: &mut Journal) -> Result<Value, String> {
    if !valid_identity(&arguments.active_origin_identity)
        || !valid_identity(&arguments.active_version_identity)
        || arguments
            .active_drive_q24
            .iter()
            .any(|word| !(-Q24..=Q24).contains(word))
    {
        return Err("invalid_active_anchor_encoding".to_owned());
    }
    if arguments.mode == ComparisonScope::UniformSameQuery
        && arguments.source.query_bytes != arguments.candidate.query_bytes
    {
        return Err("uniform_scope_requires_identical_raw_query".to_owned());
    }
    let source = Loaded::load(&arguments.source, Role::Active, journal)?;
    let candidate = Loaded::load(&arguments.candidate, Role::Candidate, journal)?;
    let head_bound = source.head_bound(&candidate, journal)?;
    let uniform_budget = budget(head_bound.selected_limit_q24, &arguments.scheduler);
    let anchor = json!({
        "active_version_identity": arguments.active_version_identity,
        "active_origin_identity": arguments.active_origin_identity,
        "active_drive_q24": arguments.active_drive_q24,
        "source_endpoint": source.binding,
    });
    if arguments.mode == ComparisonScope::UniformSameQuery
        && !within_budget(head_bound.selected_limit_q24, &arguments.scheduler)
    {
        return Ok(json!({
            "status": "refused",
            "reason": "uniform_head_bound_over_budget",
            "mode": arguments.mode, "scheduler": arguments.scheduler,
            "anchor": anchor, "candidate_endpoint": candidate.binding,
            "owned_head_bound": head_bound.evidence,
            "uniform_budget": uniform_budget,
            "candidate_readout_observed": false,
            "owner_adoption_authorized": false,
        }));
    }
    let readout = candidate.readout(&request.execution_id, journal)?;
    let distance = readout
        .drive_q24
        .iter()
        .zip(arguments.active_drive_q24)
        .map(|(left, right)| (*left - right).abs())
        .max()
        .ok_or("empty_drive")?;
    if arguments.mode == ComparisonScope::UniformSameQuery
        && distance > head_bound.selected_limit_q24
    {
        return Err("actual_projection_exceeds_owned_same_query_bound".to_owned());
    }
    let measured_budget = budget(distance, &arguments.scheduler);
    let accepted = within_budget(distance, &arguments.scheduler);
    Ok(json!({
        "status": if accepted { "proposal_ready" } else { "refused" },
        "reason": if accepted { Value::Null } else { json!("fixed_pair_function_bound_over_budget") },
        "mode": arguments.mode, "scheduler": arguments.scheduler,
        "anchor": anchor,
        "candidate_origin": readout.origin,
        "candidate_drive_q24": readout.drive_q24,
        "candidate_raw_predict_call_id": readout.call_id,
        "owned_head_bound": head_bound.evidence,
        "uniform_budget": uniform_budget,
        "uniform_budget_applied": arguments.mode == ComparisonScope::UniformSameQuery,
        "measured_pair_budget": measured_budget,
        "owner_adoption_authorized": false,
        "full_owner_map_and_alias_checks_pending": true,
    }))
}

fn build(request: &Request, journal: &mut Journal) -> Result<Value, String> {
    match &request.payload {
        Payload::Initial(arguments) => {
            let endpoint = Loaded::load(&arguments.endpoint, Role::Initial, journal)?;
            let readout = endpoint.readout(&request.execution_id, journal)?;
            Ok(json!({
                "status": "initial_ready", "scheduler": arguments.scheduler,
                "origin": readout.origin, "drive_q24": readout.drive_q24,
                "raw_predict_call_id": readout.call_id,
                "owner_adoption_authorized": false,
                "fresh_owner_construction_pending": true,
            }))
        }
        Payload::Compare(arguments) => compare(request, arguments, journal),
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
        Err(reason) => json!({
            "status": "refused", "reason": reason,
            "owner_adoption_authorized": false,
        }),
    };
    let result = journal.finish(outcome)?;
    let summary = json!({
        "execution_id": request.execution_id,
        "status": result["outcome"]["status"],
        "result_path": directory.join("RESULT.json"),
        "counters": result["counters"],
    });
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
            eprintln!("memory_router_builder_failed:{error}");
            ExitCode::from(2)
        }
    }
}
