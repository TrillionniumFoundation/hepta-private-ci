//! Real public Cell/trace/owner APIs, local generated observations only.
//! This example has no account, external dispatch or effect authority.
#![forbid(unsafe_code)]

use codex_hepta_infer_core::durable_control::{
    Assignment, DurableInferenceControl as Control, InferenceRequest, RequestState as State,
    Reservation, TerminalObservation,
};
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1 as Observation, NeuronFeatureReceiptV1 as Receipt,
    NeuronFeatureRequestV1 as Request, NeuronFeatureTerminalStatusV1 as Status,
    NeuronModelRuntimeTupleV1 as Runtime, build_neuron_feature_receipt_v1 as build,
    neuron_feature_request_digest_v1 as digest, verify_neuron_feature_receipt_v1 as verify,
};
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};
use std::io::{self, Read, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::time::Instant;

type Def = CellDefinitionV1<TemporalTraceConfigV2>;
type Check<T> = Result<T, String>;
const Q: i64 = 1 << 24;
const TAU: u64 = 1_500_000;
const DEADLINE: u64 = 2_000_000;
const NAMES: [&str; 8] = [
    "play", "pause", "stop", "plus", "minus", "previous", "next", "abstain",
];
const CAP: usize = 4096;

const UNIT: u64 = 63;
#[derive(Clone, Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct Job {
    generation: u64,
    permutation: [usize; 7],
    subject: u8,
    object: u8,
    task: u8,
    pitch: u8,
    arm: String,
    at: u64,
    max_attempts: u8,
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

struct Clock {
    base: u64,
    origin: Instant,
}
impl Clock {
    fn at(&self) -> u64 {
        self.base.saturating_add(time(self.origin))
    }
}
fn pause(phase: &str, x: Value) -> ! {
    println!("{}", json!({"barrier":phase,"observed":x}));
    io::stdout().flush().unwrap();
    loop {
        std::thread::park()
    }
}
fn require(yes: bool, label: &str) -> Check<()> {
    if yes { Ok(()) } else { Err(label.to_string()) }
}
thread_local! {
 static STAGED:std::cell::RefCell<std::collections::BTreeMap<String,File>>=std::cell::RefCell::new(std::collections::BTreeMap::new());
}
fn private_file(s: &str, create: bool) -> Check<File> {
    if create {
        if let Some(f) = STAGED.with(|m| m.borrow_mut().remove(s)) {
            return Ok(f);
        }
    }
    OpenOptions::new()
        .read(true)
        .write(true)
        .mode(0o600)
        .create_new(create)
        .truncate(false)
        .open(s)
        .map_err(why)
}
fn bound(j: &Job) -> CellScopeV1 {
    let mut s = scope();
    s.agent_id = id(&format!("subject-{}", j.subject));
    s.run_id = id(&format!(
        "{}-g{}-o{}-t{}",
        j.arm, j.generation, j.object, j.task
    ));
    s.principal_digest = d(&format!("fixture-only-{}-{}", j.subject, j.object));
    s
}
fn subject(j: &Job) -> StableId {
    id(&format!("synthetic-s{}-o{}", j.subject, j.object))
}
fn scope_neuron(j: &Job) -> JournalScope {
    let s = subject(j);
    let raw = s.as_str().as_bytes();
    let mut b = b"hepta.neuron.subject-scope.v1".to_vec();
    b.extend((raw.len() as u32).to_be_bytes());
    b.extend(raw);
    JournalScope {
        scope_digest: Digest32::of_bytes(&b),
        objective_digest: pin(j),
    }
}
fn pin(j: &Job) -> Digest32 {
    Digest32::of_bytes(&serde_json::to_vec(j).unwrap())
}
fn defn(j: &Job) -> Check<Def> {
    require(
        (1..=128).contains(&j.generation)
            && j.at > 0
            && j.at < u64::MAX - DEADLINE
            && j.pitch <= 6
            && j.subject > 0
            && j.object > 0
            && j.task > 0
            && matches!(j.arm.as_str(), "cell" | "neuron")
            && (1..=3).contains(&j.max_attempts),
        "invalid_job",
    )?;
    base_config(j, pin(j))
}
fn input(j: &Job, def: &Def) -> CellStepInputV1 {
    CellStepInputV1 {
        operation_id: id(&format!("event-{}", j.task)),
        scope: bound(j),
        source_frontier: def.bundle_digest,
        objective_digest: pin(j),
        ndu_snapshot_digest: Digest32::of_bytes(&[j.pitch]),
        monotonic_micros: j.at,
        deadline_micros: j.at + DEADLINE,
        observation: vec![j.pitch],
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    }
}
fn tick(j: &Job) -> NeuronTickInputV1 {
    let mut f = vec![0; 15];
    f[j.pitch as usize] = Q;
    NeuronTickInputV1 {
        tick_id: id(&format!("neuron-{}", hex(pin(j)))),
        subject_id: subject(j),
        logical_sequence: 1,
        monotonic_time_micros: j.at,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&f),
        feature_vector_q24: f,
        objective_digest: pin(j),
        ndu_snapshot_digest: Digest32::of_bytes(&[j.pitch]),
        body_generation: Some(j.generation),
        modulator_digest: None,
    }
}
type Mirror = CellPartitionOwnerV1<TemporalTraceConfigV2>;
fn mirror(j: &Job, d: &Def) -> Check<Mirror> {
    let mut m = Mirror::new(1, 32).map_err(why)?;
    m.admit(bound(j), d, d.bundle_digest, 1).map_err(why)?;
    Ok(m)
}
fn request(j: &Job, d: &Def) -> Check<Request> {
    if j.arm == "cell" {
        Ok(
            prepare_cell_step(d, &mirror(j, d)?, &Pitch, input(j, d), j.at)
                .map_err(why)?
                .preview_inference_request(),
        )
    } else {
        let t = tick(j);
        let r = &d.runtime;
        Ok(Request {
            request_id: t.tick_id.clone(),
            generation: r.generation,
            model_id: r.model_id.clone(),
            encoder_digest: r.encoder_digest,
            head_digest: r.head_digest,
            weights_digest: r.weights_digest,
            input_digest: t.semantic_digest().map_err(why)?,
            feature_vector_q24: t.feature_vector_q24,
            expected_output_width: 8,
        })
    }
}
fn tuple(d: &Def) -> Runtime {
    let r = &d.runtime;
    Runtime {
        model_id: r.model_id.clone(),
        model_manifest_digest: r.model_manifest_digest,
        weights_digest: r.weights_digest,
        tokenizer_digest: r.tokenizer_digest,
        preprocessor_digest: r.preprocessor_digest,
        quantization_digest: r.quantization_digest,
        runtime_digest: r.runtime_digest,
        device_digest: r.device_digest,
    }
}
fn cell_lease(j: &Job, d: &Def, create: bool) -> Check<NumericalLeaseV2> {
    let p = format!("g{}-cell", j.generation);
    let log = private_file(&format!("{p}.journal"), create)?;
    let wit = private_file(&format!("{p}.witness"), create)?;
    if !create {
        require(log.metadata().map_err(why)?.len() > 0, "never_initialized")?;
    }
    let witness = FileAnchorWitnessStore::open(
        wit,
        JournalScope {
            scope_digest: bound(j).digest(),
            objective_digest: d.bundle_digest,
        },
        d.runtime.generation,
        CAP,
    )
    .map_err(why)?;
    let spec = CellJournalPartitionV1 {
        scope: bound(j),
        definition: d.clone(),
        source_frontier: d.bundle_digest,
        writer_epoch: 1,
    };
    NumericalLeaseV2::open(
        log,
        witness,
        spec,
        vec![input(j, d)],
        j.permutation.map(|x| x as u8),
    )
    .map_err(why)
}
fn neuron(j: &Job, d: &Def, create: bool) -> Check<NeuronRuntime<FileAnchorWitnessStore>> {
    let p = format!("g{}-neuron", j.generation);
    let log = private_file(&format!("{p}.journal"), create)?;
    let bind = private_file(&format!("{p}.binding"), create)?;
    let wit = private_file(&format!("{p}.witness"), create)?;
    let sc = scope_neuron(j);
    let witness = FileAnchorWitnessStore::open(wit, sc, d.runtime.generation, CAP).map_err(why)?;
    let mut r = d.runtime.clone();
    let s = SparseConfig {
        model_digest: r.head_digest,
        normalization_digest: r.normalization_digest,
        generation: r.generation,
        width: 8,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    r.native_config_digest = s.digest().map_err(why)?;
    let b = NeuronRuntimeBindingV2::new(s, r).map_err(why)?;
    if create {
        NeuronRuntime::bootstrap_bound_v2(log, bind, sc, 16, b, witness).map_err(why)
    } else {
        let a = witness.current().map_err(why)?.ok_or("no_neuron_anchor")?;
        NeuronRuntime::recover_bound_v2(log, bind, sc, 16, b, a, witness).map_err(why)
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    generation: u64,
    permutation: [usize; 7],
    subject: u8,
    object: u8,
    task: u8,
    arm: String,
    max_attempts: u8,
}
impl Plan {
    fn bind(&self, pitch: u8, at: u64) -> Job {
        Job {
            generation: self.generation,
            permutation: self.permutation,
            subject: self.subject,
            object: self.object,
            task: self.task,
            pitch,
            arm: self.arm.clone(),
            at,
            max_attempts: self.max_attempts,
        }
    }
    fn prepare(&self) -> Check<Def> {
        let placeholder = self.bind(0, 1);
        let d = defn(&placeholder)?;
        // Empty descriptors only. No event, authorization, checkpoint or grant exists.
        let mut names = vec!["cell.journal", "cell.witness"];
        if self.arm == "neuron" {
            names.extend(["neuron.journal", "neuron.binding", "neuron.witness"]);
        }
        for endpoint in names {
            let path = format!("g{}-{endpoint}", self.generation);
            let f = private_file(&path, true)?;
            STAGED.with(|m| m.borrow_mut().insert(path, f));
        }
        File::open(".").and_then(|f| f.sync_all()).map_err(why)?;
        Ok(d)
    }
    fn freeze(&self, pitch: u8, at: u64, mut d: Def) -> Check<(Job, Def)> {
        require(
            pitch <= 6 && at > 0 && at < u64::MAX - DEADLINE,
            "invalid_event",
        )?;
        let j = self.bind(pitch, at);
        // Only this field in base_config depends on the source event.
        d.bundle_digest = Digest32::of_bytes(
            &[
                d.runtime.model_manifest_digest.as_array().as_slice(),
                pin(&j).as_array().as_slice(),
            ]
            .concat(),
        );
        d.semantic_digest().map_err(why)?;
        Ok((j, d))
    }
}
fn private_dir(empty: bool) -> Check<()> {
    let cwd = std::env::current_dir().map_err(why)?;
    let temp = std::env::temp_dir().canonicalize().map_err(why)?;
    require(
        cwd.parent() == Some(&temp)
            && cwd
                .file_name()
                .is_some_and(|v| v.to_string_lossy().starts_with("av-owner-")),
        "private_directory_only",
    )?;
    for entry in std::fs::read_dir(".").map_err(why)? {
        require(!empty, "fresh_only")?;
        let f = entry.map_err(why)?;
        let name = f.file_name();
        let s = name.to_str().ok_or("invalid_name")?;
        require(
            f.file_type().map_err(why)?.is_file()
                && (matches!(s, "policy" | "control")
                    || s.starts_with('g')
                        && [
                            "cell.journal",
                            "cell.witness",
                            "neuron.binding",
                            "neuron.journal",
                            "neuron.witness",
                        ]
                        .iter()
                        .any(|v| s.ends_with(v))),
            "unexpected_file",
        )?;
    }
    Ok(())
}

// This is a private offline fixture policy log under the same writer lock as
// inference.control. It never installs a running service or supplies FinalUse.
#[derive(Serialize, Deserialize)]
enum Policy {
    Install(Job),
    Revoke(u64),
}
#[derive(Default)]
struct Book {
    log: Vec<Job>,
    revoked: bool,
}
impl Book {
    fn apply(&mut self, evt: Policy) -> Check<()> {
        match evt {
            Policy::Install(j) => {
                require(
                    self.log
                        .last()
                        .is_none_or(|old| old.generation < j.generation),
                    "generation_fence",
                )?;
                defn(&j)?;
                self.log.push(j);
                self.revoked = false
            }
            Policy::Revoke(g) => {
                require(
                    !self.revoked && self.log.last().is_some_and(|j| j.generation == g),
                    "revoke_fence",
                )?;
                self.revoked = true;
            }
        }
        Ok(())
    }
    fn read() -> Check<Self> {
        let mut b = Self::default();
        if !std::path::Path::new("policy").exists() {
            return Ok(b);
        }
        let data = std::fs::read_to_string("policy").map_err(why)?;
        require(!data.is_empty() && data.ends_with('\n'), "torn_policy")?;
        for line in data.lines() {
            b.apply(serde_json::from_str(line).map_err(why)?)?
        }
        Ok(b)
    }
    fn add(&mut self, event: Policy) -> Check<()> {
        let mut data = serde_json::to_vec(&event).map_err(why)?;
        data.push(b'\n');
        self.apply(event)?;
        let mut f = OpenOptions::new()
            .create(true)
            .append(true)
            .mode(0o600)
            .open("policy")
            .map_err(why)?;
        f.write_all(&data).map_err(why)?;
        f.sync_all().map_err(why)?;
        File::open(".").and_then(|f| f.sync_all()).map_err(why)
    }
    fn active(&self, j: &Job) -> bool {
        !self.revoked && self.log.last() == Some(j)
    }
    fn held(&self, c: &Control, j: &Job) -> Check<()> {
        for old in &self.log {
            if old == j {
                continue;
            }
            let q = request(old, &defn(old)?)?;
            if let Some(row) = c.get(q.request_id.as_str()) {
                if row.state == State::Indeterminate {
                    require(!self.active(old), "active_indeterminate")?;
                    let d = defn(old)?;
                    let mut g = cell_lease(old, &d, false)?;
                    g.verify_locked().map_err(why)?;
                    closed(c, old, &d, &q, &g)?;
                } else {
                    require(
                        matches!(
                            row.state,
                            State::Completed | State::Cancelled | State::Failed
                        ),
                        "previous_request_held",
                    )?;
                }
            }
        }
        Ok(())
    }
}
fn source(j: &Job, d: &Def, q: &Request) -> Check<InferenceRequest> {
    Ok(InferenceRequest {
        request_id: q.request_id.as_str().to_owned(),
        principal_id: subject(j).as_str().to_owned(),
        model_digest: d.runtime.model_manifest_digest.to_string(),
        payload_digest: digest(q).map_err(why)?.to_string(),
        maximum_tokens: 1,
        deadline_ms: (j.at + DEADLINE) / 1000,
        semantic_digest: pin(j).to_string(),
    })
}
fn quota(j: &Job) -> Reservation {
    Reservation {
        reservation_id: format!("quota-{}", j.generation),
        quota_units: UNIT * u64::from(j.max_attempts),
        maximum_tokens: 1,
        authority_epoch: j.generation,
        valid_until_ms: (j.at + DEADLINE) / 1000,
    }
}
fn worker(j: &Job) -> Assignment {
    Assignment {
        worker_id: "private-numerical-only".into(),
        worker_generation: j.generation,
        assignment_digest: pin(j).to_string(),
    }
}
fn exact(c: &Control, j: &Job, d: &Def, q: &Request) -> Check<State> {
    let rec = c.get(q.request_id.as_str()).ok_or("request_absent")?;
    require(
        rec.request == source(j, d, q)?
            && rec.reservation.as_ref() == Some(&quota(j))
            && rec.assignment.as_ref() == Some(&worker(j)),
        "wrong_identity",
    )?;
    let f = c
        .neuron_feature_record(q)
        .map_err(why)?
        .ok_or("unconfirmed_dispatch")?;
    require(f.request == *q && f.runtime == tuple(d), "wrong_runtime")?;
    Ok(rec.state)
}
fn current(j: &Job, clock: &Clock, for_forward: bool) -> Check<()> {
    let now = clock.at();
    require(now >= j.at, "early")?;
    require(now / 1000 < (j.at + DEADLINE) / 1000, "expired")?;
    require(!for_forward || now - j.at <= 1_000_000, "queue_expired")
}
fn key(g: &NumericalLeaseV2) -> Option<String> {
    g.root()
        .map(|a| format!("{}-{}", a.sequence, hex(a.checkpoint_digest)))
}
fn observed(j: &Job, q: &Request, g: &NumericalLeaseV2) -> Check<Observation> {
    let [saved] = g.completed() else {
        return Err("no_committed_row".into());
    };
    let r = &saved.receipt;
    require(
        !r.deadline_exceeded
            && r.authority == AuthorityPosture::DENY_ALL
            && r.cost.queue_age_micros <= 1_000_000
            && r.cost.model_latency_micros <= 1_000_000
            && r.cost.resident_bytes <= 65536
            && r.cost.transient_allocation_bytes <= 65536
            && r.cost.checkpoint_bytes <= 8192,
        "invalid_actual_cost_or_authority",
    )?;
    let mut y = vec![0; 8];
    y[j.permutation[j.pitch as usize] - 1] = Q;
    require(
        r.representation.drive_q24 == y && r.representation.prediction_q24 == vec![0; 8],
        "head_output_mismatch",
    )?;
    Ok(Observation {
        encoder_digest: q.encoder_digest,
        head_digest: q.head_digest,
        drive_q24: r.representation.drive_q24.clone(),
        prediction_q24: r.representation.prediction_q24.clone(),
        observed_memory_bytes: r.cost.resident_bytes,
        transient_allocation_bytes: r.cost.transient_allocation_bytes,
        queue_age_micros: r.cost.queue_age_micros,
        latency_micros: r.cost.model_latency_micros,
        status: Status::Succeeded,
    })
}
fn evidence(c: &Control, j: &Job, d: &Def, q: &Request, g: &NumericalLeaseV2) -> Check<Receipt> {
    exact(c, j, d, q)?;
    let r = c
        .neuron_feature_record(q)
        .map_err(why)?
        .and_then(|f| f.receipt.as_ref())
        .ok_or("typed_terminal_absent")?;
    verify(q, r).map_err(why)?;
    require(
        r.authority == AuthorityPosture::DENY_ALL
            && *r == build(q, tuple(d), observed(j, q, g)?).map_err(why)?,
        "readback_mismatch",
    )?;
    Ok(r.clone())
}
fn charge(j: &Job, g: &NumericalLeaseV2) -> Check<u64> {
    let units = g.reserved_slots() as u64 * UNIT;
    require(units > 0 && units <= quota(j).quota_units, "quota_exceeded")?;
    Ok(units)
}
fn settle(
    c: &mut Control,
    j: &Job,
    d: &Def,
    q: &Request,
    g: &NumericalLeaseV2,
    mode: &str,
) -> Check<Receipt> {
    let r = evidence(c, j, d, q, g)?;
    let id = q.request_id.as_str();
    let rec = c.get(id).ok_or("absent")?;
    let use_units = charge(j, g)?;
    let mut t = TerminalObservation {
        request_id: id.into(),
        reservation_id: quota(j).reservation_id,
        worker_id: worker(j).worker_id,
        worker_generation: j.generation,
        model_digest: rec.request.model_digest.clone(),
        payload_digest: rec.request.payload_digest.clone(),
        terminal_observed: true,
        terminal_status: Some(State::Completed),
        output_digest: Some(r.output_digest.to_string()),
        consumed_tokens: 0,
        usage_units: use_units,
    };
    // Negative controls exercise the real generic owner only in held test cases.
    if mode == "wrong_generation" {
        t.worker_generation += 1;
    }
    if mode == "over_tokens" {
        t.consumed_tokens = 2;
    }
    let done = c
        .settle(id, rec.revision, r.receipt_digest.to_string(), t)
        .map_err(why)?;
    let row = c.get(id).ok_or("absent")?;
    require(
        done.state == State::Completed
            && row.usage_units == use_units
            && row.terminal_observation_digest == Some(r.receipt_digest.to_string()),
        "bad_settlement",
    )?;
    Ok(r)
}
struct Port<'a> {
    c: &'a mut Control,
    j: &'a Job,
    d: &'a Def,
    clock: &'a Clock,
    mode: &'a str,
    anchor: &'a str,
    joined: bool,
    calls: usize,
    slots: usize,
    error: Option<String>,
    after: Option<Digest32>,
    timing: Value,
}
impl NeuronInferenceControlPort for Port<'_> {
    fn execute_feature(&mut self, q: &Request) -> Result<Receipt, NeuronModelError> {
        self.run(q).map_err(|e| {
            self.error = Some(e);
            NeuronModelError::Rejected
        })
    }
}
impl Port<'_> {
    fn run(&mut self, q: &Request) -> Check<Receipt> {
        let (j, d, clk, c) = (self.j, self.d, self.clock, &mut *self.c);
        let id = q.request_id.as_str();
        require(
            request(j, d)? == *q && q.feature_vector_q24 == tick(j).feature_vector_q24,
            "wrong_features",
        )?;
        let b = Book::read()?;
        require(b.active(j), "inactive")?;
        b.held(c, j)?;
        let retry = self.mode == "retry";
        current(j, clk, true)?;
        if !retry {
            require(c.get(id).is_none(), "already_seen")?;
            self.timing["owner_start"] = json!(clk.at() - j.at);
            if self.joined {
                c.admit_feature_group_fixture(
                    clk.at() / 1000,
                    source(j, d, q)?,
                    quota(j),
                    worker(j),
                    q.clone(),
                    tuple(d),
                )
                .map_err(why)?;
            } else {
                let pending = c.submit(clk.at() / 1000, source(j, d, q)?).map_err(why)?;
                let reserved = c
                    .reserve(clk.at() / 1000, id, pending.revision, quota(j))
                    .map_err(why)?;
                if self.mode == "stop_reserved" {
                    pause(self.mode, json!({"calls":0}))
                }
                current(j, clk, true)?;
                c.assign(id, reserved.revision, worker(j)).map_err(why)?;
                c.begin_neuron_feature(clk.at() / 1000, q.clone(), tuple(d))
                    .map_err(why)?;
            }
            self.timing["owner_done"] = json!(clk.at() - j.at);
            if self.mode == "stop_joined" {
                pause(self.mode, json!({"calls":0}))
            }
        }
        require(
            exact(c, j, d, q)? == State::Assigned
                && c.neuron_feature_record(q)
                    .map_err(why)?
                    .is_some_and(|x| x.receipt.is_none()),
            "retry_forbidden",
        )?;
        let mut g = cell_lease(j, d, !retry)?;
        self.timing["opened"] = json!(clk.at() - j.at);
        current(j, clk, true)?;
        if retry {
            g.verify_locked().map_err(why)?;
            require(
                g.outstanding() == 1
                    && g.completed().is_empty()
                    && key(&g).as_deref() == Some(self.anchor),
                "stale_lease_anchor",
            )?;
            require(
                g.reserved_slots() < usize::from(j.max_attempts),
                "retry_budget",
            )?;
            let a = g.root().ok_or("missing_anchor")?;
            g.reissue(a, 1, clk.at()).map_err(why)?;
        } else {
            g.authorize(1, clk.at()).map_err(why)?;
        }
        self.slots = g.reserved_slots();
        charge(j, &g)?;
        self.timing["grant"] = json!(clk.at() - j.at);
        if self.mode == "stop_grant" {
            pause(self.mode, json!({"calls":0,"anchor":key(&g)}))
        }
        current(j, clk, true)?;
        self.timing["forward_start_us"] = json!(clk.at() - j.at);
        let outcome = g.compute(clk.base, clk.origin);
        self.calls = g.evaluations();
        outcome.map_err(why)?;
        self.timing["computed"] = json!(clk.at() - j.at);
        if self.mode == "stop_computed" {
            pause(self.mode, json!({"calls":self.calls,"anchor":key(&g)}))
        }
        g.publish().map_err(why)?;
        g.verify_locked().map_err(why)?;
        self.timing["lease_verified_us"] = json!(clk.at() - j.at);
        if self.mode == "stop_lease" {
            pause(self.mode, json!({"calls":self.calls}))
        }
        c.record_neuron_feature_observation(q, tuple(d), observed(j, q, &g)?)
            .map_err(why)?;
        self.timing["typed"] = json!(clk.at() - j.at);
        if self.mode == "stop_observed" {
            pause(self.mode, json!({"calls":self.calls}))
        }
        let r = settle(c, j, d, q, &g, self.mode)?;
        self.after = Some(g.completed()[0].receipt.checkpoint_after);
        self.timing["settled_us"] = json!(clk.at() - j.at);
        require(Book::read()?.active(j), "revoked")?;
        current(j, clk, false)?;
        Ok(r)
    }
}

fn anchor_id(a: JournalAnchor) -> String {
    format!("{}-{}", a.sequence, hex(a.checkpoint_digest))
}
fn uncertainty(j: &Job, q: &Request, g: &NumericalLeaseV2) -> Check<String> {
    let previous = g
        .retired_predecessor_fixture()
        .ok_or("missing_retirement")?;
    let top = g.root().ok_or("missing_retirement_tip")?;
    require(
        top.sequence == previous.sequence + 1
            && g.outstanding() == 0
            && g.completed().is_empty()
            && g.outstanding_permits() == 0,
        "retirement_shape",
    )?;
    let s = format!(
        "offline-only/retired-unknown/v1/{}/{}/{}/{}/{}",
        hex(pin(j)),
        hex(digest(q).map_err(why)?),
        anchor_id(previous),
        anchor_id(top),
        charge(j, g)?
    );
    Ok(d(&s).to_string())
}
fn closed(c: &Control, j: &Job, d: &Def, q: &Request, g: &NumericalLeaseV2) -> Check<()> {
    require(exact(c, j, d, q)? == State::Indeterminate, "not_closed")?;
    let row = c.get(q.request_id.as_str()).ok_or("missing_row")?;
    require(
        row.terminal_observation_digest == Some(uncertainty(j, q, g)?)
            && row.usage_units == charge(j, g)?
            && row.consumed_tokens == 0
            && c.neuron_feature_record(q)
                .map_err(why)?
                .is_some_and(|f| f.receipt.is_none()),
        "uncertainty_mismatch",
    )
}
fn fence(
    c: &mut Control,
    b: &Book,
    j: &Job,
    d: &Def,
    q: &Request,
    anchor: &str,
    mode: &str,
) -> Check<Value> {
    require(b.log.contains(j) && !b.active(j), "not_retired")?;
    let state = exact(c, j, d, q)?;
    require(
        matches!(state, State::Cancelling | State::Indeterminate),
        "not_cancelling",
    )?;
    require(
        c.neuron_feature_record(q)
            .map_err(why)?
            .is_some_and(|r| r.receipt.is_none()),
        "known_observation_requires_drain",
    )?;
    let mut g = cell_lease(j, d, false)?;
    g.verify_locked().map_err(why)?;
    require(g.completed().is_empty(), "committed_requires_drain")?;
    charge(j, &g)?;
    let prior = g.retired_predecessor_fixture();
    let previous = prior.or(g.root()).ok_or("missing_lease")?;
    require(anchor_id(previous) == anchor, "stale_lease_anchor")?;
    if prior.is_none() {
        require(
            state == State::Cancelling && g.outstanding() == 1,
            "no_open_grant",
        )?;
        g.close_unknown_fixture(previous).map_err(why)?;
    }
    let tag = uncertainty(j, q, &g)?;
    if mode == "stop_fence" {
        pause(mode, json!({"calls":0,"sealed":true}))
    }
    let id = q.request_id.as_str();
    if state == State::Cancelling {
        let row = c.get(id).ok_or("missing_row")?;
        let t = TerminalObservation {
            request_id: id.into(),
            reservation_id: quota(j).reservation_id,
            worker_id: worker(j).worker_id,
            worker_generation: j.generation,
            model_digest: row.request.model_digest.clone(),
            payload_digest: row.request.payload_digest.clone(),
            terminal_observed: false,
            terminal_status: None,
            output_digest: None,
            consumed_tokens: 0,
            usage_units: charge(j, &g)?,
        };
        let paid = c.settle(id, row.revision, tag, t).map_err(why)?;
        require(
            !paid.terminal_observed && paid.state == State::Indeterminate,
            "not_unknown",
        )?;
    }
    g.verify_locked().map_err(why)?;
    closed(c, j, d, q, &g)?;
    if mode == "probe_fence" {
        let root = g.root().ok_or("no_tip")?;
        require(
            g.authorize(1, j.at).is_err() && g.reissue(root, 1, j.at).is_err(),
            "permission_resurrected",
        )?;
        g.verify_locked().map_err(why)?;
    }
    Ok(
        json!({"state":"Indeterminate","charge":charge(j,&g)?,"calls":0,"proposal":null,"terminal_observed":false,
      "closed_permission":true,"idempotent":state==State::Indeterminate,"check_no_grant":mode=="probe_fence",
      "unknown_forward_count":[0,g.reserved_slots()],"revision":c.get(id).ok_or("missing_row")?.revision}),
    )
}

fn forward(p: &mut Port<'_>) -> Check<Value> {
    let (j, d, clock) = (p.j, p.d, p.clock);
    let chosen = j.permutation[j.pitch as usize];
    if j.arm == "cell" {
        let mut m = mirror(j, d)?;
        let prepared = prepare_cell_step(d, &m, &Pitch, input(j, d), clock.at()).map_err(why)?;
        let ready = infer_cell_with_clock(prepared, &mut m, p, || clock.at()).map_err(why)?;
        let action = decide_cell(ready, clock.at()).map_err(why)?;
        let r = commit_cell_step(&mut m, action, clock.at()).map_err(why)?;
        require(
            !r.deadline_exceeded
                && r.authority == AuthorityPosture::DENY_ALL
                && Some(r.checkpoint_after) == p.after
                && r.selected_candidate.as_str() == NAMES[chosen - 1],
            "cell_divergence",
        )?;
        current(j, clock, false)?;
        Ok(
            json!({"proposal":chosen,"after":hex(r.checkpoint_after),"queue_us":r.cost.queue_age_micros,
           "head_us":r.cost.model_latency_micros,"authority":"deny_all"}),
        )
    } else {
        require(p.mode != "retry", "no_unwitnessed_neuron_bootstrap")?;
        p.timing["neuron_open"] = json!(clock.at() - j.at);
        let mut n = neuron(j, d, true)?;
        p.timing["neuron_bootstrapped"] = json!(clock.at() - j.at);
        let out = n
            .tick_with_inference_control(&mut InferenceControlModelPort::new(p), tick(j))
            .map_err(why)?;
        p.timing["tick_end"] = json!(clock.at() - j.at);
        p.timing["native_execution"] = json!(out.tick.resource_receipt.execution_micros);
        p.timing["active"] = json!(out.tick.active_indices);
        p.timing["abstain"] = json!(out.tick.abstain || out.signal.abstain);
        require(
            out.signal.authority == AuthorityPosture::DENY_ALL,
            "authority",
        )?;
        require(
            out.tick.active_indices == vec![chosen as u32 - 1],
            "wrong_active",
        )?;
        if out.tick.abstain || out.signal.abstain {
            return Err(
                if out.tick.resource_receipt.execution_micros
                    > d.runtime.resource_envelope.p99_latency_micros
                {
                    "native_p99_abstention".into()
                } else {
                    "native_other_abstention".into()
                },
            );
        }
        current(j, clock, false)?;
        Ok(
            json!({"proposal":chosen,"after":hex(out.tick.checkpoint_after),"queue_us":out.tick.resource_receipt.queue_age_micros,
           "tick_us":out.tick.resource_receipt.execution_micros,"authority":"deny_all"}),
        )
    }
}
fn audit(c: &Control, j: &Job, d: &Def, q: &Request) -> Check<Value> {
    let id = q.request_id.as_str();
    let Some(rec) = c.get(id) else {
        return Ok(json!({"state":"absent"}));
    };
    require(rec.request == source(j, d, q)?, "stored_binding")?;
    let mut out = json!({"state":why(rec.state),"usage":rec.usage_units,"revision":rec.revision,
       "quota":rec.reservation.as_ref().map(|r|r.quota_units),"calls":0,"typed":false});
    let Some(f) = c.neuron_feature_record(q).map_err(why)? else {
        require(!matches!(rec.state, State::Completed), "missing_typed")?;
        return Ok(out);
    };
    exact(c, j, d, q)?;
    let mut g = cell_lease(j, d, false)?;
    g.verify_locked().map_err(why)?;
    out["slots"] = json!(g.reserved_slots());
    out["outstanding"] = json!(g.outstanding());
    out["lease"] = json!(g.completed().len());
    out["anchor"] = json!(key(&g));
    out["fenced"] = json!(g.retired_predecessor_fixture().map(anchor_id));
    if rec.state == State::Indeterminate {
        closed(c, j, d, q, &g)?;
        out["closed_permission"] = json!(true);
    }
    if f.receipt.is_some() {
        let r = evidence(c, j, d, q, &g)?;
        out["typed"] = json!(true);
        out["feature_digest"] = json!(hex(r.receipt_digest));
        out["queue_us"] = json!(r.queue_age_micros);
        out["latency_us"] = json!(r.latency_micros);
        out["cell_after"] = json!(hex(g.completed()[0].receipt.checkpoint_after));
        if rec.state == State::Completed {
            require(
                rec.terminal_observation_digest == Some(r.receipt_digest.to_string())
                    && rec.usage_units == charge(j, &g)?,
                "settlement_not_read_back",
            )?;
            if j.arm == "neuron" {
                let n = neuron(j, d, false)?;
                let a = n.current_anchor().map_err(why)?.ok_or("no_checkpoint")?;
                require(a.sequence == 1, "wrong_sequence")?;
                out["neuron_after"] = json!(hex(a.checkpoint_digest));
            }
        }
    } else {
        require(rec.state != State::Completed, "terminal_absent")?
    }
    Ok(out)
}
fn cancel(c: &mut Control, q: &Request) -> Check<Value> {
    let id = q.request_id.as_str();
    if let Some(r) = c.get(id) {
        if matches!(
            r.state,
            State::Pending | State::Reserved | State::Assigned | State::Cancelling
        ) {
            return Ok(json!({"state":why(c.cancel(id,r.revision).map_err(why)?.state)}));
        }
        return Ok(json!({"state":why(r.state)}));
    }
    Ok(json!({"state":"absent"}))
}
fn run() -> Check<Value> {
    let origin = Instant::now();
    let mode = std::env::args().nth(1).ok_or("mode")?;
    let base = std::env::args().nth(2).ok_or("now")?.parse().map_err(why)?;
    let clk = Clock { origin, base };
    let arg = std::env::args().nth(3).unwrap_or_default();
    if mode.contains(':') {
        require(arg == "--opt-in-fixture", "opt_in_required")?;
        return fresh(&mode, &clk);
    }
    let j: Job = serde_json::from_reader(io::stdin().lock().take(2048)).map_err(why)?;
    let d = defn(&j)?;
    let q = request(&j, &d)?;
    private_dir(false)?;
    let mut c = Control::open("./control", 128).map_err(why)?;
    let mut b = Book::read()?;
    let result = match mode.as_str() {
        "fence" | "stop_fence" | "probe_fence" => fence(&mut c, &b, &j, &d, &q, &arg, &mode)?,
        "install" => {
            require(arg == "--opt-in-fixture", "opt_in_required")?;
            current(&j, &clk, false)?;
            b.add(Policy::Install(j.clone()))?;
            json!({"installed":j.generation,"admitted":b.held(&c,&j).is_ok()})
        }
        "revoke" => {
            require(b.log.last() == Some(&j), "wrong_target")?;
            if !b.revoked {
                b.add(Policy::Revoke(j.generation))?;
            }
            cancel(&mut c, &q)?
        }
        "inspect" => {
            require(b.log.contains(&j), "unknown_job")?;
            let mut v = audit(&c, &j, &d, &q)?;
            v["active"] = json!(b.active(&j));
            v
        }
        "retire" => {
            require(b.log.contains(&j) && !b.active(&j), "not_retired")?;
            cancel(&mut c, &q)?
        }
        "drain" | "wrong_generation" | "over_tokens" => {
            require(b.log.contains(&j), "unknown_job")?;
            require(
                matches!(exact(&c, &j, &d, &q)?, State::Assigned | State::Cancelling),
                "not_in_flight",
            )?;
            let mut g = cell_lease(&j, &d, false)?;
            g.verify_locked().map_err(why)?;
            let obs = observed(&j, &q, &g)?;
            if c.neuron_feature_record(&q)
                .map_err(why)?
                .is_some_and(|f| f.receipt.is_none())
            {
                c.record_neuron_feature_observation(&q, tuple(&d), obs)
                    .map_err(why)?;
            }
            settle(&mut c, &j, &d, &q, &g, &mode)?;
            json!({"state":"Completed","drained":true,"calls":0,"proposal":null,"charge":charge(&j,&g)?})
        }
        "run" | "run_joined" | "retry" | "stop_reserved" | "stop_grant" | "stop_computed"
        | "stop_lease" | "stop_observed" => {
            require(b.active(&j), "inactive")?;
            b.held(&c, &j)?;
            current(&j, &clk, true)?;
            require(
                mode == "retry" || c.get(q.request_id.as_str()).is_none(),
                "already_seen",
            )?;
            let mut p = Port {
                c: &mut c,
                j: &j,
                d: &d,
                clock: &clk,
                mode: &mode,
                anchor: &arg,
                joined: mode == "run_joined",
                calls: 0,
                slots: 0,
                error: None,
                after: None,
                timing: json!({}),
            };
            let out = forward(&mut p);
            let mut v = match out {
                Ok(v) => v,
                Err(e) => json!({"error":p.error.unwrap_or(e),"proposal":null}),
            };
            v["calls"] = json!(p.calls);
            v["slots"] = json!(p.slots);
            v["timing"] = p.timing;
            v["return_us"] = json!(clk.at().saturating_sub(j.at));
            v
        }
        _ => return Err("unknown_operation".into()),
    };
    Ok(result)
}
fn main() {
    let mut v = run().unwrap_or_else(|s| json!({"error":s}));
    v["ok"] = json!(v.get("error").is_none());
    v["service_actions"] = json!(0);
    println!("{v}");
    if v["ok"] != true {
        std::process::exit(2)
    }
}

fn fresh(mode: &str, clk: &Clock) -> Check<Value> {
    let parts: Vec<_> = mode.split(':').collect();
    let [phase, batch, stop] = parts.as_slice() else {
        return Err("mode".into());
    };
    let (phase, batch, stop) = (*phase, *batch, *stop);
    require(
        matches!(phase, "warm" | "cold")
            && matches!(batch, "joined" | "serial")
            && matches!(
                stop,
                "run"
                    | "stop_grant"
                    | "stop_computed"
                    | "stop_lease"
                    | "stop_observed"
                    | "stop_joined"
            ),
        "mode",
    )?;
    private_dir(true)?;
    let read = || -> Check<String> {
        let mut line = String::new();
        io::stdin().read_line(&mut line).map_err(why)?;
        require(line.len() < 1024, "bad_line")?;
        Ok(line)
    };
    let plan: Plan = serde_json::from_str(&read()?).map_err(why)?;
    let mut c = Control::open("./control", 128).map_err(why)?;
    let mut b = Book::read()?;
    let d = plan.prepare()?;
    let ready = clk.at();
    let at = if phase == "warm" { ready } else { clk.base };
    println!(
        "{}",
        json!({"ready":true,"owner_setup_us":ready-clk.base,"at":at})
    );
    io::stdout().flush().map_err(why)?;
    let pitch: u8 = serde_json::from_str(&read()?).map_err(why)?;
    let (job, d) = plan.freeze(pitch, at, d)?;
    let mut t = json!({"event_received":clk.at()-at});
    current(&job, clk, false)?;
    b.add(Policy::Install(job.clone()))?;
    t["installed"] = json!(clk.at() - at);
    let mut p = Port {
        c: &mut c,
        j: &job,
        d: &d,
        clock: clk,
        mode: stop,
        anchor: "",
        joined: batch == "joined",
        calls: 0,
        slots: 0,
        error: None,
        after: None,
        timing: t,
    };
    let r = current(&job, clk, true).and_then(|()| forward(&mut p));
    let mut v = match r {
        Ok(v) => v,
        Err(e) => json!({"error":p.error.unwrap_or(e),"proposal":null}),
    };
    v["calls"] = json!(p.calls);
    v["slots"] = json!(p.slots);
    v["timing"] = p.timing;
    v["definition"] = json!(hex(d.semantic_digest().map_err(why)?));
    v["return_us"] = json!(clk.at() - at);
    Ok(v)
}
