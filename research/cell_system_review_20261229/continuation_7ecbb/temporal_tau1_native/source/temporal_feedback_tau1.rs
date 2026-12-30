//! Public TemporalTraceConfigV2 trace emitter; no learning or owner-adoption claim.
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
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;

const N: usize = 7;
const H: i64 = 8 * (1 << 24);
const F: i128 = 1_i128 << 37;
const EVENTS: usize = 420;
const MAX_FILE_BYTES: usize = 4 * 1024 * 1024;
const MAX_TOTAL_BYTES: usize = 64 * 1024 * 1024;
type Pair = [Vec<TemporalTraceCheckpointV2>; 2];
type Fallible<T> = Result<T, Box<dyn Error>>;

#[derive(Clone, Copy)]
enum Schedule {
    Synchronous,
    RoundRobin,
}
#[derive(Clone, Copy)]
enum Purpose {
    Main,
    FixedGainCounterexample,
}
struct Case {
    seed: u64,
    delay: usize,
    schedule: Schedule,
    purpose: Purpose,
}
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        z ^ (z >> 31)
    }
}

fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}

fn tick(
    case: &str,
    track: usize,
    node: usize,
    sequence: u64,
    time: u64,
    drive: i64,
) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: digest(&format!("temporal-feedback/scope/{node}")),
        objective_digest: digest("temporal-feedback/tau1-half-feedback"),
        ndu_digest: digest("temporal-feedback/ndu"),
        body_digest: digest(&format!("temporal-feedback/body/{node}")),
        input_digest: digest(&format!("{case}/{track}/{node}/{sequence}/{time}/{drive}")),
        sequence,
        monotonic_micros: time,
        drive_q24: vec![drive],
        prediction_q24: vec![0],
    }
}

fn states(pair: &Pair) -> Value {
    Value::Array(pair.iter().map(|track| json!({
        "q61": track.iter().map(|state| state.trace_q61()[0].to_string()).collect::<Vec<_>>(),
        "sequence": track.iter().map(CellCheckpointV1::sequence).collect::<Vec<_>>(),
        "time": track.iter().map(TemporalTraceCheckpointV2::monotonic_micros).collect::<Vec<_>>(),
        "checkpoint_digest": track.iter().map(|state| state.digest().to_string()).collect::<Vec<_>>()
    })).collect())
}

fn line(
    output: &mut BufWriter<File>,
    value: &Value,
    bytes: &mut usize,
    limit: usize,
) -> Fallible<()> {
    let encoded = serde_json::to_vec(value)?;
    let next = bytes
        .checked_add(encoded.len() + 1)
        .ok_or("output byte count overflow")?;
    if encoded.len() > 128 * 1024 || next > limit {
        return Err("trace size limit".into());
    }
    output.write_all(&encoded)?;
    output.write_all(b"\n")?;
    *bytes = next;
    Ok(())
}

fn run_case(root: &Path, case: &Case, remaining_bytes: usize) -> Fallible<Value> {
    let output_limit = MAX_FILE_BYTES.min(remaining_bytes);
    let (schedule_name, fairness) = match case.schedule {
        Schedule::Synchronous => ("sync", 1),
        Schedule::RoundRobin => ("rr", 7),
    };
    let (id, events, rotation, initial_a) = match case.purpose {
        Purpose::Main => {
            let rotation = case.seed as usize % N;
            let base = [H, -H, H - 1, -H + 1, 1, -1, 0];
            (
                format!("seed{}-d{}-{schedule_name}", case.seed, case.delay),
                EVENTS,
                rotation,
                (0..N).map(|i| base[(i + rotation) % N]).collect::<Vec<_>>(),
            )
        }
        Purpose::FixedGainCounterexample => (
            "negative-fixed-gain-rr-dt7".to_owned(),
            7,
            0,
            vec![16, 0, 0, 0, 0, 0, 0],
        ),
    };
    let initial_b = match case.purpose {
        Purpose::Main => initial_a.iter().map(|&value| -value).collect(),
        Purpose::FixedGainCounterexample => vec![0; N],
    };
    let initial_drives = [initial_a, initial_b];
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
        .collect::<Fallible<Vec<_>>>()?;
    let mut initial: Pair = [Vec::with_capacity(N), Vec::with_capacity(N)];
    for track in 0..2 {
        for (node, config) in configs.iter().enumerate() {
            initial[track].push(
                config
                    .step(
                        &tick(
                            &id,
                            track,
                            node,
                            /*sequence*/ 1,
                            /*time*/ 1,
                            initial_drives[track][node],
                        ),
                        /*previous*/ None,
                    )?
                    .0,
            );
        }
    }
    let filename = format!("{id}.jsonl");
    let path = root.join(&filename);
    let mut output = BufWriter::new(
        OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)?,
    );
    let mut byte_count = 0;
    let mut history = vec![initial];
    line(
        &mut output,
        &json!({"type":"initial", "schema":"hepta.temporal-feedback.tau1.v1",
        "scenario":id, "seed":case.seed, "maximum_delay":case.delay, "schedule":schedule_name,
        "fairness_B":fairness, "events":events, "rr_offset":rotation, "initial_drives_q24":initial_drives,
        "config_digest":configs.iter().map(|config| config.digest().map(|d| d.to_string())).collect::<Result<Vec<_>,_>>()?,
        "state":states(&history[0])}),
        &mut byte_count,
        output_limit,
    )?;
    let mut rng = Rng(case.seed);
    let mut actual_updates = 0_usize;
    for event in 0..events {
        let clock = event as u64 + 2;
        let mut requested_delay = vec![0; N];
        let mut external = vec![0_i64; N];
        let mode = match case.purpose {
            Purpose::Main => {
                let mode = rng.next() % 2;
                // Consume both draws for every coordinate, including inactive ones.
                for node in 0..N {
                    requested_delay[node] = (rng.next() % (case.delay as u64 + 1)) as usize;
                    external[node] = (rng.next() % 17) as i64 - 8;
                }
                mode
            }
            Purpose::FixedGainCounterexample => 0,
        };
        let selected: Vec<usize> = match case.schedule {
            Schedule::Synchronous => (0..N).collect(),
            Schedule::RoundRobin => vec![(event + rotation) % N],
        };
        let sources: Vec<_> = selected
            .iter()
            .map(|&node| {
                if mode == 0 {
                    (node + 1) % N
                } else {
                    (node + N - 1) % N
                }
            })
            .collect();
        let indices: Vec<_> = selected
            .iter()
            .map(|&node| event.saturating_sub(requested_delay[node]))
            .collect();
        let effective_delay: Vec<_> = indices.iter().map(|&index| event - index).collect();
        let mut reads: [Vec<i64>; 2] = [Vec::new(), Vec::new()];
        let mut drives: [Vec<i64>; 2] = [Vec::new(), Vec::new()];
        let mut local_dt: [Vec<u64>; 2] = [Vec::new(), Vec::new()];
        let mut clipped: [Vec<bool>; 2] = [Vec::new(), Vec::new()];
        let mut next = history[event].clone();
        for track in 0..2 {
            for (position, &node) in selected.iter().enumerate() {
                let old = &history[event][track][node];
                let dt = clock
                    .checked_sub(old.monotonic_micros())
                    .filter(|&dt| dt > 0)
                    .ok_or("nonpositive local dt")?;
                let read = history[indices[position]][track][sources[position]]
                    .trace_q24()
                    .next()
                    .ok_or("missing scalar readout")?;
                let unbounded = i128::from(read / 2) + i128::from(external[node]);
                let drive = unbounded.clamp(-i128::from(H), i128::from(H)) as i64;
                let sequence = old.sequence().checked_add(1).ok_or("sequence overflow")?;
                next[track][node] = configs[node]
                    .step(&tick(&id, track, node, sequence, clock, drive), Some(old))?
                    .0;
                reads[track].push(read);
                drives[track].push(drive);
                local_dt[track].push(dt);
                clipped[track].push(unbounded != i128::from(drive));
                actual_updates += 1;
            }
        }
        if local_dt[0] != local_dt[1] {
            return Err("paired clocks diverged".into());
        }
        line(
            &mut output,
            &json!({"type":"event", "event":event, "clock":clock, "mode":mode,
            "selected":selected, "source_index":sources, "history_index":indices,
            "requested_delay_all":requested_delay, "effective_delay":effective_delay,
            "external_b_all_q24":external, "read_q24":reads, "drive_q24":drives,
            "local_dt":local_dt, "clipped":clipped, "after":states(&next)}),
            &mut byte_count,
            output_limit,
        )?;
        history.push(next);
    }
    output.flush()?;
    output.get_ref().sync_all()?;
    drop(output);
    let bytes = fs::read(&path)?;
    if bytes.len() != byte_count {
        return Err("trace byte count mismatch".into());
    }
    Ok(
        json!({"file":filename, "bytes":byte_count, "sha256":Digest32::of_bytes(&bytes).to_string(),
        "kind":match case.purpose { Purpose::Main => "main", Purpose::FixedGainCounterexample => "negative_control" },
        "seed":case.seed, "D":case.delay, "B":fairness, "events":events, "rows":events+1,
        "initial_kernel_calls":2*N, "event_kernel_calls":actual_updates}),
    )
}

fn main() -> Fallible<()> {
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 2 {
        return Err("usage: temporal_feedback_tau1 NEW_OUTPUT_DIRECTORY".into());
    }
    let root = Path::new(&args[1]);
    fs::create_dir(root)?; // Existing directories, including symlinks, are refused.
    let mut cases = Vec::new();
    for seed in [0, 1, 17, 97] {
        for delay in [0, 1, 3, 9] {
            for schedule in [Schedule::Synchronous, Schedule::RoundRobin] {
                cases.push(Case {
                    seed,
                    delay,
                    schedule,
                    purpose: Purpose::Main,
                });
            }
        }
    }
    cases.push(Case {
        seed: 0,
        delay: 0,
        schedule: Schedule::RoundRobin,
        purpose: Purpose::FixedGainCounterexample,
    });
    let mut files = Vec::new();
    let mut trace_bytes = 0_usize;
    let mut rows = 0_u64;
    let mut kernel_calls = 0_u64;
    for case in &cases {
        let file = run_case(root, case, MAX_TOTAL_BYTES - 65_536 - trace_bytes)?;
        trace_bytes += file["bytes"].as_u64().ok_or("missing byte count")? as usize;
        rows += file["rows"].as_u64().ok_or("missing row count")?;
        kernel_calls += file["initial_kernel_calls"]
            .as_u64()
            .ok_or("missing initial calls")?
            + file["event_kernel_calls"]
                .as_u64()
                .ok_or("missing event calls")?;
        files.push(file);
    }
    if files.len() != 33 || rows != 13_480 || kernel_calls != 107_996 {
        return Err("incomplete frozen workload".into());
    }
    let executable = std::env::current_exe()?;
    if fs::metadata(&executable)?.len() > 256 * 1024 * 1024 {
        return Err("executable size limit".into());
    }
    let executable_digest = Digest32::of_bytes(&fs::read(executable)?).to_string();
    let manifest = json!({"schema":"hepta.temporal-feedback.tau1.manifest.v1",
        "status":"trace_emitted_not_independently_checked", "source_file":"temporal_feedback_tau1.rs",
        "compiled_source_revision":option_env!("HEPTA_SOURCE_REVISION").unwrap_or("not_embedded"),
        "executable_sha256":executable_digest, "main_scenarios":32, "negative_controls":1,
        "main_events":13_440, "all_rows":rows, "actual_kernel_calls":kernel_calls,
        "trace_bytes":trace_bytes, "max_total_output_bytes":MAX_TOTAL_BYTES,
        "width_per_kernel":1, "coordinates":N, "trajectories":2, "tau_micros":1,
        "F_q61_per_q24":F.to_string(), "H_drive_q24":H, "initial_time":1,
        "external_b_q24_min":-8, "external_b_q24_max":8,
        "comparison":{"q":"3/4", "R_q24":format!("{}/{}", F+1,F), "S_q61":(4*F+4).to_string()},
        "mode0_source":"(i+1)%7", "mode1_source":"(i+6)%7",
        "rng":"SplitMix64: one mode then delay,b for each coordinate per main event",
        "files":files});
    let bytes = serde_json::to_vec_pretty(&manifest)?;
    if bytes.len() > 65_536 {
        return Err("manifest size limit".into());
    }
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join("MANIFEST.json"))?;
    output.write_all(&bytes)?;
    output.sync_all()?;
    println!(
        "emitted 32 main scenarios and 1 separate negative control; independent checker not run"
    );
    Ok(())
}
