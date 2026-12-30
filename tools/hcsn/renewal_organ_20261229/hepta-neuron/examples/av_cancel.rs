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
        runtime_digest: Digest32::of_bytes(include_bytes!("av_cancel.rs")),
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

use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
struct Cancelled<'a> {
    def: &'a Def,
    issued: u64,
    reads: u64,
}
impl Cancelled<'_> {
    fn receipt(
        &self,
        q: &NeuronFeatureRequestV1,
        resident: u64,
        latency: u64,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let r = &self.def.runtime;
        let c = build_neuron_feature_receipt_v1(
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
                drive_q24: Vec::new(),
                prediction_q24: Vec::new(),
                queue_age_micros: 0,
                latency_micros: latency,
                observed_memory_bytes: resident,
                transient_allocation_bytes: 0,
                status: NeuronFeatureTerminalStatusV1::Cancelled,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)?;
        verify_neuron_feature_receipt_v1(q, &c).map_err(|_| NeuronModelError::Rejected)?;
        if c.status != NeuronFeatureTerminalStatusV1::Cancelled
            || c.authority != AuthorityPosture::DENY_ALL
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(c)
    }
}
impl NeuronInferenceControlPort for Cancelled<'_> {
    fn execute_feature(
        &mut self,
        q: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        // Explicit local cancellation at the control boundary. There is no
        // numerical backend in this adapter. No numerical outputs are produced.
        let start = Instant::now();
        self.issued += 1;
        let resident = std::mem::size_of_val(q.feature_vector_q24.as_slice()) as u64;
        // No waiting or new numerical buffers. Use actual elapsed microseconds
        // (zero is possible for a sub-microsecond cancellation).
        let receipt = self.receipt(q, resident, time(start))?;
        let obs = Observation::from_native(&receipt);
        let bytes = serde_json::to_vec(&obs).map_err(|_| NeuronModelError::Rejected)?;
        let mut f = File::create_new(CACHE).map_err(|_| NeuronModelError::Rejected)?;
        f.write_all(&bytes)
            .and_then(|_| f.sync_all())
            .map_err(|_| NeuronModelError::Rejected)?;
        Ok(receipt)
    }
}
impl CellInferenceReadbackPortV1 for Cancelled<'_> {
    fn read_feature(
        &mut self,
        q: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        let bytes = std::fs::read(CACHE).map_err(|_| NeuronModelError::Rejected)?;
        let obs: Observation =
            serde_json::from_slice(&bytes).map_err(|_| NeuronModelError::Rejected)?;
        let c = self.receipt(q, obs.resident, obs.latency)?;
        let canonical = serde_json::to_vec(&Observation::from_native(&c))
            .map_err(|_| NeuronModelError::Rejected)?;
        if canonical != bytes {
            return Err(NeuronModelError::Rejected);
        }
        Ok(Some(c))
    }
}
fn go() -> Check<Value> {
    let cmd = std::env::args().nth(1).ok_or("mode")?;
    let job: Job = serde_json::from_reader(io::stdin().lock().take(4096)).map_err(why)?;
    let [event] = job.events.as_slice() else {
        return Err("single event expected".into());
    };
    if event.id != 1 || event.at_micros.is_some() {
        return Err("id 1, default clock only".into());
    }
    let (def, _head) = base_config(&job)?;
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
    let before = j.pending_inference(&scope()).map_err(why)?;
    let mut port = Cancelled {
        def: &def,
        issued: 0,
        reads: 0,
    };
    let start = Instant::now();
    let now = || INTERVAL + time(start);
    let outcome = match cmd.as_str() {
        "before" => {
            if before.is_some() {
                return Err("already pending".into());
            }
            match enter_cell_step(&def, &j, &Pitch, input, now()).map_err(why)? {
                CellStepEntryV1::Ready(_) => "stopped_before_admission".into(),
                CellStepEntryV1::Replayed(_) => return Err("already committed".into()),
            }
        }
        "cancel" => {
            if before.is_some() || std::path::Path::new(CACHE).exists() {
                return Err("already staged".into());
            }
            let p = prepare_cell_step(&def, &j, &Pitch, input, now()).map_err(why)?;
            match infer_cell_with_clock(p, &mut j, &mut port, now) {
                Err(e) => why(e),
                Ok(_) => return Err("unexpected model output".into()),
            }
        }
        "recover" | "late" => {
            let t = if cmd == "late" {
                INTERVAL + DEADLINE + 1
            } else {
                INTERVAL + DEADLINE / 2
            };
            match recover_cell_inference(&def, &j, &Pitch, input, &mut port, t) {
                Err(e) => why(e),
                Ok(_) => return Err("unexpected terminal success".into()),
            }
        }
        "reconcile" => {
            let p = before.as_ref().ok_or("missing pending")?;
            match j.reconcile(&scope(), &p.operation_id, p.model_request.input_digest) {
                Ok(None) => "no_committed_receipt".into(),
                Err(e) => why(e),
                Ok(Some(_)) => return Err("unexpected committed receipt".into()),
            }
        }
        _ => return Err("unknown mode".into()),
    };
    let after = j.pending_inference(&scope()).map_err(why)?;
    Ok(
        json!({"before":before.is_some(),"pending":after.is_some(),"state":status(&j)?,
        "queue_recorded":after.as_ref().is_some_and(|p|p.host_queue_age_micros.is_some()),
        "outcome":outcome,"control_cancellations":port.issued,"reads":port.reads,
        "numerical_calls":0}),
    )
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
