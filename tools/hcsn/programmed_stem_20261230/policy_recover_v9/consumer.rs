//! Offline-only, reference memory port. The only files used are new local trial files.
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::json;
use std::fs::{File, OpenOptions};
use std::io::{Read, Write};
use std::time::Instant;
const Q: i64 = 1 << 24;
const CAP: usize = 256;
fn id(s: &str) -> StableId {
    StableId::new(s.to_owned()).unwrap()
}
fn digest(b: &[u8]) -> Digest32 {
    Digest32::of_bytes(b)
}
fn scoped() -> JournalScope {
    let mut b = b"hepta.neuron.subject-scope.v1".to_vec();
    let subject = b"research.policy";
    b.extend_from_slice(&(subject.len() as u32).to_be_bytes());
    b.extend_from_slice(subject);
    JournalScope {
        scope_digest: digest(&b),
        objective_digest: digest(b"research.readonly"),
    }
}
fn handle(name: &str, new: bool) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(new)
        .open(name)
        .unwrap()
}
fn pause(point: &str) {
    println!("{}", json!({"stop":point}));
    std::io::stdout().flush().unwrap();
    let mut byte = [0u8; 1];
    std::io::stdin().read_exact(&mut byte).unwrap();
    assert_eq!(byte, [1]);
}
struct Observe {
    real: FileAnchorWitnessStore,
    fault: String,
}
impl AnchorWitnessStore for Observe {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.real.current()
    }
    fn compare_and_swap(
        &mut self,
        old: Option<JournalAnchor>,
        new: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fault == "before-cas" {
            pause("before-cas");
        }
        self.real.compare_and_swap(old, new)?;
        if self.fault == "after-cas" {
            pause("after-cas");
        }
        Ok(())
    }
}
fn setup(
    art: &MemoryCellArtifactV1,
    source: Digest32,
    generation: Generation,
) -> (NeuronRuntimeBindingV2, NeuronRuntimeConfigV1, Vec<u8>) {
    let encoder = source;
    let norm = digest(b"research.bipolar.seven-bits.little.q24");
    let manifest=serde_json::to_vec(&json!({
        "schema":"hepta.memory.native-model.v1","model_id":"research.policy7",
        "generation":generation.get(),"weights_sha256":art.digest().to_string(),
        "encoder_sha256":encoder.to_string(),"preprocessor_sha256":norm.to_string(),
        "source_set_sha256":source.to_string(),"input_dimension":7,"hidden_width":128,"output_bits":16
    })).unwrap();
    let native = SparseConfig {
        model_digest: art.head_digest(),
        normalization_digest: norm,
        generation,
        width: 16,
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
    let identity = digest(b"research.not-calibrated");
    let config = NeuronRuntimeConfigV1 {
        config_id: id("research.policy7.config"),
        generation,
        model_id: id("research.policy7"),
        model_manifest_digest: digest(&manifest),
        encoder_digest: encoder,
        head_digest: art.head_digest(),
        weights_digest: art.digest(),
        tokenizer_digest: digest(b"no.tokenizer"),
        preprocessor_digest: norm,
        quantization_digest: digest(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest: digest(b"offline.rust.hepta.6b1c5f94"),
        device_digest: digest(b"offline.cpu"),
        normalization_digest: norm,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: 7,
        state_width: 16,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: identity,
            ood_artifact_digest: identity,
            generation,
            valid_from_sequence: 2048,
            expires_after_sequence: 2049,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 16 * Q,
            minimum_confidence_ppm: 1_000_000,
            maximum_ood_ppm: 0,
            minimum_active_ppm: 0,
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
    let binding = NeuronRuntimeBindingV2::new(native, config.clone()).unwrap();
    (binding, config, manifest)
}
fn input(n: u64, prev: Digest32, features: &[i64], generation: Generation) -> NeuronTickInputV1 {
    NeuronTickInputV1 {
        tick_id: id(&format!("research.policy7.tick.{n}")),
        subject_id: id("research.policy"),
        logical_sequence: n,
        monotonic_time_micros: n * 1000,
        checkpoint_digest: prev,
        input_feature_digest: canonical_feature_vector_digest_v1(features),
        feature_vector_q24: features.to_vec(),
        objective_digest: digest(b"research.readonly"),
        ndu_snapshot_digest: digest(b"research.null"),
        body_generation: Some(generation.get()),
        modulator_digest: None,
    }
}
fn features(addr: usize) -> Vec<i64> {
    (0..7)
        .map(|i| if addr & (1 << i) != 0 { Q } else { -Q })
        .collect()
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    assert_eq!(args.len(), 10);
    let mode = args[1].as_str();
    let generation = Generation::new(args[2].parse().unwrap()).unwrap();
    let count: usize = args[5].parse().unwrap();
    let fault = args[6].clone();
    let pending = args[7].as_str();
    let floor: u64 = args[8].parse().unwrap();
    let floor_digest = args[9].as_str();
    let mut raw = [0u8; 8192];
    let mut model = [0u8; 6200];
    std::io::stdin().read_exact(&mut raw).unwrap();
    std::io::stdin().read_exact(&mut model).unwrap();
    assert_eq!(digest(&raw).to_string(), args[3], "wrong head");
    assert_eq!(digest(&model).to_string(), args[4], "wrong artifact");
    let art = MemoryCellArtifactV1::from_bytes(&model).unwrap();
    let (bind, cfg, manifest) = setup(&art, digest(&raw), generation);
    let mut port = MemoryCellModelPortV1::from_bytes(&model, &manifest, &cfg).unwrap();
    let mut outputs = Vec::new();
    let mut words = Vec::new();
    let clock = Instant::now();
    for a in 0..128 {
        let features: Vec<i16> = features(a).into_iter().map(|v| (v / 4096) as i16).collect();
        let y = port.predict_q12(&features).unwrap();
        for i in 0..16 {
            let pos = 4 * (128 * i + a);
            let w = f32::from_le_bytes(raw[pos..pos + 4].try_into().unwrap());
            assert!(w.is_finite() && w != 0.0);
            let expected = if w > 0.0 { Q / 16 } else { -Q / 16 };
            assert_eq!(y.logits_q24[i], expected, "head mismatch");
        }
        words.push(y.value);
        outputs.extend_from_slice(&(y.value as u16).to_le_bytes());
    }
    let predict_ns = clock.elapsed().as_nanos() as u64;
    let start = Instant::now();
    let new = mode == "fresh";
    let witness = Observe {
        real: FileAnchorWitnessStore::open(handle("witness", new), scoped(), generation, CAP)
            .unwrap(),
        fault: fault.clone(),
    };
    let initial = witness.current().unwrap();
    if floor != 0 {
        let found = initial.expect("published floor missing");
        assert!(found.sequence >= floor, "acknowledged floor missing");
        if found.sequence == floor {
            assert_eq!(
                found.checkpoint_digest.to_string(),
                floor_digest,
                "floor mismatch"
            );
        }
    }
    let q = bind.tuple_digest();
    let file = handle("journal", new);
    let bound = handle("binding", new);
    let mut engine = match mode {
        "fresh" => NeuronRuntime::bootstrap_bound_v2(file, bound, scoped(), CAP, bind, witness),
        "resume" => NeuronRuntime::recover_bound_v2(
            file,
            bound,
            scoped(),
            CAP,
            bind,
            initial.expect("no witness"),
            witness,
        ),
        "first" => NeuronRuntime::recover_bound_bootstrap_anchored_v2(
            file,
            bound,
            scoped(),
            CAP,
            bind,
            JournalAnchor {
                sequence: 1,
                checkpoint_digest: pending.parse().unwrap(),
            },
            witness,
        ),
        _ => panic!("mode"),
    }
    .unwrap();
    let recovered = engine.current_anchor().unwrap();
    let open_ns = start.elapsed().as_nanos() as u64;
    if fault == "locked" {
        pause("locked");
    }
    let mut prev = recovered
        .map(|a| a.checkpoint_digest)
        .unwrap_or(Digest32::ZERO);
    let base = recovered.map(|a| a.sequence).unwrap_or(0);
    let started = Instant::now();
    let mut active = 0;
    for step in 0..count {
        let n = base + step as u64 + 1;
        let a = ((n - 1) % 128) as usize;
        let event = input(n, prev, &features(a), generation);
        let req = engine.model_request(&event).unwrap();
        if step == 0 {
            let mut stale = req.clone();
            stale.generation = Generation::new(generation.get() + 1).unwrap();
            assert!(matches!(
                port.execute(&stale),
                Err(NeuronModelError::Rejected)
            ));
            let prior = engine.current_anchor().unwrap();
            assert!(matches!(
                engine.tick(&mut port, event.clone()),
                Err(NeuronRuntimeError::MissingFinalUseAuthorization)
            ));
            assert_eq!(prior, engine.current_anchor().unwrap());
        }
        let y = port.execute(&req).unwrap();
        let code = y
            .drive_q24
            .iter()
            .enumerate()
            .fold(0u32, |s, (i, n)| s | (((*n > 0) as u32) << i));
        assert_eq!(code, words[a]);
        assert!(y.prediction_q24.iter().all(|v| *v == 0));
        let v = engine.tick_reference_memory(&mut port, event).unwrap();
        assert!(v.tick.abstain && v.signal.abstain && !v.signal.authority.grants_any());
        assert_eq!(v.tick.checkpoint_before, prev);
        assert_eq!(v.model_runtime.weights_digest, art.digest());
        prev = v.tick.checkpoint_after;
        active += v.tick.active_indices.len();
    }
    let ticks_ns = started.elapsed().as_nanos() as u64;
    let last = engine.current_anchor().unwrap().unwrap();
    assert_eq!(last.sequence, base + count as u64);
    assert_eq!(last.checkpoint_digest, prev);
    assert_eq!(engine.runtime_binding_v2().unwrap().tuple_digest(), q);
    println!(
        "{}",
        json!({"generation":generation.get(),"table":digest(&outputs).to_string(),
        "tuple":q.to_string(),"witness":initial.map_or(0,|a|a.sequence),"at_open":base,
        "seq":last.sequence,"anchor":prev.to_string(),"ticks":count,"active":active,
        "predict_ns":predict_ns,"open_ns":open_ns,"ticks_ns":ticks_ns,
        "authority_grants":0,"abstain":count,"weights":art.digest().to_string()})
    );
}
