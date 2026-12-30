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
type Check<T> = Result<T, String>;
const Q: i64 = 1 << 24;
const FIRST: u64 = 4_000_000;
const TAU: u64 = 1_500_000;
const DEADLINE: u64 = 2_000_000;
const LOG: &str = "av-lease-v2.journal";
const WIT: &str = "av-lease-v2.witness";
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

fn request(ev: &Event, def: &Def) -> Check<CellStepInputV1> {
    let at = ev.at_micros.ok_or("time")?;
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
    Ok(q)
}
fn run() -> Check<Value> {
    let parse = |i| {
        std::env::args()
            .nth(i)
            .ok_or("argument")?
            .parse::<u64>()
            .map_err(why)
    };
    let n = parse(1)? as usize;
    let dt = parse(2)?;
    let base = parse(3)?;
    let clk = Clock {
        base,
        origin: Instant::now(),
    };
    let arg = std::env::args().nth(4).ok_or("mode")?;
    let retry = arg.starts_with("retry_");
    let mode = arg.strip_prefix("retry_").unwrap_or(&arg);
    if !matches!(
        mode,
        "run" | "audit" | "grant" | "mid" | "computed" | "published" | "locked_audit" | "verified"
    ) {
        return Err("mode".into());
    }
    let job: Job = serde_json::from_reader(io::stdin().lock().take(65536)).map_err(why)?;
    let pin = timeline(&job, dt)?;
    let def = base_config(&job, pin)?;
    let requests = job
        .events
        .iter()
        .map(|q| request(q, &def))
        .collect::<Check<Vec<_>>>()?;
    let (log, wit) = isolated_files()?;
    let witness = FileAnchorWitnessStore::open(
        wit,
        JournalScope {
            scope_digest: scope().digest(),
            objective_digest: def.bundle_digest,
        },
        def.runtime.generation,
        CAP,
    )
    .map_err(why)?;
    let spec = CellJournalPartitionV1 {
        scope: scope(),
        definition: def.clone(),
        source_frontier: def.bundle_digest,
        writer_epoch: 1,
    };
    let mut group = NumericalLeaseV2::open(
        log,
        witness,
        spec,
        requests,
        job.permutation.map(|x| x as u8),
    )
    .map_err(why)?;
    let loaded = clk.at();
    let start = group.completed().len();
    let mut granted = None;
    let mut done = None;
    let mut published = None;
    let mut problem = None;
    if mode != "audit" && mode != "locked_audit" {
        let mut advance = || -> Result<(), CellExecutionError> {
            if retry {
                let anchor = group.root().ok_or(CellExecutionError::InferencePending)?;
                if std::env::args().nth(5).as_deref()
                    != Some(&format!(
                        "{}-{}",
                        anchor.sequence,
                        hex(anchor.checkpoint_digest)
                    ))
                {
                    return Err(CellExecutionError::OperationConflict);
                }
                group.reissue(anchor, n, clk.at())?;
            } else {
                group.authorize(n, clk.at())?;
            }
            granted = Some(clk.at());
            let mark = |g: &NumericalLeaseV2| -> ! {
                pause(
                    mode,
                    &clk,
                    json!({"calls":g.evaluations(),"key":g.root().map(|a|format!("{}-{}",a.sequence,hex(a.checkpoint_digest))),
                       "outstanding":g.outstanding(),"slots":g.reserved_slots(),"permits":g.outstanding_permits()}),
                )
            };
            if mode == "grant" {
                mark(&group)
            }
            for i in 0..n {
                group.compute(clk.base, clk.origin)?;
                if mode == "mid" && i + 1 == n.div_ceil(2) {
                    mark(&group)
                }
            }
            done = Some(clk.at());
            if mode == "computed" {
                mark(&group)
            }
            group.publish()?;
            published = Some(clk.at());
            if mode == "published" {
                mark(&group)
            }
            Ok(())
        };
        problem = advance().err().map(why);
    }
    let before_check = clk.at();
    let locked = mode != "audit";
    if locked {
        group.verify_locked().map_err(why)?
    }
    let after_check = clk.at();
    if mode == "verified" && problem.is_none() {
        pause(
            mode,
            &clk,
            json!({"calls":group.evaluations(),"verified":true}),
        )
    }
    let mut rows = Vec::new();
    for (i, saved) in group.completed().iter().enumerate() {
        let r = &saved.receipt;
        let y = &saved.trace_q24;
        if r.authority != AuthorityPosture::DENY_ALL {
            return Err("authority".into());
        }
        let icon = NAMES[..7]
            .iter()
            .position(|&name| name == r.selected_candidate.as_str())
            .map(|i| i + 1);
        let fast_icon = if i == 0 {
            y.iter().position(|&v| v == Q).map(|k| k + 1)
        } else {
            fast(&r.representation.prediction_q24, y)?["icon"]
                .as_u64()
                .map(|v| v as usize)
        };
        rows.push(
            json!({"id":i+1,"before":hex(r.checkpoint_before),"after":hex(r.checkpoint_after),
            "trace_q61":saved.trace_q61,"trace_q24":y,"native":icon,"proposal":fast_icon,
            "deadline_exceeded":r.deadline_exceeded,"queue_us":r.cost.queue_age_micros,
            "head_us":r.cost.model_latency_micros}),
        );
    }
    let end = clk.at();
    let on_time = published.is_some()
        && problem.is_none()
        && n > 0
        && group.completed().len() == start + n
        && (start..start + n).all(|k| {
            end < job.events[k].at_micros.unwrap_or(0) + DEADLINE
                && !group.completed()[k].receipt.deadline_exceeded
                && rows[k]["native"].is_number()
        });
    Ok(
        json!({"ok":problem.is_none(),"error":problem,"calls":group.evaluations(),
        "initial":start,"committed":group.completed().len(),"pending":group.outstanding(),
        "anchor_sequence":group.root().map(|a|a.sequence),"root":group.root().map(|a|hex(a.checkpoint_digest)),
        "loaded":loaded,"granted":granted,"computed":done,"published":published,"clock":end,
        "new_on_time":on_time,"locked_check":locked,"check_start":before_check,"check_end":after_check,
        "charged_slots":group.reserved_slots(),"permits":group.outstanding_permits(),
        "first_grant":group.original_grant_at(),"last_grant":group.last_granted_at(),"rows":rows,"service_actions":0,
        "definition":hex(def.semantic_digest().map_err(why)?)}),
    )
}
fn main() {
    let value = run().unwrap_or_else(|e| json!({"ok":false,"error":e}));
    println!("{value}");
    if value["ok"] != true {
        std::process::exit(2)
    }
}
