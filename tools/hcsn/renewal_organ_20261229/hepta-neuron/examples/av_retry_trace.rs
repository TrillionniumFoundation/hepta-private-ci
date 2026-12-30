//! Real public Cell/trace/owner APIs, local generated observations only.
//! This example has no account, external dispatch or effect authority.
#![forbid(unsafe_code)]

use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};
use std::io::{self, Read, Write};
use std::time::Instant;

type Def = CellDefinitionV1<TemporalTraceConfigV2>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, TemporalTraceConfigV2>;
type Check<T> = Result<T, String>;
const Q: i64 = 1 << 24;
const FIRST: u64 = 4_000_000;
const TAU: u64 = 1_500_000;
const DEADLINE: u64 = 2_000_000;
const LOG: &str = "av-retry-v1.journal";
const WIT: &str = "av-retry-v1.witness";
const NAMES: [&str; 8] = [
    "play", "pause", "stop", "plus", "minus", "previous", "next", "abstain",
];
const CAP: usize = 4096;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Job {
    generation: u64,
    permutation: [usize; 7], // zero-based pitch -> one-based icon
    events: Vec<Event>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Event {
    id: u64,
    pitch: u8,
    #[serde(default)]
    at_micros: Option<u64>,
}

fn why(x: impl std::fmt::Debug) -> String {
    format!("{x:?}")
}
fn id(name: &str) -> StableId {
    StableId::new(name).unwrap_or_else(|_| unreachable!("only bounded local identifiers"))
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn hex(v: Digest32) -> String {
    v.as_array().iter().map(|b| format!("{b:02x}")).collect()
}
fn scope() -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("offline-fixture"),
        cell_id: id("offline-pitch-cell"),
        run_id: id("isolated-sequence"),
        principal_digest: d("synthetic local test scope only; no account or principal capability"),
    }
}
fn gen1() -> Check<Generation> {
    Generation::new(1).map_err(why)
}
fn time(start: Instant) -> u64 {
    u64::try_from(start.elapsed().as_micros()).unwrap_or(u64::MAX)
}
fn base_config(job: &Job, timeline: Digest32) -> Check<Def> {
    let mut sorted = job.permutation;
    sorted.sort_unstable();
    if sorted != [1, 2, 3, 4, 5, 6, 7] {
        return Err("not_bijective".into());
    }
    let generation = Generation::new(job.generation).map_err(why)?;
    let cell = scope().cell_id;
    let enc = pure_encoder_digest_v1();
    // Seven action rows, one value row (sum of the one-hot), zero uncertainty.
    let mut w = vec![0_i64; 9 * 7];
    for (pitch, &icon) in job.permutation.iter().enumerate() {
        w[(icon - 1) * 7 + pitch] = Q;
        w[7 * 7 + pitch] = Q;
    }
    let bias = vec![0; 9];
    let digest = canonical_cell_head_digest_v1(&cell, generation, enc, 7, 7, &w, &bias, 0);
    let _ =
        CellHeadV1::new(cell.clone(), generation, enc, digest, 7, 7, w, bias, 0).map_err(why)?;
    let native = TemporalTraceConfigV2 {
        model_digest: digest,
        normalization_digest: d("Q24 integral one-hot, no gain"),
        generation,
        width: 8,
        time_constant_micros: TAU,
    };
    let schema = d("TemporalTraceV2 width 8; pitch observation v1");
    let native_digest = native.digest().map_err(why)?;
    let model_manifest_digest = Digest32::of_bytes(
        &[
            digest.as_array().as_slice(),
            native_digest.as_array().as_slice(),
            schema.as_array().as_slice(),
        ]
        .concat(),
    );
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("pitch-q24"),
        generation,
        model_id: id("pure-pitch-v1"),
        model_manifest_digest,
        encoder_digest: enc,
        head_digest: digest,
        weights_digest: digest,
        tokenizer_digest: d("one byte symbol 0..6"),
        preprocessor_digest: enc,
        quantization_digest: d("Q24; trace Q61"),
        runtime_digest: pure_runtime_digest_v1(),
        device_digest: d(std::env::consts::ARCH),
        normalization_digest: native.normalization_digest,
        native_config_digest: native_digest,
        input_feature_dimension: 15,
        state_width: 8,
        modulator_dimension: 1,
        // Test-only 100% pessimistic bounds, no measured field qualification.
        calibration: NeuronCalibrationProfileV1 {
            generation,
            calibration_artifact_digest: d("fixture only; unknown calibration; cap 1e6"),
            ood_artifact_digest: d("fixture only; no OOD attestation"),
            valid_from_sequence: 1,
            expires_after_sequence: 1024,
            zero_confidence_error_q24: Q,
            maximum_in_domain_error_q24: Q,
            minimum_confidence_ppm: 0,
            maximum_ood_ppm: 1_000_000,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1_000_000,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 500_000,
            p99_latency_micros: 1_000_000,
            transient_allocation_bytes: 65536,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    let candidates = NAMES
        .iter()
        .enumerate()
        .map(|(i, s)| CellCandidateV1 {
            candidate_id: id(s),
            activation_index: i,
            kind: if i == 7 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    let def = CellDefinitionV1 {
        cell_id: cell,
        bundle_digest: Digest32::of_bytes(
            &[
                model_manifest_digest.as_array().as_slice(),
                timeline.as_array().as_slice(),
            ]
            .concat(),
        ),
        state_schema_digest: schema,
        runtime,
        native,
        candidates,
        max_input_bytes: 1,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 65536,
    };
    def.semantic_digest().map_err(why)?;
    Ok(def)
}

fn isolated_files() -> Check<(File, File)> {
    let cwd = std::env::current_dir().map_err(why)?;
    let temp = std::env::temp_dir().canonicalize().map_err(why)?;
    if cwd == temp || !cwd.starts_with(temp) {
        return Err("use_private_temp_directory".into());
    }
    let mut n = 0;
    for item in std::fs::read_dir(&cwd).map_err(why)? {
        let file = item.map_err(why)?;
        if !(file.file_name() == LOG || file.file_name() == WIT)
            || !file.file_type().map_err(why)?.is_file()
        {
            return Err("expected_empty_directory_or_own_journal_pair".into());
        }
        n += 1;
    }
    if n == 1 {
        return Err("incomplete_journal_pair".into());
    }
    let open = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(n == 0)
            .truncate(false)
            .open(name)
            .map_err(why)
    };
    Ok((open(LOG)?, open(WIT)?))
}
fn journal(def: &Def) -> Check<Journal> {
    let (log, wit) = isolated_files()?;
    let witness = FileAnchorWitnessStore::open(
        wit,
        JournalScope {
            scope_digest: d("isolated-pitch-sequence-journal"),
            objective_digest: d("offline observation test"),
        },
        gen1()?,
        CAP,
    )
    .map_err(why)?;
    CellOwnerJournalV1::open(
        log,
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope(),
            definition: def.clone(),
            source_frontier: def.bundle_digest,
            writer_epoch: 1,
        }],
        CAP,
    )
    .map_err(why)
}
fn status(j: &Journal) -> Check<Value> {
    let state = j.snapshot(&scope()).map_err(why)?;
    Ok(match state.checkpoint {
        None => json!({"revision":state.revision,"sequence":0,"checkpoint":null,"trace_q61":[]}),
        Some(k) => {
            json!({"revision":state.revision,"sequence":k.sequence(),"at_micros":k.monotonic_micros(),
            "trace_q61":k.trace_q61().iter().map(|x|x.to_string()).collect::<Vec<_>>(),
            "trace_q24":k.trace_q24().collect::<Vec<_>>(),"checkpoint":hex(k.digest())})
        }
    })
}

// An immutable test tape. The decoder never receives this tape. The timeline
// binds attempted substitutions, including events not yet executed.
fn timeline(job: &Job, dt: u64) -> Check<Digest32> {
    if job.events.is_empty() || job.events.len() > 128 || !(1..=4_000_000).contains(&dt) {
        return Err("invalid tape".into());
    }
    let mut data = b"offline-tape-v1".to_vec();
    data.extend(job.generation.to_be_bytes());
    data.extend(dt.to_be_bytes());
    for (pos, event) in job.events.iter().enumerate() {
        let tick = FIRST + (pos as u64) * dt;
        if event.id != pos as u64 + 1 || event.pitch > 6 || event.at_micros != Some(tick) {
            return Err("invalid event".into());
        }
        data.extend(event.id.to_be_bytes());
        data.extend(tick.to_be_bytes());
        data.push(event.pitch);
    }
    Ok(Digest32::of_bytes(&data))
}
struct Clock {
    origin: Instant,
    base: u64,
}
impl Clock {
    fn at(&self) -> u64 {
        self.base.saturating_add(time(self.origin))
    }
    fn advance(&mut self, t: u64) {
        if self.at() < t {
            self.base = t;
            self.origin = Instant::now()
        }
    }
}

// Q38 positive two-source affine rows. This is an integer reference port of
// the eight effective temporal_decode.py rows, not the HIA binary.
fn fast(x: &[i64], y: &[i64]) -> Check<Value> {
    if x.len() != 8 || y.len() != 8 || x.iter().chain(y).any(|v| !(0..=Q).contains(v)) {
        return Err("Q24 shape".into());
    }
    let p = 1i128 << 22;
    let s = 1i128 << 38;
    let t = TAU as i128;
    let mut scores = [0u64; 8];
    let mut remainder = [0u64; 8];
    let mut winner = None;
    let mut count = 0;
    for i in 0..8 {
        let a = t * (s / p);
        let b = (t + 1) * (s / p);
        let accum = i128::from(Q - x[i]) * a + i128::from(y[i]) * b;
        scores[i] = u64::try_from(accum / s).map_err(why)?;
        remainder[i] = u64::try_from(accum % s).map_err(why)?;
        if scores[i] >= 4 * TAU + 2 {
            winner = Some(i + 1);
            count += 1
        }
    }
    if count != 1 {
        winner = None
    }
    Ok(json!({"scores":scores,"remainders":remainder,"icon":winner}))
}

fn pause(stage: &str, clock: &Clock, x: Value) -> ! {
    println!(
        "{}",
        json!({"barrier":stage,"clock":clock.at(),"observed":x})
    );
    io::stdout().flush().unwrap();
    loop {
        std::thread::park()
    }
}

fn step(
    ev: &Event,
    j: &mut Journal,
    def: &Def,
    map: [u8; 7],
    clk: &mut Clock,
    stage: &str,
) -> Check<Value> {
    let at = ev.at_micros.ok_or("missing clock")?;
    clk.advance(at);
    let q = CellStepInputV1 {
        operation_id: id(&format!("pitch-{}", ev.id)),
        scope: scope(),
        source_frontier: def.bundle_digest,
        objective_digest: d("local seven-icon observation"),
        ndu_snapshot_digest: Digest32::of_bytes(&[ev.pitch]),
        monotonic_micros: at,
        deadline_micros: at + DEADLINE,
        observation: vec![ev.pitch],
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let pre = j.snapshot(&scope()).map_err(why)?;
    let seq = pre.checkpoint.as_ref().map_or(0, |c| c.sequence());
    if seq != pre.revision || (ev.id != seq + 1 && ev.id != seq) {
        return Err("nonadjacent".into());
    }
    let op = q.operation_id.clone();
    let cost = j.pure_cost_v1(&scope(), &op).map_err(why)?;
    let replay = cost.as_ref().is_some_and(|z| z.committed);
    if replay != (ev.id == seq) {
        return Err("unaligned echo".into());
    }
    let mut calls = 0;
    if !replay && cost.as_ref().is_none_or(|c| c.min_completed == 0) {
        if j.pending_inference(&scope()).map_err(why)?.is_none() {
            j.reserve_pure_v1(q.clone(), map, clk.at()).map_err(why)?;
        }
        if stage == "reserved" {
            pause(stage, clk, json!({"calls":0}))
        }
        let attempt = j.issue_pure_v1(q.clone(), map, clk.at()).map_err(why)?;
        if stage == "before" {
            pause(stage, clk, json!({"calls":0}))
        }
        let out = attempt.evaluate().map_err(why)?;
        calls += 1;
        if stage == "after" {
            pause(
                stage,
                clk,
                json!({"calls":calls,"observed_us":out.measured_head_us()}),
            )
        }
        out.persist().map_err(why)?;
        if stage == "result" {
            pause(stage, clk, json!({"calls":calls}))
        }
    }
    // Two elapsed durations in the cost receipt round up to whole us.
    let tick = clk.at().saturating_add(3);
    clk.advance(tick);
    let r = j.commit_pure_v1(q, clk.at()).map_err(why)?;
    if stage == "commit" {
        pause(
            stage,
            clk,
            json!({"calls":calls,"after":hex(r.checkpoint_after)}),
        )
    }
    if r.authority != AuthorityPosture::DENY_ALL {
        return Err("authority".into());
    }
    let cost = j.pure_cost_v1(&scope(), &op).map_err(why)?.ok_or("cost")?;
    let saved = j.snapshot(&scope()).map_err(why)?;
    let now = saved.checkpoint.as_ref().ok_or("missing state")?;
    if now.digest() != r.checkpoint_after
        || now.sequence() != ev.id
        || saved.revision != ev.id
        || now.monotonic_micros() != at
        || !cost.committed
        || cost.min_completed != 1
    {
        return Err("invalid transition".into());
    }
    let icon = NAMES[..7]
        .iter()
        .position(|&name| name == r.selected_candidate.as_str())
        .map(|k| k + 1);
    let y = now.trace_q24().collect::<Vec<_>>();
    // On a committed reply lost across restart, recover x from the very
    // receipt that names the parent checkpoint. The external consumer still
    // joins both checkpoint identities and the previous public Q24 vector.
    let x = &r.representation.prediction_q24;
    let proposal = if ev.id == 1 {
        if *x != vec![0; 8] || r.checkpoint_before != Digest32::ZERO {
            return Err("initial".into());
        }
        Value::Null
    } else {
        if !replay {
            let prev = pre.checkpoint.as_ref().ok_or("missing prior")?;
            if prev.digest() != r.checkpoint_before || prev.trace_q24().collect::<Vec<_>>() != *x {
                return Err("boundary".into());
            }
        }
        fast(x, &y)?
    };
    let allowed = !r.deadline_exceeded && icon.is_some();
    Ok(
        json!({"id":ev.id,"calls":calls,"replay":replay,"authority":"DENY_ALL",
      "before":hex(r.checkpoint_before),"after":hex(r.checkpoint_after),
      "previous":x,"native":icon,"snapshot":status(j)?,"q38":proposal,"eligible":allowed,
      "deadline_exceeded":r.deadline_exceeded,"output":hex(r.model_output_digest),
      "issued":cost.issued,"unknown":cost.unknown_attempts,"reserved":cost.reserved_macs,
      "confirmed":cost.confirmed_macs,"inference_us":cost.known_inference_us,
      "queue_us":cost.known_wait_us,"clock":clk.at()}),
    )
}
fn run() -> Check<Value> {
    let parse = |n| {
        std::env::args()
            .nth(n)
            .ok_or("argument")?
            .parse::<u64>()
            .map_err(why)
    };
    let from = parse(1)? as usize;
    let to = parse(2)? as usize;
    let dt = parse(3)?;
    let mut clock = Clock {
        origin: Instant::now(),
        base: parse(4)?,
    };
    let stage = std::env::args().nth(5).ok_or("fault")?;
    let job: Job = serde_json::from_reader(io::stdin().lock().take(65536)).map_err(why)?;
    let pin = timeline(&job, dt)?;
    if from > to || to > job.events.len() || clock.base > 1_000_000_000_000 {
        return Err("slice".into());
    }
    if stage != "run"
        && (!matches!(
            stage.as_str(),
            "reserved" | "before" | "after" | "result" | "commit"
        ) || to != from + 1)
    {
        return Err("stage".into());
    }
    let def = base_config(&job, pin)?;
    let mut j = journal(&def)?;
    let initial = status(&j)?;
    let mut rows = Vec::new();
    let mut error = None;
    for ev in &job.events[from..to] {
        match step(
            ev,
            &mut j,
            &def,
            job.permutation.map(|x| x as u8),
            &mut clock,
            &stage,
        ) {
            Ok(r) => rows.push(r),
            Err(e) => {
                error = Some(e);
                break;
            }
        }
    }
    let pending = j.pending_inference(&scope()).map_err(why)?;
    let unresolved = pending.as_ref().map(|a| a.operation_id.as_str());
    let issued = if let Some(a) = &pending {
        j.pure_cost_v1(&scope(), &a.operation_id)
            .map_err(why)?
            .map(|z| z.issued)
    } else {
        None
    };
    Ok(
        json!({"ok":error.is_none(),"error":error,"initial":initial,"final":status(&j)?,"rows":rows,
        "pending":unresolved,"pending_grants":issued,
        "generation":job.generation,"timeline":hex(pin),"definition":hex(def.semantic_digest().map_err(why)?),
        "clock":clock.at()}),
    )
}
fn main() {
    let value = run().unwrap_or_else(|e| json!({"ok":false,"error":e}));
    println!("{value}");
    if value["ok"] != true {
        std::process::exit(2)
    }
}
