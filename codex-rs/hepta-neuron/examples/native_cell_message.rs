//! Opt-in mathematical experiment. No production execution, user capture,
//! authorization, adoption, learned topology, or useful-work claim is represented.
#[path = "native_cell_message/contract.rs"]
mod contract;
#[path = "native_cell_message/controls.rs"]
mod controls;
#[path = "native_cell_message/fit.rs"]
mod fit;
#[path = "native_cell_message/fixture.rs"]
mod fixture;
#[path = "native_cell_message/message.rs"]
mod message;

use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use contract::Meter;
use contract::PROFILE;
use contract::Result;
use contract::Times;
use contract::timed;
use contract::write_json;
use controls::Arm;
use controls::Sender;

/// The saved attempt precedes its own write; the enclosing result also records
/// that journal duration. These are observations, not execution attestations.
fn record_attempt(
    directory: &Path,
    result: Result<Value>,
    meter: &Meter,
    times: &Times,
    elapsed: u128,
) -> Result<Value> {
    let mut record = match result {
        Ok(value) => json!({"status": "complete", "result": value}),
        Err(error) => json!({"status": "failed", "error": error.to_string()}),
    };
    record["directory"] = json!(
        directory
            .file_name()
            .ok_or("attempt directory name")?
            .to_string_lossy()
    );
    record["operation_attempt_counters"] = json!(meter.snapshot());
    record["stage_nanos"] = json!(times);
    record["elapsed_before_attempt_journal_nanos"] = json!(elapsed);
    record["authority"] = json!("DENY_ALL");
    let start = Instant::now();
    let digest = write_json(&directory.join("ATTEMPT.json"), &record)?;
    record["attempt_journal_write_nanos"] = json!(start.elapsed().as_nanos());
    record["attempt_journal_digest"] = json!(digest.to_string());
    Ok(record)
}

fn main() -> Result<()> {
    let start = Instant::now();
    let mut args = std::env::args_os().skip(1);
    let directory = PathBuf::from(
        args.next()
            .ok_or("usage: native_cell_message NEW_OUTPUT_DIRECTORY")?,
    );
    if args.next().is_some() {
        return Err("unexpected argument; all numerical settings are frozen".into());
    }
    fs::create_dir(&directory)?;
    let mut preparation_times = Times::new();
    let datasets = timed(&mut preparation_times, "materialize_fixed_datasets", || {
        fixture::write_datasets(&directory)
    })?;
    let sender_source: Digest32 = datasets["sender_train"]
        .as_str()
        .ok_or("sender data digest")?
        .parse()?;
    let receiver_source: Digest32 = datasets["receiver_train"]
        .as_str()
        .ok_or("receiver data digest")?
        .parse()?;
    let heldout_source: Digest32 = datasets["heldout"]
        .as_str()
        .ok_or("heldout data digest")?
        .parse()?;
    timed(&mut preparation_times, "contract_write", || {
        write_json(
            &directory.join("CONTRACT.json"),
            &json!({"profile_preimage": PROFILE,
            "profile_digest": Digest32::of_bytes(PROFILE.as_bytes()).to_string(), "datasets": datasets,
            "declared_native_tree": "10c6f026f5f85d1e8b95d218538391c71f1935bc", "authority": "DENY_ALL"}),
        )?;
        Ok(())
    })?;
    let preparation_elapsed = start.elapsed().as_nanos();
    let mut common_times = Times::new();
    let sender_start = Instant::now();
    let sender_dir = directory.join("sender");
    fs::create_dir(&sender_dir)?;
    let sender_meter = Meter::default();
    let sender_result = fit::sender(&sender_dir, sender_source, &sender_meter, &mut common_times);
    let sender_summary = match &sender_result {
        Ok(value) => Ok(value.report.clone()),
        Err(error) => Err(error.to_string().into()),
    };
    let sender_attempt = record_attempt(
        &sender_dir,
        sender_summary,
        &sender_meter,
        &common_times,
        sender_start.elapsed().as_nanos(),
    )?;
    let sender = match &sender_result {
        Ok(value) => Sender::Trained(&value.head),
        Err(_) => Sender::Unavailable,
    };
    let mut attempts = Vec::new();
    for arm in [Arm::Intact, Arm::Cut, Arm::Mismatched, Arm::Flat] {
        let tick = Instant::now();
        let arm_dir = directory.join(arm.name());
        fs::create_dir(&arm_dir)?;
        let meter = Meter::default();
        let mut times = Times::new();
        let result = controls::run(
            arm,
            &sender,
            receiver_source,
            heldout_source,
            &arm_dir,
            &meter,
            &mut times,
        );
        attempts.push(record_attempt(
            &arm_dir,
            result,
            &meter,
            &times,
            tick.elapsed().as_nanos(),
        )?);
    }
    let tick = Instant::now();
    let dyadic_dir = directory.join("dyadic_fold");
    fs::create_dir(&dyadic_dir)?;
    let meter = Meter::default();
    let mut times = Times::new();
    let result = controls::dyadic(&dyadic_dir, &meter, &mut times);
    attempts.push(record_attempt(
        &dyadic_dir,
        result,
        &meter,
        &times,
        tick.elapsed().as_nanos(),
    )?);
    let intact = &attempts[0]["result"];
    let complete = sender_result.is_ok()
        && attempts
            .iter()
            .all(|attempt| attempt["status"] == "complete");
    let mut comparison_times = Times::new();
    let paired_comparisons = if complete {
        match timed(&mut comparison_times, "paired_comparisons", || {
            controls::compare(&attempts)
        }) {
            Ok(value) => value,
            Err(error) => json!({"status": "failed", "error": error.to_string()}),
        }
    } else {
        json!({"status": "unavailable", "reason": "one or more numerical attempts failed"})
    };
    let complete = complete && paired_comparisons["status"] == "complete";
    let mechanism = complete
        && sender_result.as_ref().is_ok_and(|value| value.changed > 0)
        && intact["changed_parameters"]
            .as_u64()
            .is_some_and(|value| value > 0)
        && intact["changed_features_under_zero_message"]
            .as_u64()
            .is_some_and(|value| value > 0)
        && intact["changed_predictions_under_zero_message"]
            .as_u64()
            .is_some_and(|value| value > 0)
        && attempts[4]["result"]["every_output_exact"] == true;
    let result = json!({
        "schema": "hepta.native-cell-message.math-result.v1", "authority": "DENY_ALL",
        "complete": complete, "mechanism_qualified": mechanism, "quality_advantage_required": false,
        "data_preparation": {"inclusive_nanos": preparation_elapsed, "stage_nanos": preparation_times},
        "sender_common_attempt": sender_attempt, "attempts": attempts, "datasets": datasets,
        "paired_comparisons": paired_comparisons, "comparison_stage_nanos": comparison_times,
        "total_before_result_journal_nanos": start.elapsed().as_nanos(),
        "cost_scope": "Internal wall only; includes all attempts. Sender preparation is common to intact/cut/mismatched, not flat. Nested times are not additive. Final result journaling, stdout and OS process cost require an external receipt.",
        "limits": "Authored known mathematical task, fixed nonlinearity/topology; no blind, real-user, production or foundation-model conclusion."
    });
    write_json(&directory.join("RESULT.json"), &result)?;
    println!("{}", serde_json::to_string(&result)?);
    if complete {
        Ok(())
    } else {
        Err("one or more retained numerical attempts failed".into())
    }
}
