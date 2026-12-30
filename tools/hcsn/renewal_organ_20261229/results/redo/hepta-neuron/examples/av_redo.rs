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
fn base_config(job: &Plan, timeline: Digest32) -> Check<Def> {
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
 static HOT_CELL:std::cell::RefCell<Option<(Digest32,StaticLeaseFixtureV3)>>=const{std::cell::RefCell::new(None)};
 static HOT_NEURON:std::cell::RefCell<Option<(Digest32,NeuronRuntime<FileAnchorWitnessStore>)>>=const{std::cell::RefCell::new(None)};
}
fn private_file(s: &str, create: bool) -> Check<File> {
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
    plan_scope(&Plan::from(j))
}
fn plan_scope(j: &Plan) -> CellScopeV1 {
    let mut s = scope();
    s.agent_id = id(&format!("subject-{}", j.subject));
    s.run_id = id(&format!(
        "{}-g{}-o{}-t{}",
        j.arm, j.generation, j.object, j.task
    ));
    s.principal_digest = d(&format!("redo-fixture-only-{}-{}", j.subject, j.object));
    s
}
fn subject(j: &Job) -> StableId {
    plan_subject(&Plan::from(j))
}
fn plan_subject(j: &Plan) -> StableId {
    id(&format!("synthetic-s{}-o{}", j.subject, j.object))
}
fn scope_neuron(j: &Plan) -> JournalScope {
    let s = plan_subject(j);
    let raw = s.as_str().as_bytes();
    let mut b = b"hepta.neuron.subject-scope.v1".to_vec();
    b.extend((raw.len() as u32).to_be_bytes());
    b.extend(raw);
    JournalScope {
        scope_digest: Digest32::of_bytes(&b),
        objective_digest: j.digest(),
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
    Plan::from(j).definition()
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
        tick_id: id(&format!("neuron-{}", hex(Plan::from(j).digest()))),
        subject_id: subject(j),
        logical_sequence: 1,
        monotonic_time_micros: j.at,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&f),
        feature_vector_q24: f,
        objective_digest: Plan::from(j).digest(),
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
    let p = Plan::from(j);
    let prepared = if let Some((identity, g)) = HOT_CELL.with(|s| s.borrow_mut().take()) {
        require(create && identity == p.digest(), "hot_cell_identity")?;
        g
    } else {
        static_cell(&p, d, create)?
    };
    prepared.activate(input(j, d)).map_err(why)
}
fn static_cell(j: &Plan, d: &Def, create: bool) -> Check<StaticLeaseFixtureV3> {
    let p = format!("g{}-cell", j.generation);
    let log = private_file(&format!("{p}.journal"), create)?;
    let wit = private_file(&format!("{p}.witness"), create)?;
    require(
        std::env::args().nth(4).as_deref() == Some("slots"),
        "redo_fixed_only",
    )?;
    if !create {
        require(
            log.metadata().map_err(why)?.len() > 0 && wit.metadata().map_err(why)?.len() > 0,
            "never_initialized",
        )?;
    }
    let sc = JournalScope {
        scope_digest: plan_scope(j).digest(),
        objective_digest: d.bundle_digest,
    };
    let witness = if std::env::args().nth(4).as_deref() == Some("slots") {
        FileAnchorWitnessStore::open_numeric_slots_fixture(wit, sc, d.runtime.generation, create)
    } else {
        FileAnchorWitnessStore::open(wit, sc, d.runtime.generation, CAP)
    }
    .map_err(why)?;
    let spec = CellJournalPartitionV1 {
        scope: plan_scope(j),
        definition: d.clone(),
        source_frontier: d.bundle_digest,
        writer_epoch: 1,
    };
    StaticLeaseFixtureV3::prepare_redo_fixture(
        log,
        witness,
        spec,
        j.permutation.map(|x| x as u8),
        create,
    )
    .map_err(why)
}
fn neuron(j: &Job, d: &Def, create: bool) -> Check<NeuronRuntime<FileAnchorWitnessStore>> {
    let p = Plan::from(j);
    if let Some((identity, n)) = HOT_NEURON.with(|s| s.borrow_mut().take()) {
        require(create && identity == p.digest(), "hot_neuron_identity")?;
        return Ok(n);
    }
    static_neuron(&p, d, create)
}
fn static_neuron(j: &Plan, d: &Def, create: bool) -> Check<NeuronRuntime<FileAnchorWitnessStore>> {
    let p = format!("g{}-neuron", j.generation);
    let log = private_file(&format!("{p}.journal"), create)?;
    let bind = private_file(&format!("{p}.binding"), create)?;
    let wit = private_file(&format!("{p}.witness"), create)?;
    if !create {
        require(wit.metadata().map_err(why)?.len() > 0, "never_initialized")?;
    }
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

#[derive(Clone, Serialize, Deserialize, Eq, PartialEq)]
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
    fn digest(&self) -> Digest32 {
        let mut v = b"hepta.static.install.redo-v5".to_vec();
        v.extend(serde_json::to_vec(self).unwrap());
        Digest32::of_bytes(&v)
    }
    fn validate(&self) -> Check<()> {
        let mut p = self.permutation;
        p.sort_unstable();
        require(
            (1..=128).contains(&self.generation)
                && p == [1, 2, 3, 4, 5, 6, 7]
                && self.subject > 0
                && self.object > 0
                && self.task > 0
                && matches!(self.arm.as_str(), "cell" | "neuron")
                && (1..=3).contains(&self.max_attempts),
            "invalid_plan",
        )
    }
    fn definition(&self) -> Check<Def> {
        self.validate()?;
        base_config(self, self.digest())
    }
    fn request_id(&self) -> Check<StableId> {
        if self.arm == "cell" {
            static_cell_request_id(&plan_scope(self), &id(&format!("event-{}", self.task)))
                .map_err(why)
        } else {
            Ok(id(&format!("neuron-{}", hex(self.digest()))))
        }
    }
    fn restore(&self, res: &Reservation) -> Check<Job> {
        let v: Vec<_> = res.reservation_id.split('-').collect();
        let ["quota", _, t, p] = v.as_slice() else {
            return Err("reservation_reference".into());
        };
        let j = self.bind(p.parse().map_err(why)?, t.parse().map_err(why)?);
        require(quota(&j) == *res, "reservation_mismatch")?;
        Ok(j)
    }
}
impl From<&Job> for Plan {
    fn from(j: &Job) -> Self {
        Self {
            generation: j.generation,
            permutation: j.permutation,
            subject: j.subject,
            object: j.object,
            task: j.task,
            arm: j.arm.clone(),
            max_attempts: j.max_attempts,
        }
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
    Install(Plan),
    Revoke(u64),
    Boot(Plan, String),
    OuterUnknown(u64, String),
}
#[derive(Default)]
struct Book {
    log: Vec<Plan>,
    revoked: bool,
    birth: std::collections::BTreeMap<u64, String>,
    gaps: std::collections::BTreeMap<u64, String>,
}
impl Book {
    fn apply(&mut self, evt: Policy) -> Check<()> {
        match evt {
            Policy::Boot(j, tag) => {
                require(
                    j.arm == "neuron" && tag.len() == 64 && !self.birth.contains_key(&j.generation),
                    "wrong_boot",
                )?;
                self.birth.insert(j.generation, tag);
                self.apply(Policy::Install(j))?;
            }
            Policy::OuterUnknown(g, tag) => {
                require(
                    tag.len() == 64
                        && self.birth.contains_key(&g)
                        && !self.gaps.contains_key(&g)
                        && (self.revoked || self.log.last().is_some_and(|p| p.generation > g)),
                    "bad_outer_marker",
                )?;
                self.gaps.insert(g, tag);
            }
            Policy::Install(j) => {
                require(
                    self.log
                        .last()
                        .is_none_or(|old| old.generation < j.generation),
                    "generation_fence",
                )?;
                j.validate()?;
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
        !self.revoked && self.log.last() == Some(&Plan::from(j))
    }
    fn held(&self, c: &Control, j: &Job) -> Check<()> {
        for old in &self.log {
            if *old == Plan::from(j) {
                continue;
            }
            if let Some(row) = c.get(old.request_id()?.as_str()) {
                if row.state == State::Completed && old.arm == "neuron" {
                    let frozen =
                        old.restore(row.reservation.as_ref().ok_or("missing_reservation")?)?;
                    let d = defn(&frozen)?;
                    let q = request(&frozen, &d)?;
                    let checked = audit(c, &frozen, &d, &q)?;
                    require(checked["typed"] == true, "old_neuron_no_receipt")?;
                } else if row.state == State::Indeterminate {
                    let frozen =
                        old.restore(row.reservation.as_ref().ok_or("missing_reservation")?)?;
                    require(!self.active(&frozen), "active_indeterminate")?;
                    let d = defn(&frozen)?;
                    let q = request(&frozen, &d)?;
                    let mut g = cell_lease(&frozen, &d, false)?;
                    g.verify_locked().map_err(why)?;
                    closed(c, &frozen, &d, &q, &g)?;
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
        reservation_id: format!("quota-{}-{}-{}", j.generation, j.at, j.pitch),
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
    packed: bool,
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
            let point = match self.mode {
                "stop_gd" => 1,
                "stop_pd" => 2,
                "stop_proof_g" => 3,
                "stop_proof_p" => 4,
                _ => 0,
            };
            g.profile_barriers_fixture(point).map_err(why)?;
            let r = g.authorize(1, clk.at());
            if g.paused_after_data_fixture() {
                pause(
                    self.mode,
                    json!({"calls":0,"primary":!self.mode.starts_with("stop_proof_"),"prepared":true}),
                )
            }
            r.map_err(why)?;
        }
        self.timing["barriers_ns"] = json!(g.barrier_samples_fixture());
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
        let r = g.publish();
        if g.paused_after_data_fixture() {
            pause(
                self.mode,
                json!({"calls":self.calls,"primary":!self.mode.starts_with("stop_proof_"),"prepared":true}),
            )
        }
        r.map_err(why)?;
        self.timing["barriers_ns"] = json!(g.barrier_samples_fixture());
        self.timing["published_us"] = json!(clk.at() - j.at);
        if self.mode == "stop_pw" {
            pause(self.mode, json!({"calls":self.calls,"published":true}))
        }
        g.verify_locked().map_err(why)?;
        self.timing["lease_verified_us"] = json!(clk.at() - j.at);
        if self.mode == "stop_lease" {
            pause(self.mode, json!({"calls":self.calls}))
        }
        let r = if self.packed {
            require(exact(c, j, d, q)? == State::Assigned, "ordinary_mismatch")?;
            let r = c
                .settle_feature_group_fixture(q, tuple(d), observed(j, q, &g)?, charge(j, &g)?)
                .map_err(why)?;
            require(
                r == evidence(c, j, d, q, &g)? && exact(c, j, d, q)? == State::Completed,
                "grouped_settle",
            )?;
            r
        } else {
            c.record_neuron_feature_observation(q, tuple(d), observed(j, q, &g)?)
                .map_err(why)?;
            self.timing["typed"] = json!(clk.at() - j.at);
            if self.mode == "stop_observed" {
                pause(self.mode, json!({"calls":self.calls}))
            }
            settle(c, j, d, q, &g, self.mode)?
        };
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
    require(
        b.log.contains(&Plan::from(j)) && !b.active(j),
        "not_retired",
    )?;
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
// This binds the static, empty Neuron journal, model binding and independent
// witness. The caller owns either the original runtime or the three file
// locks. Never bootstrap, mutate or issue a second tick on a missing outcome.
fn boot_bytes(plan: &Plan, locked: bool) -> Check<(Vec<File>, String)> {
    let mut locks = Vec::new();
    let mut bytes = b"hepta.redo.no-outer-result.v1".to_vec();
    bytes.extend(plan.digest().as_array());
    for ext in ["journal", "binding", "witness"] {
        let mut f = File::open(format!("g{}-neuron.{ext}", plan.generation)).map_err(why)?;
        if locked {
            f.try_lock().map_err(why)?;
        }
        let n = f.metadata().map_err(why)?.len();
        require(n > 0 && n <= 65536, "outer_file_size")?;
        let mut part = vec![0; n as usize];
        f.read_exact(&mut part).map_err(why)?;
        require(f.metadata().map_err(why)?.len() == n, "outer_file_size")?;
        bytes.extend(n.to_be_bytes());
        bytes.extend(part);
        locks.push(f);
    }
    Ok((locks, hex(Digest32::of_bytes(&bytes))))
}
fn outer_mark(j: &Job, d: &Def, q: &Request, g: &NumericalLeaseV2, boot: &str) -> Check<String> {
    require(
        j.arm == "neuron" && g.outstanding() == 0 && g.completed().len() == 1,
        "inner_incomplete",
    )?;
    let expected = build(q, tuple(d), observed(j, q, g)?).map_err(why)?;
    require(
        expected.authority == AuthorityPosture::DENY_ALL,
        "outer_authority",
    )?;
    Ok(hex(Digest32::of_bytes(
        format!(
            "fixture.unknown.outer.v1/{}/{}/{}/{}/{}/{}",
            hex(pin(j)),
            hex(digest(q).map_err(why)?),
            boot,
            key(g).ok_or("no_anchor")?,
            hex(expected.receipt_digest),
            charge(j, g)?
        )
        .as_bytes(),
    )))
}
fn check_outer(
    c: &Control,
    b: &Book,
    j: &Job,
    d: &Def,
    q: &Request,
    g: &NumericalLeaseV2,
    boot: &str,
) -> Check<()> {
    let rec = c.get(q.request_id.as_str()).ok_or("no_row")?;
    let r = evidence(c, j, d, q, g)?;
    require(
        !b.active(j)
            && b.birth.get(&j.generation).map(String::as_str) == Some(boot)
            && b.gaps.get(&j.generation) == Some(&outer_mark(j, d, q, g, boot)?)
            && rec.state == State::Completed
            && rec.usage_units == charge(j, g)?
            && rec.consumed_tokens == 0
            && rec.terminal_observation_digest == Some(r.receipt_digest.to_string()),
        "outer_unknown_mismatch",
    )
}
fn retire_outer(
    c: &mut Control,
    b: &mut Book,
    j: &Job,
    d: &Def,
    q: &Request,
    mode: &str,
) -> Check<Value> {
    let plan = Plan::from(j);
    require(
        j.arm == "neuron" && b.log.contains(&plan) && !b.active(j),
        "not_retired_neuron",
    )?;
    let state = exact(c, j, d, q)?;
    require(
        matches!(state, State::Cancelling | State::Completed),
        "not_cancelling",
    )?;
    let mut g = cell_lease(j, d, false)?;
    g.verify_locked().map_err(why)?;
    let (_outer_locks, boot) = boot_bytes(&plan, true)?;
    require(
        b.birth.get(&j.generation) == Some(&boot),
        "outer_boot_changed",
    )?;
    let tag = outer_mark(j, d, q, &g, &boot)?;
    // Bind the observed INNER result and outer uncertainty together before
    // settling anything. No inference call or outer output is reconstructed.
    if let Some(stored) = b.gaps.get(&j.generation) {
        require(stored == &tag, "outer_marker_mismatch")?;
    } else {
        require(
            state == State::Cancelling
                && c.neuron_feature_record(q)
                    .map_err(why)?
                    .is_some_and(|r| r.receipt.is_none()),
            "outer_marker_required",
        )?;
        b.add(Policy::OuterUnknown(j.generation, tag))?;
    }
    if mode == "stop_outer_mark" {
        pause(mode, json!({"calls":0,"marked":true}))
    }
    if state == State::Cancelling {
        if c.neuron_feature_record(q)
            .map_err(why)?
            .is_some_and(|x| x.receipt.is_none())
        {
            c.record_neuron_feature_observation(q, tuple(d), observed(j, q, &g)?)
                .map_err(why)?;
        }
        if mode == "stop_outer_typed" {
            pause(mode, json!({"calls":0,"typed":true}))
        }
        settle(c, j, d, q, &g, "outer_retire")?;
    }
    let reread = Book::read()?;
    check_outer(c, &reread, j, d, q, &g, &boot)?;
    if mode == "stop_outer_settled" {
        pause(mode, json!({"calls":0,"inner_settled":true}))
    }
    Ok(
        json!({"inner_state":"Completed","outer_state":"Indeterminate","outer_observed":false,
        "charge":charge(j,&g)?,"calls":0,"proposal":null,"authority":"deny_all","idempotent":state==State::Completed}),
    )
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
                let b = Book::read()?;
                if b.gaps.contains_key(&j.generation) {
                    let (_outer_locks, boot) = boot_bytes(&Plan::from(j), true)?;
                    check_outer(c, &b, j, d, q, &g, &boot)?;
                    out["inner_state"] = json!("Completed");
                    out["outer_state"] = json!("Indeterminate");
                    out["outer_observed"] = json!(false);
                    return Ok(out);
                }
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
    if mode == "micro" {
        require(arg == "--opt-in-fixture", "opt_in_required")?;
        private_dir(true)?;
        let plan: Plan = serde_json::from_reader(io::stdin().lock().take(2048)).map_err(why)?;
        return micro(&plan);
    }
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
    require(
        Plan::from(&j).request_id()? == q.request_id,
        "nonstatic_request_key",
    )?;
    if let Some(row) = c.get(q.request_id.as_str()) {
        require(row.request == source(&j, &d, &q)?, "activation_mismatch")?;
    }
    let result = match mode.as_str() {
        "outer_retire" | "stop_outer_mark" | "stop_outer_typed" | "stop_outer_settled" => {
            require(arg == "--opt-in-fixture", "opt_in_required")?;
            retire_outer(&mut c, &mut b, &j, &d, &q, &mode)?
        }
        "repair" | "stop_repair" | "stop_fill" => {
            require(arg == "--opt-in-fixture", "opt_in_required")?;
            require(
                b.log.contains(&Plan::from(&j)) && !b.active(&j),
                "not_retired",
            )?;
            require(
                exact(&c, &j, &d, &q)? == State::Cancelling,
                "not_cancelling",
            )?;
            require(
                c.neuron_feature_record(&q)
                    .map_err(why)?
                    .is_some_and(|r| r.receipt.is_none()),
                "known_observation_requires_drain",
            )?;
            let (changed, filled, seq, permits, completed) =
                static_cell(&Plan::from(&j), &d, false)?
                    .repair_redo_fixture(input(&j, &d), usize::from(j.max_attempts), || {
                        if mode == "stop_fill" {
                            pause(&mode, json!({"calls":0,"filled":true,"witness":false}))
                        }
                    })
                    .map_err(why)?;
            let info = json!({"state":"Cancelling","changed":changed,"filled":filled,"sequence":seq,"permits":permits,"committed_results":completed,
                "calls":0,"proposal":null,"authority":"deny_all","settled":false});
            if mode == "stop_repair" {
                pause(&mode, info.clone())
            }
            info
        }
        "fence" | "stop_fence" | "probe_fence" => fence(&mut c, &b, &j, &d, &q, &arg, &mode)?,
        "install" => {
            require(arg == "--opt-in-fixture", "opt_in_required")?;
            current(&j, &clk, false)?;
            b.add(Policy::Install(Plan::from(&j)))?;
            json!({"installed":j.generation,"admitted":b.held(&c,&j).is_ok()})
        }
        "revoke" => {
            require(b.log.last() == Some(&Plan::from(&j)), "wrong_target")?;
            if !b.revoked {
                b.add(Policy::Revoke(j.generation))?;
            }
            cancel(&mut c, &q)?
        }
        "inspect" => {
            require(b.log.contains(&Plan::from(&j)), "unknown_job")?;
            let mut v = audit(&c, &j, &d, &q)?;
            v["active"] = json!(b.active(&j));
            v
        }
        "retire" => {
            require(
                b.log.contains(&Plan::from(&j)) && !b.active(&j),
                "not_retired",
            )?;
            cancel(&mut c, &q)?
        }
        "drain" | "wrong_generation" | "over_tokens" => {
            require(b.log.contains(&Plan::from(&j)), "unknown_job")?;
            require(
                matches!(exact(&c, &j, &d, &q)?, State::Assigned | State::Cancelling),
                "not_in_flight",
            )?;
            let mut g = cell_lease(&j, &d, false)?;
            g.verify_locked().map_err(why)?;
            // A numerical checkpoint cannot substitute for the separate
            // outer Neuron tick, which may have been interrupted.
            if j.arm == "neuron" {
                let n = neuron(&j, &d, false)?;
                require(
                    n.current_anchor()
                        .map_err(why)?
                        .is_some_and(|a| a.sequence == 1),
                    "missing_outer_neuron",
                )?;
            }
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
                packed: false,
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
            && matches!(batch, "packed" | "joined" | "serial")
            && matches!(
                stop,
                "run"
                    | "stop_proof_g"
                    | "stop_proof_p"
                    | "stop_gd"
                    | "stop_pd"
                    | "stop_pw"
                    | "stop_grant"
                    | "stop_computed"
                    | "stop_lease"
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
    let d = plan.definition()?;
    let mut setup = json!({"definition":clk.at()-clk.base});
    let g = static_cell(&plan, &d, true)?;
    HOT_CELL.with(|slot| *slot.borrow_mut() = Some((plan.digest(), g)));
    setup["cell_prepared"] = json!(clk.at() - clk.base);
    if plan.arm == "neuron" {
        let n = static_neuron(&plan, &d, true)?;
        require(
            n.current_anchor().map_err(why)?.is_none(),
            "unexpected_anchor",
        )?;
        HOT_NEURON.with(|slot| *slot.borrow_mut() = Some((plan.digest(), n)));
    }
    setup["neuron_prepared"] = json!(clk.at() - clk.base);
    if plan.arm == "neuron" {
        let (_, boot) = boot_bytes(&plan, false)?;
        b.add(Policy::Boot(plan.clone(), boot))?
    } else {
        b.add(Policy::Install(plan.clone()))?;
    }
    require(
        c.get(plan.request_id()?.as_str()).is_none(),
        "early_request",
    )?;
    let meta = |name: &str| -> Check<Value> {
        use std::os::unix::fs::MetadataExt;
        let m = std::fs::metadata(format!("g{}-cell.{name}", plan.generation)).map_err(why)?;
        Ok(json!({"extent_bytes":m.len(),"allocated_bytes":m.blocks()*512}))
    };
    setup["primary_file"] = meta("journal")?;
    setup["witness_file"] = meta("witness")?;
    let ready = clk.at();
    let at = if phase == "warm" { ready } else { clk.base };
    println!(
        "{}",
        json!({"ready":true,"owner_setup_us":ready-clk.base,"at":at,"setup":setup,
             "installation":hex(plan.digest()),"definition":hex(d.semantic_digest().map_err(why)?)})
    );
    io::stdout().flush().map_err(why)?;
    // No pitch or dynamic operation exists at the READY boundary.
    let pitch: u8 = serde_json::from_str(&read()?).map_err(why)?;
    require(
        pitch < 7 && at > 0 && at < u64::MAX - DEADLINE,
        "invalid_event",
    )?;
    let job = plan.bind(pitch, at);
    let t = json!({"event_received":clk.at()-at});
    let mut p = Port {
        c: &mut c,
        j: &job,
        d: &d,
        clock: clk,
        mode: stop,
        anchor: "",
        packed: batch == "packed",
        joined: batch != "serial",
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
    v["activation"] = json!(hex(pin(&job)));
    v["return_us"] = json!(clk.at() - at);
    Ok(v)
}

struct IdentityEncoder;
impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let v = request.input_features_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&v),
            feature_vector_q24: v,
        })
    }
}
fn micro(p: &Plan) -> Check<Value> {
    use std::hint::black_box;
    let d = p.definition()?;
    let r = &d.runtime;
    let mut w = vec![0i64; 9 * 7];
    for (i, &k) in p.permutation.iter().enumerate() {
        w[(k - 1) * 7 + i] = Q;
        w[7 * 7 + i] = Q;
    }
    let head = CellHeadV1::new(
        d.cell_id.clone(),
        r.generation,
        r.encoder_digest,
        r.head_digest,
        7,
        7,
        w,
        vec![0; 9],
        0,
    )
    .map_err(why)?;
    let mut driver = SharedEncoderOwnerV1::from_runtime_config(r, IdentityEncoder).map_err(why)?;
    let mut features = vec![];
    let mut requests = vec![];
    for i in 0..7 {
        let mut x = vec![0i64; 7];
        x[i] = Q;
        let req = SharedEncoderRequestV1 {
            request_id: id(&format!("micro-{i}")),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&x),
            input_features_q24: x,
        };
        let b = driver
            .encode_for_cells(&req, std::slice::from_ref(&d.cell_id))
            .map_err(why)?;
        let out = head.evaluate(&b).map_err(why)?;
        let mut y = vec![0; 7];
        y[p.permutation[i] - 1] = Q;
        require(
            out.action_logits_q24.as_ref() == y.as_slice()
                && out.value_q24 == Q
                && out.uncertainty_q24 == 0,
            "micro_invalid",
        )?;
        features.push(b);
        requests.push(request(&p.bind(i as u8, 1), &d)?);
    }
    let mut samples = vec![];
    const N: usize = 256;
    for k in 0..32 {
        let a = Instant::now();
        for i in 0..N {
            black_box(
                head.evaluate(black_box(&features[(k + i) % 7]))
                    .map_err(why)?,
            );
        }
        let h = a.elapsed().as_nanos() as u64;
        let a = Instant::now();
        for i in 0..N {
            black_box(digest(black_box(&requests[(k + i) % 7])).map_err(why)?);
        }
        let g = a.elapsed().as_nanos() as u64;
        samples.push(json!([h, g]));
    }
    Ok(
        json!({"batch_size":N,"batch_ns_head_then_request_digest":samples,"onehot_verified":7,
       "dispatch_calls":0,"head_calls":7+32*N,"authority":"no_authority","synthetic_microbench":true}),
    )
}
