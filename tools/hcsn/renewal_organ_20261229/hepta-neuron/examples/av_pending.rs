//! Real public Cell/trace/owner APIs, local generated observations only.
//! This example has no account, external dispatch or effect authority.
#![forbid(unsafe_code)]
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};
use std::io::{self, Read};
use std::time::Instant;

type Def = CellDefinitionV1<TemporalTraceConfigV2>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, TemporalTraceConfigV2>;
type Check<T> = Result<T, String>;
const Q: i64 = 1 << 24;
const INTERVAL: u64 = 4_000_000;
const TAU: u64 = 1_500_000;
const DEADLINE: u64 = 120_000_000;
const LOG: &str = "av-cell-v1.journal";
const WIT: &str = "av-cell-v1.witness";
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
fn base_config(job: &Job) -> Check<(Def, CellHeadV1)> {
    let mut sorted = job.permutation;
    sorted.sort_unstable();
    if sorted != [1, 2, 3, 4, 5, 6, 7] {
        return Err("not_bijective".into());
    }
    let generation = Generation::new(job.generation).map_err(why)?;
    let cell = scope().cell_id;
    let enc = d("one pitch byte -> onehot Q24 plus prior 8 Q24 entries; shared slice first 7");
    // Seven action rows, one value row (sum of the one-hot), zero uncertainty.
    let mut w = vec![0_i64; 9 * 7];
    for (pitch, &icon) in job.permutation.iter().enumerate() {
        w[(icon - 1) * 7 + pitch] = Q;
        w[7 * 7 + pitch] = Q;
    }
    let bias = vec![0; 9];
    let digest = canonical_cell_head_digest_v1(&cell, generation, enc, 7, 7, &w, &bias, 0);
    let head =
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
        model_id: id("fixed-permutation"),
        model_manifest_digest,
        encoder_digest: enc,
        head_digest: digest,
        weights_digest: digest,
        tokenizer_digest: d("one byte symbol 0..6"),
        preprocessor_digest: enc,
        quantization_digest: d("Q24; trace Q61"),
        runtime_digest: Digest32::of_bytes(include_bytes!("av_pending.rs")),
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
        bundle_digest: model_manifest_digest,
        state_schema_digest: schema,
        runtime,
        native,
        candidates,
        max_input_bytes: 1,
        max_queue_age_micros: 60_000_000,
        max_resident_bytes: 65536,
    };
    def.semantic_digest().map_err(why)?;
    Ok((def, head))
}

struct Pitch;
impl CellInputEncoderV1<TemporalTraceConfigV2> for Pitch {
    fn encode(
        &self,
        q: &CellEncodingRequestV1<'_, TemporalTraceConfigV2>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let [k] = q.observation else {
            return Err(CellExecutionError::InvalidInput);
        };
        if *k >= 7 {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut x = vec![0; 7];
        x[*k as usize] = Q;
        if let Some(old) = q.checkpoint {
            x.extend(old.trace_q24());
        } else {
            x.resize(15, 0);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: q.encoder_digest,
            feature_vector_q24: x,
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}
struct ReadPitch;
impl SharedEncoderDriver for ReadPitch {
    fn encode(
        &mut self,
        q: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let f = &q.input_features_q24;
        if f.len() != 15
            || f[..7].iter().filter(|&&x| x == Q).count() != 1
            || f[..7].iter().any(|&x| x != 0 && x != Q)
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let x = f[..7].to_vec();
        Ok(SharedEncoderOutputV1 {
            request_id: q.request_id.clone(),
            generation: q.generation,
            encoder_digest: q.encoder_digest,
            input_digest: q.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&x),
            feature_vector_q24: x,
        })
    }
}
struct Local<'a> {
    def: &'a Def,
    head: CellHeadV1,
    encoder: SharedEncoderOwnerV1<ReadPitch>,
    calls: u64,
}
impl NeuronInferenceControlPort for Local<'_> {
    fn execute_feature(
        &mut self,
        q: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let r = &self.def.runtime;
        if q.expected_output_width != 8
            || q.model_id != r.model_id
            || q.generation != r.generation
            || q.encoder_digest != r.encoder_digest
            || q.head_digest != self.head.head_digest()
            || q.weights_digest != r.weights_digest
            || q.feature_vector_q24.len() != 15
        {
            return Err(NeuronModelError::Rejected);
        }
        let req = SharedEncoderRequestV1 {
            request_id: q.request_id.clone(),
            generation: q.generation,
            encoder_digest: q.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&q.feature_vector_q24),
            input_features_q24: q.feature_vector_q24.clone(),
        };
        let features = self
            .encoder
            .encode_for_cells(&req, std::slice::from_ref(&self.def.cell_id))
            .map_err(|_| NeuronModelError::Rejected)?;
        let y = self
            .head
            .evaluate(&features)
            .map_err(|_| NeuronModelError::Rejected)?;
        if y.abstain || y.uncertainty_q24 != 0 || y.value_q24 != Q {
            return Err(NeuronModelError::Rejected);
        }
        let mut drive = y.action_logits_q24.to_vec();
        drive.push(0);
        let previous = q.feature_vector_q24[7..].to_vec();
        self.calls += 1;
        // Account for this adapter's numerical buffers, not the process RSS.
        let transient = (req.input_features_q24.capacity()
            + drive.capacity()
            + previous.capacity()
            + features.feature_vector_q24().len()
            + y.action_logits_q24.len())
            * size_of::<i64>();
        let resident = transient
            + (self.head.weights_q24().len() + self.head.bias_q24().len()) * size_of::<i64>();
        build_neuron_feature_receipt_v1(
            q,
            NeuronModelRuntimeTupleV1 {
                model_id: r.model_id.clone(),
                model_manifest_digest: r.model_manifest_digest,
                weights_digest: r.weights_digest,
                tokenizer_digest: r.tokenizer_digest,
                preprocessor_digest: r.preprocessor_digest,
                quantization_digest: r.quantization_digest,
                runtime_digest: r.runtime_digest,
                device_digest: r.device_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: r.encoder_digest,
                head_digest: self.head.head_digest(),
                drive_q24: drive,
                prediction_q24: previous,
                queue_age_micros: 0,
                latency_micros: time(start).max(1),
                observed_memory_bytes: resident as u64,
                transient_allocation_bytes: transient as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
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
        if file.file_name() == CACHE && file.file_type().map_err(why)?.is_file() {
            continue;
        }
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

use serde::Serialize;
use std::io::Write;
const CACHE: &str = "pending-origin.json";

// Local serialization of exactly one successful numerical result. On read,
// rebuild the canonical wire representation from the frozen runtime and
// ORIGINAL measured observation, and require the stored native digests.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Observation {
    request: String,
    tuple: String,
    output: String,
    receipt: String,
    drive: Vec<i64>,
    prediction: Vec<i64>,
    resident: u64,
    transient: u64,
    queue: u64,
    latency: u64,
}
impl Observation {
    fn from_native(r: &NeuronFeatureReceiptV1) -> Self {
        Self {
            request: hex(r.request_digest),
            tuple: hex(r.runtime_tuple_digest),
            output: hex(r.output_digest),
            receipt: hex(r.receipt_digest),
            drive: r.drive_q24.clone(),
            prediction: r.prediction_q24.clone(),
            resident: r.observed_memory_bytes,
            transient: r.transient_allocation_bytes,
            queue: r.queue_age_micros,
            latency: r.latency_micros,
        }
    }
}
fn stop(code: i32, digest: &str) -> ! {
    println!(
        "{}",
        json!({"stop":code,"native_calls":1,"stored_receipt":digest})
    );
    let _ = io::stdout().flush();
    // Terminate only this private child process. Deliberately skip Drop.
    std::process::exit(code)
}
struct Record<'a, 'b> {
    local: &'a mut Local<'b>,
    inside: bool,
    digest: String,
}
impl NeuronInferenceControlPort for Record<'_, '_> {
    fn execute_feature(
        &mut self,
        q: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let r = self.local.execute_feature(q)?;
        if r.status != NeuronFeatureTerminalStatusV1::Succeeded
            || r.authority != AuthorityPosture::DENY_ALL
        {
            return Err(NeuronModelError::Rejected);
        }
        let obs = Observation::from_native(&r);
        let data = serde_json::to_vec(&obs).map_err(|_| NeuronModelError::Rejected)?;
        let mut f = File::create_new(CACHE).map_err(|_| NeuronModelError::Rejected)?;
        f.write_all(&data)
            .and_then(|_| f.sync_all())
            .map_err(|_| NeuronModelError::Rejected)?;
        self.digest = obs.receipt;
        if self.inside {
            stop(74, &self.digest)
        }
        Ok(r)
    }
}
struct OnlyRead<'a> {
    def: &'a Def,
    reads: u64,
    missing: bool,
    matched: Option<String>,
}
impl CellInferenceReadbackPortV1 for OnlyRead<'_> {
    fn read_feature(
        &mut self,
        q: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        if self.missing {
            return Ok(None);
        }
        let data = std::fs::read(CACHE).map_err(|_| NeuronModelError::Rejected)?;
        let obs: Observation =
            serde_json::from_slice(&data).map_err(|_| NeuronModelError::Rejected)?;
        let r = &self.def.runtime;
        let actual = build_neuron_feature_receipt_v1(
            q,
            NeuronModelRuntimeTupleV1 {
                model_id: r.model_id.clone(),
                model_manifest_digest: r.model_manifest_digest,
                weights_digest: r.weights_digest,
                tokenizer_digest: r.tokenizer_digest,
                preprocessor_digest: r.preprocessor_digest,
                quantization_digest: r.quantization_digest,
                runtime_digest: r.runtime_digest,
                device_digest: r.device_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: r.encoder_digest,
                head_digest: r.head_digest,
                drive_q24: obs.drive,
                prediction_q24: obs.prediction,
                queue_age_micros: obs.queue,
                latency_micros: obs.latency,
                observed_memory_bytes: obs.resident,
                transient_allocation_bytes: obs.transient,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)?;
        if actual.authority != AuthorityPosture::DENY_ALL
            || hex(actual.request_digest) != obs.request
            || hex(actual.runtime_tuple_digest) != obs.tuple
            || hex(actual.output_digest) != obs.output
            || hex(actual.receipt_digest) != obs.receipt
        {
            return Err(NeuronModelError::Rejected);
        }
        self.matched = Some(obs.receipt);
        Ok(Some(actual))
    }
}

fn go() -> Check<Value> {
    let command = std::env::args().nth(1).ok_or("mode")?;
    if !matches!(
        command.as_str(),
        "exit_in_port" | "exit_after_infer" | "missing" | "recover" | "late" | "replay" | "status"
    ) {
        return Err("invalid mode".into());
    }
    let job: Job = serde_json::from_reader(io::stdin().lock().take(4096)).map_err(why)?;
    let [event] = job.events.as_slice() else {
        return Err("one event required".into());
    };
    if event.id != 1 || event.at_micros.is_some() {
        return Err("single fixture id=1, fixed clock".into());
    }
    let (def, head) = base_config(&job)?;
    let mut j = journal(&def)?;
    let input = CellStepInputV1 {
        operation_id: id("pitch-1"),
        scope: scope(),
        source_frontier: def.bundle_digest,
        objective_digest: d("local seven-icon observation"),
        ndu_snapshot_digest: Digest32::of_bytes(&[event.pitch]),
        monotonic_micros: INTERVAL,
        deadline_micros: INTERVAL + DEADLINE,
        observation: vec![event.pitch],
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let pending = j.pending_inference(&scope()).map_err(why)?;
    let queue = pending.as_ref().and_then(|p| p.host_queue_age_micros);
    if command == "status" {
        return Ok(json!({"pending":pending.is_some(),"queue":queue,"state":status(&j)?}));
    }
    let start = Instant::now();
    let now = || INTERVAL.saturating_add(time(start));
    if command.starts_with("exit_") {
        if pending.is_some() || std::path::Path::new(CACHE).exists() {
            return Err("already staged".into());
        }
        let p = prepare_cell_step(&def, &j, &Pitch, input, now()).map_err(why)?;
        let enc = SharedEncoderOwnerV1::new(
            def.runtime.encoder_digest,
            def.runtime.generation,
            ReadPitch,
        )
        .map_err(why)?;
        let mut local = Local {
            def: &def,
            head,
            encoder: enc,
            calls: 0,
        };
        let mut capture = Record {
            local: &mut local,
            inside: command == "exit_in_port",
            digest: String::new(),
        };
        let _uncommitted = infer_cell_with_clock(p, &mut j, &mut capture, now).map_err(why)?;
        stop(73, &capture.digest)
    }
    if command == "replay" {
        return match enter_cell_step(&def, &j, &Pitch, input, INTERVAL + DEADLINE + 2)
            .map_err(why)?
        {
            CellStepEntryV1::Replayed(r) => Ok(json!({"replayed":true,"native_calls":0,
                "candidate":r.selected_candidate.as_str(),"after":hex(r.checkpoint_after),
                "deny_all":r.authority==AuthorityPosture::DENY_ALL})),
            CellStepEntryV1::Ready(_) => Err("no committed operation".into()),
        };
    }
    let at = INTERVAL
        + if command == "late" {
            DEADLINE + 1
        } else {
            DEADLINE / 2
        };
    let mut port = OnlyRead {
        def: &def,
        reads: 0,
        missing: command == "missing",
        matched: None,
    };
    let result = recover_cell_inference(&def, &j, &Pitch, input, &mut port, at);
    match result {
        Err(e) => Ok(json!({"held":why(e),"reads":port.reads,"native_calls":0,
             "pending":j.pending_inference(&scope()).map_err(why)?.is_some(),"state":status(&j)?})),
        Ok(inferred) => {
            let decided = decide_cell(inferred, at + 1).map_err(why)?;
            let r = commit_cell_step(&mut j, decided, at + 2).map_err(why)?;
            Ok(
                json!({"reads":port.reads,"native_calls":0,"matched":port.matched,
                "candidate":r.selected_candidate.as_str(),"after":hex(r.checkpoint_after),
                "deny_all":r.authority==AuthorityPosture::DENY_ALL,"deadline_exceeded":r.deadline_exceeded,
                "recorded_queue":queue,"committed_queue":r.cost.queue_age_micros,
                "pending":j.pending_inference(&scope()).map_err(why)?.is_some(),"state":status(&j)?}),
            )
        }
    }
}
fn main() {
    match go() {
        Ok(y) => println!("{y}"),
        Err(e) => {
            println!("{}", json!({"error":e}));
            std::process::exit(2)
        }
    }
}
