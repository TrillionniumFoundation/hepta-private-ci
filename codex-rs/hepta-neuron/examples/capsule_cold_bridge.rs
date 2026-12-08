//! Linux research bridge. Executes pinned cold workers; never grants CURRENT.

use std::collections::BTreeMap;
use std::error::Error;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_neuron::CellCapsuleCheckpointV1;
use codex_hepta_neuron::CellCapsuleFilePinsV1;
use codex_hepta_neuron::CellCapsuleFilesV1;
use codex_hepta_neuron::CellCapsuleOperationV1;
use codex_hepta_neuron::CellCapsuleRequestBindingV1;
use codex_hepta_neuron::CellCapsuleRequestSpecV1;
use codex_hepta_neuron::CellCapsuleRequestV1;
use codex_hepta_neuron::CellRawArrayBundleV1;
use codex_hepta_neuron::CellRawArrayDTypeV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Deserialize)]
struct Configuration {
    fixture: PathBuf,
    events: PathBuf,
    source_root: PathBuf,
    python: PathBuf,
    adapter_root: PathBuf,
    output: PathBuf,
    target_time_ns: u64,
    source_pins: BTreeMap<String, String>,
}

fn read(path: &Path, limit: u64) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err("bounded artifact exceeded".into());
    }
    Ok(bytes)
}

fn create(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn bundle(folder: &Path) -> Result<CellRawArrayBundleV1> {
    Ok(CellRawArrayBundleV1::from_parts(
        read(&folder.join("INDEX.json"), 512 * 1024)?,
        read(&folder.join("ARRAYS.bin"), 64 * 1024 * 1024)?,
    )?)
}

fn checkpoint(folder: &Path, raw: &Path) -> Result<CellCapsuleCheckpointV1> {
    let files = CellCapsuleFilesV1 {
        contract: read(&folder.join("capsule/CONTRACT.json"), 512 * 1024)?,
        arrays_npz: read(&folder.join("capsule/arrays.npz"), 64 * 1024 * 1024)?,
        manifest: read(&folder.join("capsule/MANIFEST.json"), 4096)?,
        anchor: read(&folder.join("ANCHOR.json"), 16 * 1024)?,
    };
    let pins = CellCapsuleFilePinsV1 {
        manifest: Digest32::of_bytes(&files.manifest),
        anchor: Digest32::of_bytes(&files.anchor),
    };
    Ok(CellCapsuleCheckpointV1::from_complete_files(
        files,
        bundle(raw)?,
        pins,
    )?)
}

fn run(command: &mut Command, logs: &Path, label: &str) -> Result<u128> {
    let stdout = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(logs.join(format!("{label}.stdout")))?;
    let stderr = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(logs.join(format!("{label}.stderr")))?;
    let started = Instant::now();
    let status = command.stdout(stdout).stderr(stderr).status()?;
    let elapsed = started.elapsed().as_nanos();
    create(
        &logs.join(format!("{label}.EXECUTION.json")),
        &serde_json::to_vec(&json!({
            "status": status.code(), "elapsed_nanos": elapsed, "command": format!("{command:?}")
        }))?,
    )?;
    if !status.success() {
        return Err(format!("{label} failed; original outcome retained").into());
    }
    Ok(elapsed)
}

fn verify_readout(
    state: &CellCapsuleCheckpointV1,
    arrays: &CellRawArrayBundleV1,
    result: &Value,
) -> Result<()> {
    if arrays.arrays().len() != 6 * state.clocks().len()
        || result["schema"] != "hepta.population-readout.fp64.v1"
    {
        return Err("complete typed readout required".into());
    }
    let records = result["arrays"]
        .as_object()
        .ok_or("readout array records")?;
    if records.len() != arrays.arrays().len() {
        return Err("readout roster changed".into());
    }
    for array in arrays.arrays() {
        let (id, channel) = array
            .name
            .rsplit_once("__")
            .ok_or("readout model identity")?;
        let clock = state
            .clocks()
            .iter()
            .find(|clock| clock.model_id == id)
            .ok_or("readout model absent")?;
        let dtype = match array.dtype {
            CellRawArrayDTypeV1::Float64Le => "<f8",
            CellRawArrayDTypeV1::Int64Le => "<i8",
            CellRawArrayDTypeV1::Bool => "|b1",
        };
        if records.get(array.name)
            != Some(&json!({"dtype": dtype, "shape": array.shape,
            "sha256": Digest32::of_bytes(array.bytes).to_string()}))
        {
            return Err("readout shape, dtype or bytes changed".into());
        }
        match channel {
            "tick" => {
                if array.dtype != CellRawArrayDTypeV1::Int64Le
                    || !array.shape.is_empty()
                    || u64::try_from(i64::from_le_bytes(array.bytes.try_into()?))? != clock.tick
                {
                    return Err("readout clock mismatch".into());
                }
            }
            "feature" | "prediction" | "memory" | "credit_feature" | "credit" => {
                if array.dtype != CellRawArrayDTypeV1::Float64Le {
                    return Err("readout requires original FP64".into());
                }
            }
            _ => return Err("unknown readout channel".into()),
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let began = Instant::now();
    let path = std::env::args()
        .nth(1)
        .ok_or("configuration path required")?;
    let config_bytes = read(Path::new(&path), 64 * 1024)?;
    let config: Configuration = serde_json::from_slice(&config_bytes)?;
    let expected = [
        "capsule_backend.py",
        "capsule_types.py",
        "capsule_worker.py",
        "export_raw_arrays.py",
    ];
    if config.source_pins.len() != expected.len() {
        return Err("complete adapter source pins required".into());
    }
    for name in expected {
        let actual =
            Digest32::of_bytes(&read(&config.adapter_root.join(name), 512 * 1024)?).to_string();
        if config.source_pins.get(name) != Some(&actual) {
            return Err("adapter source pin changed".into());
        }
    }
    let mut state = Arc::new(checkpoint(&config.fixture, &config.fixture.join("raw"))?);
    let original = state.clone();
    let events = read(&config.events, 1024 * 1024)?;
    std::fs::create_dir(&config.output)?;
    create(&config.output.join("CONFIGURATION.json"), &config_bytes)?;
    let scope = CellScopeV1 {
        agent_id: StableId::new("native-capsule-probe")?,
        cell_id: StableId::new("hcsn-population")?,
        run_id: StableId::new("unanchored-mechanism")?,
        principal_digest: Digest32::of_bytes(b"no-current-source-grant"),
    };
    let mut prior_folder = config.fixture.clone();
    let mut records = Vec::new();
    let mut prior_readout: Option<CellRawArrayBundleV1> = None;
    for (revision, operation) in [
        CellCapsuleOperationV1::Advance,
        CellCapsuleOperationV1::Read,
    ]
    .into_iter()
    .enumerate()
    {
        let label = match operation {
            CellCapsuleOperationV1::Advance => "advance",
            CellCapsuleOperationV1::Read => "read",
        };
        let spec = CellCapsuleRequestSpecV1 {
            binding: CellCapsuleRequestBindingV1 {
                scope: scope.clone(),
                definition_digest: original.components()["source_sha256"],
                source_frontier: Digest32::of_bytes(b"UNANCHORED-original-research"),
                writer_epoch: 1,
                revision: revision as u64,
            },
            operation_id: StableId::new(format!("native-{label}"))?,
            operation,
            target_time_ns: config.target_time_ns,
            admitted_at_micros: 1,
            deadline_micros: u64::MAX,
        };
        let input = match operation {
            CellCapsuleOperationV1::Advance => events.clone(),
            CellCapsuleOperationV1::Read => Vec::new(),
        };
        let request = CellCapsuleRequestV1::new(spec, state.clone(), input)?;
        let contract: Value = serde_json::from_slice(&state.files().contract)?;
        let models = contract["models"]
            .as_array()
            .ok_or("model roster required")?;
        let expected_kernel_calls = state
            .clocks()
            .iter()
            .zip(request.target_ticks())
            .zip(models)
            .try_fold(0_u64, |total, ((clock, target), model)| {
                let tracks = u64::try_from(model["tracks"].as_array()?.len()).ok()?;
                total.checked_add((target - clock.tick).checked_mul(tracks)?.checked_mul(2)?)
            })
            .ok_or("kernel count overflow")?;
        let anchor: Value = serde_json::from_slice(&state.files().anchor)?;
        let adapter_sources: BTreeMap<_, _> = config
            .source_pins
            .iter()
            .filter(|(name, _)| name.as_str() != "export_raw_arrays.py")
            .collect();
        let wire = json!({"schema":"hepta.population-backend-request.v1", "operation_id":request.spec().operation_id.as_str(),
            "operation":label, "from_time_ns":state.physical_time_ns(), "to_time_ns":config.target_time_ns,
            "source_root":config.source_root, "events_path":config.events, "adapter_sources":adapter_sources,
            "checkpoint":{"folder":prior_folder.join("capsule"), "anchor_path":prior_folder.join("ANCHOR.json"),
                "identity":{"schema":anchor["schema"], "manifest_sha256":state.file_pins().manifest.to_string(),
                    "anchor_sha256":state.file_pins().anchor.to_string(), "components":anchor["components"],
                    "model_ids":anchor["model_ids"], "artifact_bytes":state.files().contract.len()+state.files().manifest.len()+state.files().arrays_npz.len()}}});
        let wire_bytes = serde_json::to_vec(&wire)?;
        let wire_digest = Digest32::of_bytes(&wire_bytes);
        let request_path = config.output.join(format!("{label}.REQUEST.json"));
        create(&request_path, &wire_bytes)?;
        let output = config.output.join(label);
        let mut worker = Command::new(&config.python);
        worker
            .arg(config.adapter_root.join("capsule_worker.py"))
            .arg("--request")
            .arg(&request_path)
            .arg("--request-sha256")
            .arg(wire_digest.to_string())
            .arg("--output")
            .arg(&output);
        let host_worker_nanos = run(&mut worker, &config.output, label)?;
        let result: Value =
            serde_json::from_slice(&read(&output.join("RESULT.json"), 512 * 1024)?)?;
        if result["status"] != "COMPLETED"
            || result["schema"] != "hepta.population-backend-result.v1"
            || result["request_sha256"] != wire_digest.to_string()
            || result["operation_id"] != request.spec().operation_id.as_str()
            || result["anchor_posture"] != "UNANCHORED"
            || result["authority"] != "DENY_ALL"
            || result["cost"]["state_steps"].as_u64() != Some(request.expected_steps())
            || result["cost"]["kernel_attempts"].as_u64() != Some(expected_kernel_calls)
            || result["cost"]["kernel_calls"].as_u64() != Some(expected_kernel_calls)
            || result["cost"]["new_fits"].as_u64() != Some(0)
            || result["cost"]["new_scientific_population"].as_u64() != Some(0)
        {
            return Err(
                "worker receipt rejected; original cost and pending record retained".into(),
            );
        }
        for (kind, source) in [
            ("state", output.join("capsule/arrays.npz")),
            ("readout", output.join("READOUT.npz")),
        ] {
            let mut export = Command::new(&config.python);
            export
                .arg(config.adapter_root.join("export_raw_arrays.py"))
                .arg("--input")
                .arg(source)
                .arg("--output")
                .arg(output.join(format!("raw-{kind}")));
            run(
                &mut export,
                &config.output,
                &format!("{label}-export-{kind}"),
            )?;
        }
        let next = Arc::new(checkpoint(&output, &output.join("raw-state"))?);
        request.validate_successor(&next)?;
        let readout = bundle(&output.join("raw-readout"))?;
        let npz = read(&output.join("READOUT.npz"), 64 * 1024 * 1024)?;
        if readout.source_digest() != Digest32::of_bytes(&npz)
            || result["readout"]["sha256"] != readout.source_digest().to_string()
            || result["readout"]["bytes"].as_u64() != Some(npz.len() as u64)
        {
            return Err("full readout artifact binding".into());
        }
        verify_readout(&next, &readout, &result["readout"])?;
        if let Some(prior) = &prior_readout
            && !prior.arrays().eq(readout.arrays())
        {
            return Err("cold read changed original output bytes".into());
        }
        records.push(json!({"native_request_digest":request.request_digest().to_string(),
            "native_semantic_digest":request.semantic_digest().to_string(), "worker_request_sha256":wire_digest.to_string(),
            "checkpoint_digest":next.digest().to_string(), "state_arrays":next.arrays().arrays().len(),
            "readout_arrays":readout.arrays().len(), "host_worker_elapsed_nanos":host_worker_nanos, "original_result":result}));
        state = next;
        prior_folder = output;
        prior_readout = Some(readout);
    }
    if original.arrays().arrays().eq(state.arrays().arrays()) {
        return Err("continuation must change actual state".into());
    }
    if records[0]["original_result"]["pid"] == records[1]["original_result"]["pid"] {
        return Err("cold worker PID reused".into());
    }
    let report = json!({"schema":"hepta.native-capsule-cold-bridge.v1", "anchor_posture":"UNANCHORED", "authority":"DENY_ALL",
        "initial_state_arrays":original.arrays().arrays().len(), "final_state_arrays":state.arrays().arrays().len(),
        "elapsed_nanos":began.elapsed().as_nanos(), "records":records});
    create(
        &config.output.join("REPORT.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
