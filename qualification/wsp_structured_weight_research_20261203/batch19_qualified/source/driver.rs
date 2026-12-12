// Fixed two-seen-world qualification driver. No seed generation or editing.
// This executable is separate from production dispatch and is not yet qualified.
use anyhow::{ensure, Context, Result};
use hepta_weight_program_native::{
    full_network::{batch, FullCheckpoint, FullGate},
    json as enc,
};
use serde_json::{json, Value};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Component, Path, PathBuf},
    time::Instant,
};

const WORLDS: [(&str, usize); 2] = [("IID_003", 334), ("OOD_006", 239)];
const CONTROLS: [(&str, &str, &str); 5] = [
    ("wrong_protocol", "authority_and_complete_model_admission", "request differs from independent frozen authorization"),
    ("missing_model", "authority_and_complete_model_admission", "exactly KEEP plus eighteen models required"),
    ("duplicate_id", "authority_and_complete_model_admission", "unique bounded ASCII model IDs required"),
    ("swapped_order", "authority_and_complete_model_admission", "frozen complete model manifest differs"),
    ("wrong_graph_sha", "one_shared_hidden_and_keep_readout", "complete SHA-256 binding mismatch"),
];

fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v.get(key).and_then(Value::as_str).with_context(|| format!("string field {key}"))
}
fn integer(v: &Value, key: &str) -> Result<u64> {
    v.get(key).and_then(Value::as_u64).with_context(|| format!("integer field {key}"))
}
fn relative(root: &Path, name: &str) -> Result<PathBuf> {
    let rel = Path::new(name);
    ensure!(!name.is_empty() && !rel.is_absolute(), "nonempty relative path");
    ensure!(rel.components().all(|part| matches!(part, Component::Normal(_))), "normal relative path");
    Ok(root.join(rel))
}
fn raw_file(path: &Path) -> Result<Vec<u8>> {
    let meta = fs::symlink_metadata(path)?;
    ensure!(meta.is_file() && !meta.file_type().is_symlink(), "regular file required");
    #[cfg(unix)] {
        use std::os::unix::fs::MetadataExt;
        ensure!(meta.nlink() == 1, "hard-linked input not admitted");
    }
    let raw = fs::read(path)?;
    ensure!(raw.len() as u64 == meta.len(), "file extent changed during read");
    Ok(raw)
}
fn admitted_file(root: &Path, pin: &Value) -> Result<Vec<u8>> {
    let raw = raw_file(&relative(root, text(pin, "path")?)?)?;
    ensure!(raw.len() as u64 == integer(pin, "bytes")?, "file extent mismatch");
    enc::bind(&raw, text(pin, "sha256")?)?;
    Ok(raw)
}
fn save(root: &Path, name: &str, raw: &[u8]) -> Result<Value> {
    let path = relative(root, name)?;
    if let Some(parent) = path.parent() { fs::create_dir_all(parent)?; }
    let mut file = OpenOptions::new().write(true).create_new(true).open(&path)?;
    file.write_all(raw)?;
    file.sync_all()?;
    drop(file);
    ensure!(raw_file(&path)? == raw, "complete output readback mismatch");
    Ok(json!({"path": name, "bytes": raw.len(), "sha256": enc::sha(raw)}))
}
fn save_json(root: &Path, name: &str, value: &Value) -> Result<Value> {
    let mut bytes = serde_json::to_vec_pretty(value)?;
    bytes.push(b'\n');
    save(root, name, &bytes)
}
fn request(
    authority: &batch::BatchAuthorization,
    models: &[batch::BatchCheckpoint],
    evidence: &FullGate,
) -> batch::BatchRequest {
    batch::BatchRequest {
        protocol_sha256: authority.protocol_sha256.clone(),
        estimand_sha256: authority.estimand_sha256.clone(),
        model_manifest_sha256: authority.model_manifest_sha256.clone(),
        models: models.to_vec(),
        evidence: evidence.clone(),
    }
}
fn persist_outcome(root: &Path, label: &str, outcome: &batch::BatchOutcome) -> Result<Value> {
    let dir = relative(root, label)?;
    fs::create_dir(&dir)?;
    let declared = outcome.report["artifacts"].as_array().context("artifact declarations")?;
    ensure!(declared.len() == outcome.artifacts.len(), "returned artifacts extent");
    let mut pins = Vec::new();
    for (artifact, declared_pin) in outcome.artifacts.iter().zip(declared) {
        ensure!(declared_pin["name"] == artifact.relative_name, "artifact name binding");
        ensure!(declared_pin["bytes"] == artifact.bytes.len(), "artifact length binding");
        ensure!(declared_pin["sha256"] == enc::sha(&artifact.bytes), "artifact SHA binding");
        pins.push(save(&dir, &artifact.relative_name, &artifact.bytes)?);
    }
    // Persist complete returned evidence before imposing metadata size admission.
    let report_pin = save_json(&dir, "BATCH_REPORT.json", &outcome.report)?;
    let retained = json!({"complete": outcome.complete, "report": report_pin, "artifacts": pins});
    save_json(&dir, "PERSISTED_MANIFEST.json", &retained)?;
    ensure!(integer(&report_pin, "bytes")? <= 1024 * 1024, "report exceeds predeclared one-MiB admission");
    Ok(retained)
}
fn verify_negative(report: &Value, index: usize) -> Result<()> {
    let (_, phase, message) = CONTROLS[index];
    ensure!(report["complete"] == false, "negative control unexpectedly accepted");
    ensure!(report["status"] == "FAILED_PARTIAL_EVIDENCE_RETAINED", "negative status");
    ensure!(report["failed_phase"] == phase, "negative rejection phase differs");
    ensure!(report["errors"] == json!([message]), "negative rejection reason differs");
    ensure!(report["models"] == json!([]) && report["artifacts"] == json!([]), "negative produced model artifacts");
    let w = &report["work_confirmed_completed"];
    for key in [
        "hidden_rows_confirmed_complete", "hidden_neuron_calls_confirmed_complete",
        "head_readout_calls_confirmed_complete", "q49_rows_confirmed_complete",
        "b49_rows_confirmed_complete", "policy_dp_calls_started", "policy_dp_calls_completed",
        "root_path_weight_passes_started", "complete_models_retained",
    ] { ensure!(w[key] == 0, "negative completed/started scientific count differs: {key}"); }
    if index < 4 {
        ensure!(w["checkpoint_admissions_started"] == 0 && w["shared_prepare_calls_started"] == 0, "metadata must reject before model admission");
        ensure!(w["numeric_profile_observations_started"] == 0, "early metadata must reject before profile");
        ensure!(report["unreturned_subcall"].is_null(), "unexpected early subcall");
    } else {
        ensure!(w["checkpoint_admissions_completed"] == 19 && w["exact_budget_checks_completed"] == 19, "graph control complete model gates");
        ensure!(w["shared_prepare_calls_started"] == 1 && w["shared_prepare_calls_completed"] == 0, "graph bind rejects within prepare");
        ensure!(w["numeric_profile_observations_completed"] == 2, "graph control before/after profile");
        ensure!(report["unreturned_subcall_work_is_unknown_not_zero"] == true, "retain prepare's generic incomplete-call scope");
        // Source-level gate order proves this exact SHA mismatch precedes H.
        // The generic partial counter is intentionally NOT rewritten to an exact zero.
    }
    Ok(())
}
fn run(
    protocol_path: &Path, protocol_raw: &[u8], protocol: &Value,
    input_path: &Path, input_raw: &[u8], inputs: &Value,
    out: &Path, retained: &mut Value,
) -> Result<()> {
    ensure!(protocol["status"] == "FROZEN_AFTER_PARENT_REVIEW", "independent protocol is not frozen");
    ensure!(protocol["scientific_execution_authorized"] == true, "qualification execution not authorized");
    ensure!(protocol["fresh_n"].is_null() && protocol["population_CI_enabled"] == false, "qualification cannot enable sampling or inference");
    let authority = batch::BatchAuthorization {
        protocol_sha256: enc::sha(protocol_raw),
        estimand_sha256: text(&protocol["batch_authority"], "estimand_sha256")?.to_owned(),
        model_manifest_sha256: text(&protocol["batch_authority"], "model_manifest_sha256")?.to_owned(),
        maximum_states: integer(&protocol["batch_authority"], "maximum_states")? as usize,
    };
    ensure!(authority.maximum_states == 4096, "frozen maximum graph extent");
    ensure!(inputs["schema"] == 1, "input schema");
    ensure!(inputs["model_manifest_sha256"] == authority.model_manifest_sha256, "input model manifest");
    let input_root = input_path.parent().context("input root")?;
    let model_specs = inputs["models"].as_array().context("nineteen model specs")?;
    ensure!(model_specs.len() == 19, "nineteen complete original models");
    let mut models = Vec::new();
    for spec in model_specs {
        let raw = admitted_file(input_root, &spec["file"])?;
        models.push(batch::BatchCheckpoint {
            id: text(spec, "id")?.to_owned(),
            bytes: raw.len() as u64,
            checkpoint: FullCheckpoint {
                sha256: text(&spec["file"], "sha256")?.to_owned(),
                bytes_hex: enc::hex(&raw),
            },
        });
    }
    ensure!(batch::model_manifest_sha256(&models)? == authority.model_manifest_sha256, "complete ordered model manifest");
    let world_specs = inputs["worlds"].as_array().context("two world specs")?;
    ensure!(world_specs.len() == 2, "exactly two old qualification worlds");
    let mut gates = Vec::new();
    for (spec, (name, count)) in world_specs.iter().zip(WORLDS) {
        ensure!(spec["world"] == name && spec["states"] == count, "fixed original world order and extent");
        let raw = admitted_file(input_root, &spec["gate"])?;
        let gate: FullGate = serde_json::from_value(enc::parse(&raw)?)?;
        ensure!(gate.state_ids.len() == count, "complete bound state list");
        ensure!(gate.graph_sha256 != "0".repeat(64), "reserved negative-control hash");
        gates.push(gate);
    }
    retained["inputs_verified"] = json!(true);
    retained["complete_models_loaded_once"] = json!(19);
    retained["normal_worlds"] = json!([]);
    for (index, (name, count)) in WORLDS.iter().enumerate() {
        retained["inflight"] = json!({"kind": "normal", "world": name, "index": index});
        save_json(out, &format!("progress/NORMAL_{index}_STARTED.json"), retained)?;
        let outcome = batch::evaluate(request(&authority, &models, &gates[index]), &authority);
        let saved = persist_outcome(out, &format!("normal/{name}"), &outcome)?;
        retained["normal_worlds"].as_array_mut().context("world journal")?.push(json!({
            "world": name, "states": count, "complete": outcome.complete, "retained": saved,
        }));
        ensure!(outcome.complete, "normal batch failed; retained prefix is diagnostic only");
    }
    retained["negative_controls"] = json!([]);
    for (index, (name, _, _)) in CONTROLS.iter().enumerate() {
        retained["inflight"] = json!({"kind": "negative_metadata", "name": name, "index": index});
        save_json(out, &format!("progress/NEGATIVE_{index}_STARTED.json"), retained)?;
        let mut req = request(&authority, &models, &gates[0]);
        match index {
            0 => req.protocol_sha256 = "0".repeat(64),
            1 => { req.models.pop(); },
            2 => req.models[2].id = req.models[1].id.clone(),
            3 => req.models.swap(1, 2),
            4 => req.evidence.graph_sha256 = "0".repeat(64),
            _ => unreachable!(),
        }
        let outcome = batch::evaluate(req, &authority);
        let saved = persist_outcome(out, &format!("negative/{name}"), &outcome)?;
        retained["negative_controls"].as_array_mut().context("control journal")?.push(json!({
            "name": name, "retained": saved, "expected_rejection_verified": false,
        }));
        verify_negative(&outcome.report, index)?;
        retained["negative_controls"].as_array_mut().context("controls")?[index]["expected_rejection_verified"] = json!(true);
    }
    ensure!(raw_file(protocol_path)? == protocol_raw, "protocol changed during execution");
    ensure!(raw_file(input_path)? == input_raw, "input manifest changed during execution");
    retained["inflight"] = Value::Null;
    retained["status"] = json!("COMPLETE_TWO_OLD_WORLDS_ALL19_AND_FIVE_METADATA_NEGATIVES");
    retained["complete"] = json!(true);
    retained["independent_checker_pending"] = json!(true);
    Ok(())
}
fn main() {
    let start = Instant::now();
    let args: Vec<String> = std::env::args().collect();
    let mut output: Option<PathBuf> = None;
    let mut retained = json!({
        "schema": 1, "complete": false, "status": "FAILED_RETAINED",
        "fixed_worlds": ["IID_003", "OOD_006"], "fixed_models": 19,
        "new_seed_or_world_calls": 0, "gradient_optimizer_or_planner_calls": 0,
        "CPU_cost": "external waited-child measurement required; not assigned zero",
        "technical_failure_permits_successful_prefix_inference": false,
        "inflight_work_after_process_failure_is_unknown": true,
    });
    let result = (|| -> Result<()> {
        ensure!(args.len() == 5, "driver PROTOCOL EXPECTED_PROTOCOL_SHA INPUTS OUTPUT_NEW_DIRECTORY");
        let pp = Path::new(&args[1]);
        let protocol_raw = raw_file(pp)?;
        enc::bind(&protocol_raw, &args[2])?;
        let protocol = enc::parse(&protocol_raw)?;
        let ip = Path::new(&args[3]);
        let input_raw = raw_file(ip)?;
        enc::bind(&input_raw, text(&protocol["prepared_inputs_manifest"], "sha256")?)?;
        ensure!(input_raw.len() as u64 == integer(&protocol["prepared_inputs_manifest"], "bytes")?, "input manifest extent");
        let inputs = enc::parse(&input_raw)?;
        let out = PathBuf::from(&args[4]);
        fs::create_dir(&out)?;
        output = Some(out.clone());
        fs::create_dir(out.join("normal"))?;
        fs::create_dir(out.join("negative"))?;
        fs::create_dir(out.join("progress"))?;
        let exe = raw_file(&std::env::current_exe()?)?;
        retained["protocol"] = json!({"bytes": protocol_raw.len(), "sha256": enc::sha(&protocol_raw)});
        retained["inputs"] = json!({"bytes": input_raw.len(), "sha256": enc::sha(&input_raw)});
        retained["driver_elf"] = json!({"bytes": exe.len(), "sha256": enc::sha(&exe)});
        save_json(&out, "INVOCATION_BINDING.json", &retained)?;
        run(pp, &protocol_raw, &protocol, ip, &input_raw, &inputs, &out, &mut retained)
    })();
    if let Err(error) = &result { retained["error"] = json!(format!("{error:#}")); }
    retained["driver_wall_before_final_small_receipt_seconds"] = json!(start.elapsed().as_secs_f64());
    let mut saved_ok = false;
    if let Some(out) = output.as_ref() {
        match save_json(out, "DRIVER_RESULT.json", &retained) {
            Ok(_) => saved_ok = true,
            Err(error) => {
                retained["complete"] = json!(false);
                retained["status"] = json!("FAILED_FINAL_RECEIPT_WRITE");
                retained["receipt_error"] = json!(format!("{error:#}"));
            }
        }
    }
    println!("{}", json!({
        "status": retained["status"], "complete": result.is_ok() && saved_ok,
        "driver_result_written": saved_ok,
        "protocol_sha256": retained["protocol"]["sha256"],
        "error": retained["error"], "receipt_error": retained["receipt_error"],
        "outputs_are_old_graph_qualification_only": true,
    }));
    if result.is_err() || !saved_ok { std::process::exit(1); }
}

