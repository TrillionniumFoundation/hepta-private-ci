//! Host-side binding of the measured feature ABI; no authority or production state.
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};

pub const Q: i64 = 1 << 24;
pub fn digest(b: &[u8]) -> Digest32 {
    Digest32::of_bytes(b)
}
pub fn id(s: &str) -> StableId {
    StableId::new(s.to_owned()).unwrap()
}
pub fn gen1() -> Generation {
    Generation::new(1).unwrap()
}

fn config(
    art: &MemoryCellArtifactV1,
    upstream: Digest32,
    stem: Digest32,
) -> (SparseConfig, NeuronRuntimeConfigV1, Vec<u8>) {
    let generation = gen1();
    let encoder = Digest32::of_parts(&[
        b"research.qvi8.present.v1",
        upstream.as_array(),
        stem.as_array(),
    ]);
    let preprocessing = digest(b"research.f64.round-to-nearest-away.q24.v1");
    let manifest=serde_json::to_vec(&json!({
    "schema":"hepta.memory.native-model.v1","model_id":"research.word4",
    "generation":1,"weights_sha256":art.digest().to_string(),
    "encoder_sha256":encoder.to_string(),"preprocessor_sha256":preprocessing.to_string(),
    "source_set_sha256":digest(b"synthetic.ordered-four-registers.v1").to_string(),
    "input_dimension":art.input_dimension(),"hidden_width":art.hidden_width(),"output_bits":art.output_bits()
 })).unwrap();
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
    let identity = digest(b"research.synthetic.not-calibrated");
    let selected = NeuronRuntimeConfigV1 {
        config_id: id("research.word4.config"),
        generation,
        model_id: id("research.word4"),
        model_manifest_digest: digest(&manifest),
        encoder_digest: encoder,
        head_digest: art.head_digest(),
        weights_digest: art.digest(),
        tokenizer_digest: digest(b"no.tokenizer"),
        preprocessor_digest: preprocessing,
        quantization_digest: digest(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest: digest(b"offline.cpu.rust.6b1c5f94"),
        device_digest: digest(b"synthetic.identity.cpu"),
        normalization_digest: preprocessing,
        native_config_digest: native.digest().unwrap(),
        input_feature_dimension: art.input_dimension(),
        state_width: native.width,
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
    (native, selected, manifest)
}

fn file(name: &str, new: bool) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(new)
        .open(name)
        .unwrap()
}

fn input(n: u64, checkpoint: Digest32, features: &[i64]) -> NeuronTickInputV1 {
    NeuronTickInputV1 {
        tick_id: id(&format!("research.word4.tick.{n}")),
        subject_id: id("research.subject"),
        logical_sequence: n,
        monotonic_time_micros: n * 1_000,
        checkpoint_digest: checkpoint,
        input_feature_digest: canonical_feature_vector_digest_v1(features),
        feature_vector_q24: features.to_vec(),
        objective_digest: digest(b"research.observe"),
        ndu_snapshot_digest: digest(b"research.null"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

pub fn ticks(
    bytes: &[u8],
    upstream: Digest32,
    stem: Digest32,
    trials: &[(Vec<i64>, Vec<i64>)],
) -> Value {
    let artifact = MemoryCellArtifactV1::from_bytes(bytes).unwrap();
    let (native, cfg, manifest) = config(&artifact, upstream, stem);
    let mut drift = bytes.to_vec();
    drift[24] ^= 1;
    assert!(matches!(
        MemoryCellModelPortV1::from_bytes(&drift, &manifest, &cfg),
        Err(MemoryCellModelError::BindingMismatch)
    ));
    let mut stale = cfg.clone();
    stale.encoder_digest = digest(b"other.encoder");
    assert!(matches!(
        MemoryCellModelPortV1::from_bytes(bytes, &manifest, &stale),
        Err(MemoryCellModelError::BindingMismatch)
    ));
    let bind = || MemoryCellModelPortV1::from_bytes(bytes, &manifest, &cfg).unwrap();
    let mut port = bind();
    let mut subject = b"hepta.neuron.subject-scope.v1".to_vec();
    subject.extend_from_slice(&(b"research.subject".len() as u32).to_be_bytes());
    subject.extend_from_slice(b"research.subject");
    let scope = JournalScope {
        scope_digest: digest(&subject),
        objective_digest: digest(b"research.observe"),
    };
    let witness =
        |new| FileAnchorWitnessStore::open(file("witness", new), scope, gen1(), 512).unwrap();
    let mut rt = NeuronRuntime::bootstrap(
        file("journal", true),
        native.clone(),
        scope,
        512,
        cfg.clone(),
        witness(true),
    )
    .unwrap();
    let mut prev = Digest32::ZERO;
    let mut evidence = Vec::new();
    let mut sparse_agreement = 0;
    for (i, (x, expected)) in trials.iter().enumerate() {
        let n = (i + 1) as u64;
        if i == trials.len() / 2 {
            let anchor = rt.current_anchor().unwrap().unwrap();
            assert_eq!(anchor.checkpoint_digest, prev);
            drop(rt);
            drop(port);
            rt = NeuronRuntime::recover(
                file("journal", false),
                native.clone(),
                scope,
                512,
                cfg.clone(),
                anchor,
                witness(false),
            )
            .unwrap();
            port = bind();
        }
        let query = input(n, prev, x);
        let before = rt.current_anchor().unwrap();
        assert!(matches!(
            rt.tick(&mut port, query.clone()),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        assert_eq!(before, rt.current_anchor().unwrap());
        let req = rt.model_request(&query).unwrap();
        let mut late = req.clone();
        late.generation = Generation::new(2).unwrap();
        assert!(matches!(
            port.execute(&late),
            Err(NeuronModelError::Rejected)
        ));
        let readout = port.execute(&req).unwrap();
        assert_eq!(&readout.drive_q24, expected);
        assert!(readout.prediction_q24.iter().all(|x| *x == 0));
        let result = rt.tick_reference_memory(&mut port, query).unwrap();
        assert!(
            result.tick.abstain && result.signal.abstain && !result.signal.authority.grants_any()
        );
        assert_eq!(result.model_runtime.weights_digest, artifact.digest());
        assert_eq!(prev, result.tick.checkpoint_before);
        prev = result.tick.checkpoint_after;
        assert_eq!(n, rt.current_anchor().unwrap().unwrap().sequence);
        let positive: Vec<u32> = expected
            .iter()
            .enumerate()
            .filter(|(_, v)| **v > 0)
            .map(|(j, _)| j as u32)
            .collect();
        sparse_agreement += usize::from(result.tick.active_indices == positive);
        evidence.extend_from_slice(result.tick.activation_digest.as_array());
    }
    json!({"ticks":trials.len(),"arbitrary_tick_rejected":trials.len(),"stale_generation_rejected":trials.len(),
  "drift_rejected":true,"mismatched_encoder_rejected":true,"recovered_at":trials.len()/2,
  "forced_abstention":trials.len(),"authority_grants":0,"sparse_matches_drive":sparse_agreement,
  "activation_chain":digest(&evidence).to_string(),"manifest":cfg.model_manifest_digest.to_string(),
  "encoder":cfg.encoder_digest.to_string(),"weights":cfg.weights_digest.to_string()})
}
