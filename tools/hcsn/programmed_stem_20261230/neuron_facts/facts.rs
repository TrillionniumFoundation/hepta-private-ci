#![forbid(unsafe_code)]
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{
    AuthorityPosture, CellCapabilityProfileV1, CellDefinitionV2, CellPersistenceClassV1,
    CellRoleMetricProfileV1, CellRoleV1, CellUpdateModeV1, Digest32,
};
use std::time::Instant;
use std::{io::Read, sync::Arc};

use codex_hepta_neuron::*;
use codex_hepta_types::{Generation, StableId};
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};

pub const Q: i64 = 1 << 24;
pub fn digest(b: &[u8]) -> Digest32 {
    Digest32::of_bytes(b)
}
pub fn id(s: &str) -> StableId {
    StableId::new(s.to_owned()).unwrap()
}
fn err(a: &[i64], p: &[i64]) -> i64 {
    assert_eq!(a.len(), p.len());
    a.iter().zip(p).map(|(v, w)| (v - w).abs()).max().unwrap()
}
fn word(x: &[i64]) -> i32 {
    let y: Vec<_> = x
        .iter()
        .enumerate()
        .filter_map(|(i, v)| (*v > 0).then_some(i as i32))
        .collect();
    if y.len() == 1 { y[0] } else { -1 }
}

fn resources(cfg: &NeuronRuntimeConfigV1, r: &NeuronRuntimeOutputV1) -> bool {
    let p = &cfg.resource_envelope;
    let v = &r.tick.resource_receipt;
    v.execution_micros <= p.p99_latency_micros
        && v.checkpoint_bytes <= p.checkpoint_bytes
        && v.transient_allocation_bytes <= p.transient_allocation_bytes
        && v.write_amplification_ppm <= p.write_amplification_ppm
}
fn file(name: &str, new: bool) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(new)
        .open(name)
        .unwrap()
}

fn input(n: u64, checkpoint: Digest32, features: &[i64], generation: u64) -> NeuronTickInputV1 {
    NeuronTickInputV1 {
        tick_id: id(&format!("research.facts.tick.{n}")),
        subject_id: id("research.subject"),
        logical_sequence: n,
        monotonic_time_micros: n * 1_000,
        checkpoint_digest: checkpoint,
        input_feature_digest: canonical_feature_vector_digest_v1(features),
        feature_vector_q24: features.to_vec(),
        objective_digest: digest(b"research.observe"),
        ndu_snapshot_digest: digest(b"research.null"),
        body_generation: Some(generation),
        modulator_digest: None,
    }
}

include!("seal.rs");
type Query = [u16; 6];
const B: usize = 28;
const SNAP: usize = 4;
const STEPS: u64 = 98;
type Head = Arc<MemoryCellArtifactV1>;
fn load_head(i: usize, b: &[u8]) -> Option<Head> {
    if digest(b).to_string() != SEALED[i] {
        return None;
    }
    let x = MemoryCellArtifactV1::from_bytes(b).ok()?;
    if i == 8 {
        assert_eq!((x.input_dimension(), x.output_bits()), (5, 29))
    } else {
        assert_eq!((x.input_dimension(), x.output_bits()), (21, 12))
    }
    Some(Arc::new(x))
}
#[derive(Clone)]
struct Bank {
    age: u64,
    shards: Vec<Head>,
    head: Head,
    packed: u64,
    weights: Digest32,
    source: Digest32,
}
fn bundle(shards: &[Head], head: &Head) -> Digest32 {
    let mut a = Vec::from(&b"facts.ordered.seven.plus.head.v1"[..]);
    for w in shards.iter().chain(std::iter::once(head)) {
        a.extend_from_slice(w.digest().as_array());
    }
    digest(&a)
}
struct Undo {
    before: Head,
    after: Digest32,
    original: Digest32,
    once: bool,
}
impl Bank {
    fn parent() -> Self {
        let shards: Vec<_> = (0..7).map(|i| load_head(i, ART[i]).unwrap()).collect();
        let head = load_head(8, ART[8]).unwrap();
        let packed = (ART[..7].iter().map(|b| b.len()).sum::<usize>() + ART[8].len()) as u64;
        let weights = bundle(&shards, &head);
        Self {
            age: 1,
            shards,
            head,
            packed,
            weights,
            source: tag(COO[0]),
        }
    }
    fn child(&self) -> (Self, Undo) {
        assert_eq!(self.age, 1);
        assert_eq!(self.shards[SNAP].digest().to_string(), SEALED[SNAP]);
        let mut c = self.clone();
        c.shards[SNAP] = load_head(7, ART[7]).unwrap();
        c.age = 2;
        c.source = tag(COO[1]);
        c.weights = bundle(&c.shards, &c.head);
        assert_ne!(c.weights, self.weights);
        assert_eq!(ART[7].len(), ART[SNAP].len());
        (
            c.clone(),
            Undo {
                before: self.shards[SNAP].clone(),
                after: c.weights,
                original: self.weights,
                once: true,
            },
        )
    }
    fn restore(&self, t: &mut Undo) -> Option<Self> {
        if !t.once || self.age != 2 || self.weights != t.after {
            return None;
        }
        let mut c = self.clone();
        c.age = 3;
        c.shards[SNAP] = t.before.clone();
        c.weights = bundle(&c.shards, &c.head);
        c.source = tag(COO[0]);
        if c.weights != t.original {
            return None;
        }
        t.once = false;
        Some(c)
    }
    fn shared(&self, other: &Self) -> usize {
        assert!(Arc::ptr_eq(&self.head, &other.head));
        self.shards
            .iter()
            .zip(&other.shards)
            .filter(|(a, b)| Arc::ptr_eq(a, b))
            .count()
    }
    fn follow(&self, q: &Query) -> Trace {
        let [mut a, n, ..] = *q;
        let mut z = Trace {
            status: 1,
            answer: 0,
            route: [0; 5],
            visits: 0,
            macs: 0,
        };
        if !(1..=775).contains(&a) || !(1..=4).contains(&n) {
            return z;
        }
        if q[2..n as usize + 2]
            .iter()
            .any(|r| ![17, 30, 36, 37, 38, 282, 495, 1376].contains(r))
            || q[n as usize + 2..].iter().any(|r| *r != 0)
        {
            return z;
        }
        z.route[0] = a;
        for (i, &r) in q[2..n as usize + 2].iter().enumerate() {
            let m = &self.shards[(a as usize - 1) / 128];
            let input = (a as u32) | ((r as u32) << 10);
            let v = m.predict_q12(&signs::<21>(input)).unwrap();
            assert!(v.logits_q24.iter().all(|x| x.abs() == 4096));
            z.visits += 1;
            z.macs += 33 * m.hidden_width() as u32;
            match v.value {
                0 => {
                    z.status = 2;
                    return z;
                }
                2048 => {
                    z.status = 3;
                    return z;
                }
                1025..=1799 => {
                    a = (v.value - 1024) as u16;
                }
                _ => panic!("invalid row encoding"),
            }
            if z.route.contains(&a) {
                z.status = 4;
                return z;
            }
            z.route[i + 1] = a;
        }
        z.status = 0;
        z.answer = a;
        z
    }
    fn code(&self, symbol: u32) -> Vec<i64> {
        let out = self.head.predict_q12(&signs::<5>(symbol)).unwrap();
        assert!(out.logits_q24.iter().all(|x| x.abs() == Q));
        assert_eq!(out.value, if symbol < 28 { 1 << symbol } else { 0 });
        out.logits_q24
    }
    fn infer(&self, e: &Event) -> (Trace, Vec<i64>) {
        let z = self.follow(&e.q);
        let d = z.answer.saturating_sub(1) as u32;
        let symbol = if z.answer == 0 {
            31
        } else if e.part == 0 {
            d % 28
        } else {
            d / 28
        };
        (z, self.code(symbol))
    }
}
fn signs<const D: usize>(x: u32) -> [i16; D] {
    std::array::from_fn(|i| if (x >> i) & 1 == 1 { 4096 } else { -4096 })
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Trace {
    status: u8,
    answer: u16,
    route: [u16; 5],
    visits: u8,
    macs: u32,
}
impl Trace {
    fn emit(&self, b: &mut Vec<u8>) {
        b.push(self.status);
        b.extend_from_slice(&self.answer.to_le_bytes());
        for a in self.route {
            b.extend_from_slice(&a.to_le_bytes());
        }
        b.push(self.visits);
        b.extend_from_slice(&self.macs.to_le_bytes());
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Event {
    age: u16,
    serial: u16,
    part: u16,
    q: Query,
}
impl Event {
    fn words(&self) -> Vec<i64> {
        [self.age, self.serial, self.part]
            .iter()
            .chain(&self.q)
            .map(|&k| i64::from(k) * 4096)
            .collect()
    }
    fn parse(x: &[i64], age: u64) -> Option<Self> {
        if x.len() != 9 || x.iter().any(|v| !(0..=Q).contains(v) || v % 4096 != 0) {
            return None;
        }
        let a: Vec<u16> = x.iter().map(|v| (v / 4096) as u16).collect();
        if a[0] as u64 != age || a[2] > 1 {
            return None;
        }
        Some(Self {
            age: a[0],
            serial: a[1],
            part: a[2],
            q: a[3..].try_into().ok()?,
        })
    }
}
fn calibration(bank: &Bank, p: &mut NeuronCalibrationProfileV1) -> Value {
    let mut pos = vec![];
    let mut neg = vec![];
    for prev in (0..28).chain([31]) {
        let pred = bank.code(prev);
        for now in (0..28).chain([31]) {
            let drive = bank.code(now);
            let e = err(&drive, &pred);
            let loss = e * 1_000_000 / p.zero_confidence_error_q24;
            let ood = e * 1_000_000 / p.maximum_in_domain_error_q24;
            let vote = word(&drive);
            let active = drive.iter().filter(|v| **v > 0).count() as u32 * 1_000_000 / 29;
            let ok = (1_000_000 - loss >= i64::from(p.minimum_confidence_ppm))
                && ood <= i64::from(p.maximum_ood_ppm)
                && active >= p.minimum_active_ppm
                && active <= p.maximum_active_ppm;
            let row = (prev, now, vote, e, active, ok);
            if prev == now && now < 28 {
                assert!(ok && vote == now as i32 && loss == 0);
                pos.push(row);
            } else {
                assert!(!ok);
                neg.push(row);
            }
        }
    }
    assert_eq!((pos.len(), neg.len()), (28, 813));
    p.calibration_artifact_digest = digest(&serde_json::to_vec(&pos).unwrap());
    p.ood_artifact_digest = digest(&serde_json::to_vec(&neg).unwrap());
    p.measured_ece_ppm = 0;
    p.measured_false_acceptance_ppm = 0;
    json!({"domain":"one repeated active limb","matched":pos.len(),"other":neg.len(),"ece_ppm":0,"far_ppm":0,
        "positive":p.calibration_artifact_digest.to_string(),"negative":p.ood_artifact_digest.to_string()})
}

fn config(bank: &Bank) -> (SparseConfig, NeuronRuntimeConfigV1, Value) {
    let generation = Generation::new(bank.age).unwrap();
    let art = &bank.head;
    let encoder = tag("facts.prev.current.unsigned9.times4096.v1");
    let preprocessing = tag("facts.subject10.relation11.sign12.two.base28.v1");
    let runtime = Digest32::of_parts(&[
        b"offline.cpu.6b1c5f94",
        include_bytes!("main.rs"),
        include_bytes!("role.rs"),
        include_bytes!("seal.rs"),
    ]);
    let manifest = Digest32::of_parts(&[
        b"facts.bundle.v1",
        runtime.as_array(),
        bank.weights.as_array(),
        bank.source.as_array(),
        &bank.age.to_be_bytes(),
        encoder.as_array(),
        preprocessing.as_array(),
    ]);
    let native = SparseConfig {
        model_digest: art.head_digest(),
        normalization_digest: preprocessing,
        generation,
        width: art.output_width(),
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let identity = Digest32::ZERO;
    let mut selected = NeuronRuntimeConfigV1 {
        config_id: id("research.facts.config"),
        generation,
        model_id: id("research.facts"),
        model_manifest_digest: manifest,
        encoder_digest: encoder,
        head_digest: art.head_digest(),
        weights_digest: bank.weights,
        tokenizer_digest: digest(b"no.tokenizer"),
        preprocessor_digest: preprocessing,
        quantization_digest: digest(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest: runtime,
        device_digest: tag(&format!(
            "local-cpu.{}.{}",
            std::env::consts::OS,
            std::env::consts::ARCH
        )),
        normalization_digest: preprocessing,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: 18,
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: identity,
            ood_artifact_digest: identity,
            generation,
            valid_from_sequence: 2,
            expires_after_sequence: STEPS - 1,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 16 * Q,
            minimum_confidence_ppm: 1_000_000,
            maximum_ood_ppm: 0,
            minimum_active_ppm: 1,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 256,
            measured_ece_ppm: 0,
            maximum_ece_ppm: 0,
            measured_false_acceptance_ppm: 0,
            maximum_false_acceptance_ppm: 0,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 10_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };

    let cal = calibration(bank, &mut selected.calibration);
    (native, selected, cal)
}
struct Local<'a> {
    cfg: &'a NeuronRuntimeConfigV1,
    bank: &'a Bank,
    previous: Event,
    latest: Option<Trace>,
    calls: usize,
    corrupt: bool,
}
impl NeuronInferenceControlPort for Local<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let cfg = self.cfg;
        if r.generation != cfg.generation
            || r.model_id != cfg.model_id
            || r.encoder_digest != cfg.encoder_digest
            || r.head_digest != cfg.head_digest
            || r.weights_digest != self.bank.weights
            || r.expected_output_width != 29
            || r.feature_vector_q24.len() != 18
        {
            return Err(NeuronModelError::Rejected);
        }
        let prev = Event::parse(&r.feature_vector_q24[..9], self.bank.age)
            .ok_or(NeuronModelError::Rejected)?;
        let current = Event::parse(&r.feature_vector_q24[9..], self.bank.age)
            .ok_or(NeuronModelError::Rejected)?;
        if prev != self.previous {
            return Err(NeuronModelError::Rejected);
        }
        let prediction_q24 = self.bank.infer(&prev).1;
        let (z, drive_q24) = self.bank.infer(&current);
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: cfg.model_id.clone(),
            model_manifest_digest: cfg.model_manifest_digest,
            weights_digest: self.bank.weights,
            tokenizer_digest: cfg.tokenizer_digest,
            preprocessor_digest: cfg.preprocessor_digest,
            quantization_digest: cfg.quantization_digest,
            runtime_digest: cfg.runtime_digest,
            device_digest: cfg.device_digest,
        };
        // Upper bound for live numerical arrays. No CPU RSS claim.
        let arrays = 2 * 9 * 2 + 8 * (1024 + 1 + 3 * 29);
        let mut receipt = build_neuron_feature_receipt_v1(
            r,
            runtime,
            NeuronFeatureObservationV1 {
                encoder_digest: cfg.encoder_digest,
                head_digest: self.bank.head.head_digest(),
                drive_q24,
                prediction_q24,
                observed_memory_bytes: self.bank.packed,
                transient_allocation_bytes: arrays,
                queue_age_micros: 0,
                latency_micros: start.elapsed().as_micros() as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .unwrap();
        assert!(!receipt.authority.grants_any());
        if self.corrupt {
            receipt.prediction_q24[0] ^= 1;
        }
        self.calls += 1;
        self.latest = Some(z);
        Ok(receipt)
    }
}
include!("role.rs");

#[derive(Clone, Copy)]
struct Vote {
    e: Event,
    binding: Digest32,
    n: u64,
    index: usize,
}
fn join(lo: Vote, hi: Vote, age: u64, serial: u16, q: Query, binding: Digest32) -> Option<u16> {
    let expect = Event {
        age: age as u16,
        serial,
        part: 0,
        q,
    };
    if lo.e != expect
        || hi.e != (Event { part: 1, ..expect })
        || lo.binding != binding
        || hi.binding != binding
        || lo.n != 4 * u64::from(serial) - 1
        || hi.n != lo.n + 2
        || lo.index >= B
        || hi.index >= B
    {
        return None;
    }
    let value = 1 + lo.index + B * hi.index;
    (value <= 775).then_some(value as u16)
}
fn disk(age: u64) -> Value {
    use std::os::unix::fs::MetadataExt;
    let mut costs = serde_json::Map::new();
    for suffix in ["journal", "binding", "witness"] {
        let m = std::fs::metadata(format!("{age}.{suffix}")).unwrap();
        costs.insert(
            suffix.into(),
            json!({"bytes":m.len(),"allocated":m.blocks()*512}),
        );
    }
    Value::Object(costs)
}
fn actual(bank: &Bank, qs: &[Query]) -> Value {
    let (native, cfg, cal) = config(bank);
    let age = bank.age;
    let mut subject = b"hepta.neuron.subject-scope.v1".to_vec();
    subject.extend_from_slice(&(b"research.subject".len() as u32).to_be_bytes());
    subject.extend_from_slice(b"research.subject");
    let scope = JournalScope {
        scope_digest: digest(&subject),
        objective_digest: tag("research.observe"),
    };
    let handle = |name: &str, new| file(&format!("{age}.{name}"), new);
    let witness = |new| {
        FileAnchorWitnessStore::open(handle("witness", new), scope, cfg.generation, 128).unwrap()
    };
    let binding = || NeuronRuntimeBindingV2::new(native.clone(), cfg.clone()).unwrap();
    let tuple = binding().tuple_digest();
    let mut rt = NeuronRuntime::bootstrap_bound_v2(
        handle("journal", true),
        handle("binding", true),
        scope,
        128,
        binding(),
        witness(true),
    )
    .unwrap();
    let initial = disk(age);
    let start = Event {
        age: age as u16,
        serial: 0,
        part: 0,
        q: [0; 6],
    };
    let mut events = vec![start];
    for (j, q) in qs.iter().enumerate() {
        for part in [0, 0, 1, 1] {
            events.push(Event {
                age: age as u16,
                serial: (j + 1) as u16,
                part,
                q: *q,
            });
        }
    }
    events.push(*events.last().unwrap());
    assert_eq!(events.len() as u64, STEPS);
    let mut stream = Vec::from(tuple.as_array().as_slice());
    for e in &events {
        for v in e.words() {
            stream.extend_from_slice(&v.to_le_bytes());
        }
    }
    let window = digest(&stream);
    let (def, mut owner) = create_cell(native.clone(), cfg.clone(), window);
    let port = || Local {
        cfg: &cfg,
        bank,
        previous: start,
        latest: None,
        calls: 0,
        corrupt: false,
    };
    let mut runtime = port();
    let mut cell = port();
    let mut before = Digest32::ZERO;
    let mut prev = start;
    let mut acts = vec![];
    let mut chain = vec![];
    let mut agrees = 0;
    let mut results = vec![];
    let mut lo = None;
    let mut rejects = 0;
    let mut observations = vec![];
    let mut sequence = vec![];
    let mut disallowed = 0;
    let mut off_pair = 0;
    for (i, &e) in events.iter().enumerate() {
        let n = (i + 1) as u64;
        if n == 4 {
            let anchor = rt.current_anchor().unwrap().unwrap();
            assert_eq!(anchor.checkpoint_digest, before);
            drop(rt);
            rt = NeuronRuntime::recover_bound_v2(
                handle("journal", false),
                handle("binding", false),
                scope,
                128,
                binding(),
                anchor,
                witness(false),
            )
            .unwrap();
        }
        let x = [prev.words(), e.words()].concat();
        let query = input(n, before, &x, age);
        let old = rt.current_anchor().unwrap();
        let mut deny = port();
        assert!(matches!(
            rt.tick(
                &mut InferenceControlModelPort::new(&mut deny),
                query.clone()
            ),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        assert_eq!(deny.calls, 0);
        if n == 2 {
            for problem in 0..5 {
                let mut test = port();
                let mut bad = query.clone();
                match problem {
                    0 => test.corrupt = true,
                    1 => bad.feature_vector_q24[9] = if age == 1 { 8192 } else { 4096 },
                    2 => bad.feature_vector_q24[11] = 8192,
                    3 => bad.feature_vector_q24[0] += 1,
                    _ => bad.feature_vector_q24[1] += 4096,
                }
                bad.input_feature_digest =
                    canonical_feature_vector_digest_v1(&bad.feature_vector_q24);
                assert!(matches!(
                    rt.tick_with_inference_control(
                        &mut InferenceControlModelPort::new(&mut test),
                        bad
                    ),
                    Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
                ));
                assert_eq!(old, rt.current_anchor().unwrap());
                rejects += 1;
            }
            let mut changed = rt.model_request(&query).unwrap();
            changed.generation = Generation::new(age + 1).unwrap();
            assert!(matches!(
                InferenceControlModelPort::new(&mut deny).execute(&changed),
                Err(NeuronModelError::Rejected)
            ));
            rejects += 1;
        }
        assert_eq!(old, rt.current_anchor().unwrap());
        let out = rt
            .tick_with_inference_control(&mut InferenceControlModelPort::new(&mut runtime), query)
            .unwrap();
        let t = &out.tick;
        assert_eq!(t.checkpoint_before, before);
        assert_eq!(out.signal.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(out.model_runtime.weights_digest, bank.weights);
        assert_eq!(
            rt.current_anchor().unwrap().unwrap().checkpoint_digest,
            t.checkpoint_after
        );
        let ix = commit_one(&def, &mut owner, &mut cell, window, n, &x, &out);
        assert_eq!(runtime.latest, cell.latest);
        let z = runtime.latest.unwrap();
        z.emit(&mut observations);
        let active = (z.answer != 0) as usize;
        assert_eq!(t.active_indices.len(), active);
        let inside = (2..STEPS).contains(&n);
        let err = t.prediction_error_q24;
        assert!(err == 0 || err == 2 * Q);
        let penalty = if inside {
            (err * 1_000_000 / (16 * Q)) as u32
        } else {
            1_000_000
        };
        assert_eq!(
            (t.confidence_ppm, t.ood_ppm),
            (1_000_000 - penalty, penalty)
        );
        assert!(resources(&cfg, &out));
        assert_eq!(t.abstain, !inside || active == 0 || err > 0);
        assert_eq!(ix == B, t.abstain);
        if !t.abstain {
            assert_eq!(t.active_indices, vec![ix as u32]);
            agrees += 1;
        }
        acts.extend_from_slice(t.activation_digest.as_array());
        chain.extend_from_slice(t.checkpoint_after.as_array());
        let vote = Vote {
            e,
            n,
            index: ix,
            binding: tuple,
        };
        if n > 1 && n < STEPS && n % 2 == 1 {
            assert_eq!(prev, e);
            assert_eq!(err, 0);
            if e.part == 0 {
                assert!(lo.replace(vote).is_none());
            } else {
                let a = lo.take().unwrap();
                let read = |l: Vote, h: Vote| join(l, h, age, e.serial, e.q, tuple);
                let answer = read(a, vote).unwrap_or(0);
                assert_eq!(answer, z.answer);
                if answer > 0 {
                    for (l, h) in [
                        (a, a),
                        (vote, a),
                        (a, Vote { n: n + 2, ..vote }),
                        (
                            Vote {
                                binding: Digest32::ZERO,
                                ..a
                            },
                            vote,
                        ),
                        (
                            Vote {
                                e: Event {
                                    serial: e.serial + 1,
                                    ..a.e
                                },
                                ..a
                            },
                            vote,
                        ),
                        (
                            a,
                            Vote {
                                e: Event { age: 0, ..e },
                                ..vote
                            },
                        ),
                        (
                            a,
                            Vote {
                                e: Event { q: [0; 6], ..e },
                                ..vote
                            },
                        ),
                        (Vote { index: 27, ..a }, Vote { index: 27, ..vote }),
                    ] {
                        assert!(read(l, h).is_none());
                        disallowed += 1;
                    }
                }
                results.push(json!([z.status, answer, a.index, ix]));
            }
        } else if !t.abstain {
            off_pair += 1;
        }
        sequence.push(json!([ix, err]));
        runtime.previous = e;
        cell.previous = e;
        prev = e;
        before = t.checkpoint_after;
    }
    assert!(lo.is_none());
    assert_eq!(runtime.calls, events.len());
    assert_eq!(cell.calls, runtime.calls);
    drop(rt);
    let recovered = NeuronRuntime::recover_bound_chain_root_v2(
        handle("journal", false),
        handle("binding", false),
        scope,
        128,
        binding(),
        witness(false),
    )
    .unwrap();
    let anchor = recovered.current_anchor().unwrap().unwrap();
    assert_eq!(anchor.sequence, STEPS);
    assert_eq!(anchor.checkpoint_digest, before);
    json!({"generation":age,"steps":STEPS,"role_replays":cell.calls,
       "model":cfg.model_manifest_digest.to_string(),"weights":bank.weights.to_string(),
       "tuple":tuple.to_string(),"window":window.to_string(),"calibration":cal,
       "initial_files":initial,"final_files":disk(age),"guard_cases":disallowed,"gate_negative":rejects,
       "generic_denials":runtime.calls,"resource_overruns":0,"neuron_reopens":2,
       "nonabstained":agrees,"first_pass_ignored":off_pair,
       "formal":results,"drives":digest(&observations).to_string(),"votes_error":sequence,
       "activations":digest(&acts).to_string(),"checkpoints":digest(&chain).to_string(),
       "last":before.to_string(),"authority":"DENY_ALL"})
}

fn main() {
    let bank = Bank::parent();
    let mut altered = ART[SNAP].to_vec();
    altered[24] ^= 1;
    assert!(load_head(SNAP, &altered).is_none() && load_head(SNAP, ART[7]).is_none());
    let (child, mut ticket) = bank.child();
    assert!(bank.restore(&mut ticket).is_none());
    let restored = child.restore(&mut ticket).unwrap();
    assert!(child.restore(&mut ticket).is_none());
    assert_eq!((bank.shared(&child), bank.shared(&restored)), (6, 7));
    let mut payload = vec![];
    std::io::stdin()
        .take(400001)
        .read_to_end(&mut payload)
        .unwrap();
    assert!(payload.len() <= 400000 && payload.len() >= 8);
    let bulk = u32::from_le_bytes(payload[..4].try_into().unwrap()) as usize;
    let n = u32::from_le_bytes(payload[4..8].try_into().unwrap()) as usize;
    assert!(bulk <= 32000 && n == 24 && payload.len() == 8 + 12 * (bulk + n));
    let queries: Vec<Query> = payload[8..]
        .chunks_exact(12)
        .map(|b| std::array::from_fn(|j| u16::from_le_bytes([b[2 * j], b[2 * j + 1]])))
        .collect();
    let mut bulk_digests = vec![];
    let mut formal = vec![];
    for b in [&bank, &child, &restored] {
        let mut rows = Vec::with_capacity(18 * bulk);
        for q in &queries[..bulk] {
            b.follow(q).emit(&mut rows);
        }
        bulk_digests.push(digest(&rows).to_string());
        formal.push(actual(b, &queries[bulk..]));
    }
    println!(
        "{}",
        json!({"numeric_sha256":bulk_digests,"bounded":formal,"same_shards":[6,7],
        "input_sha256":digest(&payload).to_string(),"altered_artifacts_denied":2,"rollback_denials":2,
        "authority":"DENY_ALL","external_actions":0})
    );
}
