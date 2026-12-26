//! Frozen cost protocol A: unchanged whole API, independent output check, timed drop.
mod cost_api_support;
use cost_api_support::Error;
use serde_json::Value;
use serde_json::json;
use std::hint::black_box;
use std::io::BufRead;
use std::io::Write;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;

fn main() -> Result<(), Error> {
    let args: Vec<_> = std::env::args_os().skip(/*n*/ 1).collect();
    if args.len() != 5 {
        return Err(
            "expected qualify|measure, package, manifest SHA, output, qualification-or-none".into(),
        );
    }
    let phase = args[0].to_str().ok_or("invalid phase")?;
    if !["qualify", "measure"].contains(&phase) {
        return Err("unknown phase".into());
    }
    let root = PathBuf::from(&args[1]);
    let manifest_bytes = std::fs::read(root.join("MANIFEST.json"))?;
    if cost_api_support::sha(&manifest_bytes) != args[2].to_str().ok_or("invalid manifest SHA")? {
        return Err("cost input manifest identity differs".into());
    }
    let manifest: Value = serde_json::from_slice(&manifest_bytes)?;
    let (models, cases) = cost_api_support::load(&root, &manifest)?;
    let schedule: Value = serde_json::from_slice(&cost_api_support::checked_file(
        &root,
        &manifest,
        "SCHEDULE.json",
    )?)?;
    let sweeps = cost_api_support::schedules(&schedule)?;
    let mut expected = Vec::new();
    let mut qualification_sha = None;
    if phase == "measure" {
        let qualification = PathBuf::from(&args[4]);
        let bytes = std::fs::read(&qualification)?;
        qualification_sha = Some(cost_api_support::sha(&bytes));
        for line in std::io::BufReader::new(bytes.as_slice()).lines() {
            let row: Value = serde_json::from_str(&line?)?;
            if row["case_id"].as_u64() != Some(expected.len() as u64) {
                return Err("qualification case order differs".into());
            }
            expected.push(
                row["result_sha256"]
                    .as_str()
                    .ok_or("missing qualification result identity")?
                    .to_string(),
            );
        }
        if expected.len() != cases.len() {
            return Err("incomplete native qualification".into());
        }
    } else if args[4] != "none" {
        return Err("qualification does not accept previous results".into());
    }
    let destination = PathBuf::from(&args[3]);
    std::fs::create_dir(&destination)?;
    let mut rows = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(destination.join("rows.jsonl"))?;
    let started = Instant::now();
    let orders = if phase == "qualify" {
        vec![(0..cases.len()).collect()]
    } else {
        sweeps
    };
    let mut completed = 0;
    for (sweep, order) in orders.iter().enumerate() {
        for &case_id in order {
            if started.elapsed() > Duration::from_secs(/*secs*/ 565) {
                return Err("bounded panel deadline; retained prefix is incomplete".into());
            }
            let case = &cases[case_id];
            let model = &models[case.model];
            let interval = Instant::now();
            let call = Instant::now();
            let result = black_box(cost_api_support::invoke(black_box(model), black_box(case))?);
            let call_ns = call.elapsed().as_nanos();
            let verification = Instant::now();
            let record = cost_api_support::record(model, case, &result);
            let fingerprint = cost_api_support::sha(&serde_json::to_vec(&record)?);
            if phase == "measure" && fingerprint != expected[case_id] {
                let failure = json!({"schema": "hepta.cost.current-failure.v2", "phase": phase,
                    "sweep": sweep, "case_id": case_id, "model": case.model, "row": case.row,
                    "mode": case.mode, "expected_sha256": expected[case_id],
                    "actual_sha256": fingerprint, "actual_result": record, "call_ns": call_ns,
                    "completed_rows": completed, "retry": false});
                let mut saved = std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(destination.join("FAILURE_CURRENT.json"))?;
                serde_json::to_writer_pretty(&mut saved, &failure)?;
                saved.write_all(b"\n")?;
                saved.flush()?;
                saved.sync_all()?;
                rows.sync_all()?;
                return Err(
                    "repeated API output differs from first qualification; actual record retained"
                        .into(),
                );
            }
            let verification_ns = verification.elapsed().as_nanos();
            let counts = json!({"ticks": result.output.executed_ticks, "controller": result.controller_calls,
                "initialization": result.initialization_calls, "paired_head": result.paired_head_calls,
                "work": result.charged_units, "route_depth": result.route.len()});
            let destruction = Instant::now();
            drop(black_box(result));
            let drop_ns = destruction.elapsed().as_nanos();
            let iteration_ns = interval.elapsed().as_nanos();
            let mut row = json!({"case_id": case_id, "model": case.model, "row": case.row, "mode": case.mode,
                "phase": phase, "sweep": sweep, "warmup": phase == "measure" && sweep < 2,
                "call_ns": call_ns, "drop_ns": drop_ns, "call_and_drop_ns": call_ns + drop_ns,
                "verification_ns": verification_ns, "iteration_ns": iteration_ns,
                "result_sha256": fingerprint, "counts": counts});
            if phase == "qualify" {
                row["result"] = record;
            }
            serde_json::to_writer(&mut rows, &row)?;
            rows.write_all(b"\n")?;
            rows.flush()?;
            completed += 1;
        }
        rows.sync_all()?;
    }
    let receipt = json!({"schema": "hepta.cost.native-panel.v2", "complete": true, "phase": phase,
        "input_manifest_sha256": cost_api_support::sha(&manifest_bytes), "qualification_sha256": qualification_sha,
        "rows": completed, "warmup_sweeps": if phase == "measure" {2} else {0},
        "measured_sweeps": if phase == "measure" {20} else {0},
        "panel_seconds": started.elapsed().as_secs_f64(), "phase_observer": false,
        "loop_cap_seconds": 565, "loading_in_loop_cap": false, "outer_child_cap_seconds": 570,
        "f64_physics_modified": false, "old_qualification_repeated": false});
    std::fs::write(
        destination.join("COMPLETE.json"),
        serde_json::to_vec_pretty(&receipt)?,
    )?;
    Ok(())
}
