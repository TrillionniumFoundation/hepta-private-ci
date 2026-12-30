//! Separate 40-event sharpness trace emitter; every update calls the public kernel.
use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::CellKernelTickV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::TemporalTraceCheckpointV2;
use codex_hepta_neuron::TemporalTraceConfigV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde_json::Value;
use serde_json::json;
use std::error::Error;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::Path;
type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Pair = [Vec<TemporalTraceCheckpointV2>; 2];
const CASE: &str = "sharp-b2-sync-40";
const N: usize = 7;
const F: i128 = 1_i128 << 37;
const H: i64 = 8 * (1 << 24);
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn tick(track: usize, node: usize, sequence: u64, time: u64, drive: i64) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: digest(&format!("temporal-feedback/scope/{node}")),
        objective_digest: digest("temporal-feedback/tau1-half-feedback"),
        ndu_digest: digest("temporal-feedback/ndu"),
        body_digest: digest(&format!("temporal-feedback/body/{node}")),
        input_digest: digest(&format!("{CASE}/{track}/{node}/{sequence}/{time}/{drive}")),
        sequence,
        monotonic_micros: time,
        drive_q24: vec![drive],
        prediction_q24: vec![0],
    }
}
fn states(pair: &Pair) -> Value {
    json!(pair.iter().map(|track| json!({
        "q61":track.iter().map(|x| x.trace_q61()[0].to_string()).collect::<Vec<_>>(),
        "sequence":track.iter().map(CellCheckpointV1::sequence).collect::<Vec<_>>(),
        "time":track.iter().map(TemporalTraceCheckpointV2::monotonic_micros).collect::<Vec<_>>(),
        "checkpoint_digest":track.iter().map(|x| x.digest().to_string()).collect::<Vec<_>>()
    })).collect::<Vec<_>>())
}
fn line(output: &mut Vec<u8>, value: Value) -> Result<()> {
    let row = serde_json::to_vec(&value)?;
    if row.len() > 128 * 1024 || output.len() + row.len() + 1 > (1 << 20) - 65_536 {
        return Err("trace byte limit".into());
    }
    output.extend_from_slice(&row);
    output.push(b'\n');
    Ok(())
}
fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}
fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 2 {
        return Err("usage: temporal_feedback_tau1_sharp_b2 NEW_OUTPUT_DIRECTORY".into());
    }
    let root = Path::new(&args[1]);
    fs::create_dir(root)?;
    let configs = (0..N)
        .map(|node| {
            Ok(TemporalTraceConfigV2 {
                model_digest: digest(&format!("temporal-feedback/head/{node}")),
                normalization_digest: digest("temporal-feedback/normalization"),
                generation: Generation::new(/*value*/ 1)?,
                width: 1,
                time_constant_micros: 1,
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let mut state: Pair = [Vec::with_capacity(N), Vec::with_capacity(N)];
    let mut calls = 0;
    for track in 0..2 {
        for (node, config) in configs.iter().enumerate() {
            state[track].push(
                config
                    .step(
                        &tick(
                            track,
                            node,
                            /*sequence*/ 1,
                            /*time*/ 1,
                            if track == 0 { 4 } else { 0 },
                        ),
                        /*previous*/ None,
                    )?
                    .0,
            );
            calls += 1;
        }
    }
    let mut output = Vec::new();
    line(
        &mut output,
        json!({"type":"initial", "schema":"hepta.temporal-feedback.tau1.sharp-b2.trace.v1",
        "scenario":CASE, "initial_time":1, "events":40, "fairness_B":1, "maximum_delay":0,
        "schedule":"sync", "mode":0, "b_q24":2, "initial_drives_q24":[vec![4;N],vec![0;N]],
        "config_digest":configs.iter().map(|x| x.digest().map(|d| d.to_string())).collect::<std::result::Result<Vec<_>,_>>()?,
        "state":states(&state)}),
    )?;
    for event in 0..40_usize {
        let clock = event as u64 + 2;
        let before = state.clone();
        let mut next = before.clone();
        let mut reads: [Vec<i64>; 2] = [Vec::new(), Vec::new()];
        let mut drives = reads.clone();
        let mut dt: [Vec<u64>; 2] = [Vec::new(), Vec::new()];
        let mut clipped: [Vec<bool>; 2] = [Vec::new(), Vec::new()];
        for track in 0..2 {
            for node in 0..N {
                let old = &before[track][node];
                let elapsed = clock
                    .checked_sub(old.monotonic_micros())
                    .ok_or("clock regression")?;
                if elapsed != 1 {
                    return Err("unexpected own dt".into());
                }
                let read = before[track][(node + 1) % N]
                    .trace_q24()
                    .next()
                    .ok_or("missing scalar")?;
                let raw = i128::from(read / 2) + 2;
                let drive = raw.clamp(-i128::from(H), i128::from(H)) as i64;
                next[track][node] = configs[node]
                    .step(
                        &tick(
                            track,
                            node,
                            old.sequence().checked_add(1).ok_or("sequence overflow")?,
                            clock,
                            drive,
                        ),
                        Some(old),
                    )?
                    .0;
                calls += 1;
                reads[track].push(read);
                drives[track].push(drive);
                dt[track].push(elapsed);
                clipped[track].push(raw != i128::from(drive));
            }
        }
        line(
            &mut output,
            json!({"type":"event", "event":event, "clock":clock, "mode":0,
            "selected":(0..N).collect::<Vec<_>>(), "source_index":(0..N).map(|i|(i+1)%N).collect::<Vec<_>>(),
            "history_index":vec![event;N], "requested_delay_all":vec![0;N], "effective_delay":vec![0;N],
            "external_b_all_q24":vec![2;N], "read_q24":reads, "drive_q24":drives,
            "local_dt":dt, "clipped":clipped, "after":states(&next)}),
        )?;
        state = next;
    }
    if calls != 574 {
        return Err("incomplete native workload".into());
    }
    let filename = format!("{CASE}.jsonl");
    write_new(&root.join(&filename), &output)?;
    let exe = std::env::current_exe()?;
    if fs::metadata(&exe)?.len() > 256 * 1024 * 1024 {
        return Err("executable size limit".into());
    }
    let manifest = json!({"schema":"hepta.temporal-feedback.tau1.sharp-b2.manifest.v1",
        "status":"trace_emitted_not_independently_checked", "scenario":CASE, "events":40, "rows":41,
        "coordinates":N, "trajectories":2, "width_per_kernel":1, "tau_micros":1, "initial_time":1,
        "mode":0, "B":1, "D":0, "b_q24":2, "F_q61_per_q24":F.to_string(), "H_drive_q24":H,
        "S_sharp_q61":(2*F+1).to_string(), "initial_kernel_calls":14, "event_kernel_calls":560,
        "actual_kernel_calls":calls, "max_total_output_bytes":1<<20,
        "compiled_source_revision":option_env!("HEPTA_SOURCE_REVISION").unwrap_or("not_embedded"),
        "executable_sha256":Digest32::of_bytes(&fs::read(exe)?).to_string(),
        "file":{"name":filename,"bytes":output.len(),"sha256":Digest32::of_bytes(&output).to_string()}});
    let bytes = serde_json::to_vec_pretty(&manifest)?;
    if bytes.len() > 65_536 {
        return Err("manifest size limit".into());
    }
    write_new(&root.join("MANIFEST.json"), &bytes)?;
    println!("emitted 40 events and 574 public kernel calls; independent checker not run");
    Ok(())
}
