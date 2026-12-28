use super::*;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use crate::FileAnchorWitnessStore;
use crate::JournalScope;
use crate::NeuronCalibrationProfileV1;
use crate::NeuronResourceEnvelopeV1;
use crate::NeuronRuntime;
use crate::NeuronRuntimeError;
use crate::NeuronTickInputV1;
use crate::SparseConfig;
use crate::canonical_feature_vector_digest_v1;

static SERIAL: AtomicU64 = AtomicU64::new(0);

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("memory model fixture: {error:?}"),
    }
}

fn encoded(d: u16, hidden: u16, bits: u16, weights: &[i16]) -> Vec<u8> {
    let mut bytes = b"HMCELL3\0".to_vec();
    for value in [1, d, hidden, bits] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes.extend_from_slice(&4_096_u32.to_le_bytes());
    bytes.extend_from_slice(&(weights.len() as u32).to_le_bytes());
    for value in weights {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

fn artifact_bytes() -> Vec<u8> {
    encoded(
        2,
        2,
        2,
        &[4_096, 0, 0, 4_096, 0, 0, 4_096, -4_096, 0, 4_096, -2_048, 0],
    )
}

fn configurations(
    artifact: &MemoryCellArtifactV1,
) -> (SparseConfig, NeuronRuntimeConfigV1, Vec<u8>) {
    let generation = checked(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"fixture.numeric.encoder");
    let preprocessing = Digest32::of_bytes(b"fixture.numeric.preprocessing");
    let manifest = checked(serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.memory.native-model.v1", "model_id":"memory.fixture",
        "generation":1, "weights_sha256":artifact.digest().to_string(),
        "encoder_sha256":encoder.to_string(), "preprocessor_sha256":preprocessing.to_string(),
        "source_set_sha256":Digest32::of_bytes(b"fixture.source-cut").to_string(),
        "input_dimension":artifact.input_dimension(), "hidden_width":artifact.hidden_width(),
        "output_bits":artifact.output_bits()
    })));
    let native = SparseConfig {
        model_digest: artifact.head_digest(),
        normalization_digest: preprocessing,
        generation,
        width: artifact.output_width(),
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let config = NeuronRuntimeConfigV1 {
        config_id: checked(StableId::new("memory.config")),
        generation,
        model_id: checked(StableId::new("memory.fixture")),
        model_manifest_digest: Digest32::of_bytes(&manifest),
        encoder_digest: encoder,
        head_digest: artifact.head_digest(),
        weights_digest: artifact.digest(),
        tokenizer_digest: Digest32::of_bytes(b"fixture.no-tokenizer"),
        preprocessor_digest: preprocessing,
        quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest: Digest32::of_bytes(b"fixture.runtime"),
        device_digest: Digest32::of_bytes(b"fixture.device"),
        normalization_digest: preprocessing,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: artifact.input_dimension(),
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: Digest32::of_bytes(b"fixture.always-abstain"),
            ood_artifact_digest: Digest32::of_bytes(b"fixture.always-abstain"),
            generation,
            // Every integration tick is before this profile's valid window.
            valid_from_sequence: 100,
            expires_after_sequence: 101,
            zero_confidence_error_q24: 16 * Q24,
            maximum_in_domain_error_q24: 16 * Q24,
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
    (native, config, manifest)
}

#[test]
fn exact_integer_bits_and_negative_half_rounding() {
    let artifact = checked(MemoryCellArtifactV1::from_bytes(&artifact_bytes()));
    assert_eq!(
        checked(artifact.predict_q12(&[4_096, 0])),
        MemoryCellReadoutV1 {
            value: 1,
            logits_q24: vec![8_388_608, -16_777_216],
        }
    );
    assert_eq!(checked(artifact.predict_q12(&[0, 4_096])).value, 2);
    let half = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        1,
        1,
        1,
        &[2_048, 0, 1, 0],
    )));
    assert_eq!(
        checked(half.predict_q12(&[-1])),
        MemoryCellReadoutV1 {
            value: 1,
            logits_q24: vec![0]
        }
    );
    assert_eq!(
        checked(half.predict_q12(&[1])),
        MemoryCellReadoutV1 {
            value: 1,
            logits_q24: vec![1]
        }
    );
}

#[test]
fn malformed_shapes_trailing_payload_and_out_of_range_features_are_rejected() {
    let bytes = artifact_bytes();
    let mut trailing = bytes.clone();
    trailing.push(0);
    let mut inconsistent = bytes.clone();
    inconsistent[20] = 1;
    for payload in [&bytes[..23], trailing.as_slice(), inconsistent.as_slice()] {
        assert!(matches!(
            MemoryCellArtifactV1::from_bytes(payload),
            Err(MemoryCellModelError::InvalidArtifact)
        ));
    }
    let artifact = checked(MemoryCellArtifactV1::from_bytes(&bytes));
    assert_eq!(
        artifact.predict_q12(&[4_097, 0]),
        Err(MemoryCellModelError::InvalidInput)
    );
    assert_eq!(
        artifact.predict_q12(&[0]),
        Err(MemoryCellModelError::InvalidInput)
    );
    let wide = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        1, 1, 32, &[0; 66],
    )));
    assert_eq!(checked(wide.predict_q12(&[0])).value, u32::MAX);
}

#[test]
fn manifest_and_tensor_drift_do_not_bind_to_selected_model() {
    let bytes = artifact_bytes();
    let artifact = checked(MemoryCellArtifactV1::from_bytes(&bytes));
    let (_, config, manifest) = configurations(&artifact);
    let mut changed = bytes.clone();
    changed[24] ^= 1;
    assert!(matches!(
        MemoryCellModelPortV1::from_bytes(&changed, &manifest, &config),
        Err(MemoryCellModelError::BindingMismatch)
    ));
    let mut changed_manifest = manifest;
    changed_manifest.push(b' ');
    assert!(matches!(
        MemoryCellModelPortV1::from_bytes(&bytes, &changed_manifest, &config),
        Err(MemoryCellModelError::BindingMismatch)
    ));
}

struct Files(PathBuf);

impl Files {
    fn new() -> Self {
        let serial = SERIAL.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-memory-native-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&path));
        Self(path)
    }

    fn open(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.0.join(name)),
        )
    }
}

impl Drop for Files {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn input(sequence: u64, checkpoint: Digest32, x: [i64; 2]) -> NeuronTickInputV1 {
    NeuronTickInputV1 {
        tick_id: checked(StableId::new(format!("memory.tick.{sequence}"))),
        subject_id: checked(StableId::new("memory.subject")),
        logical_sequence: sequence,
        monotonic_time_micros: sequence * 1_000,
        checkpoint_digest: checkpoint,
        input_feature_digest: canonical_feature_vector_digest_v1(&x),
        feature_vector_q24: x.to_vec(),
        objective_digest: Digest32::of_bytes(b"memory.objective"),
        ndu_snapshot_digest: Digest32::of_bytes(b"memory.ndu"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

#[test]
fn actual_memory_port_commits_and_recovers_with_durable_independent_witness() {
    let files = Files::new();
    let bytes = artifact_bytes();
    let artifact = checked(MemoryCellArtifactV1::from_bytes(&bytes));
    let (native, config, manifest) = configurations(&artifact);
    let scope = JournalScope {
        scope_digest: checked(crate::runtime_types::subject_scope_digest(&checked(
            StableId::new("memory.subject"),
        ))),
        objective_digest: Digest32::of_bytes(b"memory.objective"),
    };
    let mut port = checked(MemoryCellModelPortV1::from_bytes(
        &bytes, &manifest, &config,
    ));
    let witness = checked(FileAnchorWitnessStore::open(
        files.open("witness"),
        scope,
        native.generation,
        /*max_records*/ 8,
    ));
    let mut owner = checked(NeuronRuntime::bootstrap(
        files.open("journal"),
        native.clone(),
        scope,
        /*max_records*/ 8,
        config.clone(),
        witness,
    ));
    let first = checked(owner.tick(&mut port, input(1, Digest32::ZERO, [Q24, 0])));
    assert_eq!(first.model_runtime.weights_digest, artifact.digest());
    assert!(first.tick.abstain);
    assert!(!first.signal.authority.grants_any());
    let anchor = checked(checked(owner.current_anchor()).ok_or("committed model read"));
    drop(owner);
    drop(port);
    let witness = checked(FileAnchorWitnessStore::open(
        files.open("witness"),
        scope,
        native.generation,
        /*max_records*/ 8,
    ));
    let mut owner = checked(NeuronRuntime::recover(
        files.open("journal"),
        native,
        scope,
        /*max_records*/ 8,
        config.clone(),
        anchor,
        witness,
    ));
    let mut port = checked(MemoryCellModelPortV1::from_bytes(
        &bytes, &manifest, &config,
    ));
    let second = checked(owner.tick(&mut port, input(2, anchor.checkpoint_digest, [0, Q24])));
    assert_eq!(second.tick.checkpoint_before, anchor.checkpoint_digest);
    assert_ne!(second.tick.checkpoint_after, anchor.checkpoint_digest);
    assert_eq!(
        checked(checked(owner.current_anchor()).ok_or("second model read")).sequence,
        2
    );
    let mut stale =
        checked(owner.model_request(&input(3, second.tick.checkpoint_after, [Q24, Q24])));
    stale.generation = checked(Generation::new(/*value*/ 2));
    assert_eq!(port.execute(&stale), Err(NeuronModelError::Rejected));
    let invalid = input(3, second.tick.checkpoint_after, [2 * Q24, 0]);
    assert_eq!(
        owner.tick(&mut port, invalid),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
    );
    assert_eq!(
        checked(checked(owner.current_anchor()).ok_or("unchanged anchor")).sequence,
        2
    );
}

#[test]
fn memory_head_edit_rejects_changed_dimensions_or_feature_map() {
    let source = checked(MemoryCellArtifactV1::from_bytes(&artifact_bytes()));
    let unchanged = checked(source.head_edit_bound(&source));
    assert_eq!(unchanged.source_weights_digest, source.digest());
    assert_eq!(unchanged.candidate_weights_digest, source.digest());
    assert_eq!(
        unchanged.quantization_digest,
        Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1)
    );
    assert_eq!(
        unchanged.drive_profile_digest,
        Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1)
    );
    assert_eq!(unchanged.raw_logit_delta_bound_q24, vec![0; 2]);
    assert_eq!(unchanged.drive_delta_bound_q24, vec![0; 5]);
    for (d, hidden, bits) in [(1_u16, 2_u16, 2_u16), (2, 1, 2), (2, 2, 1)] {
        let count = (usize::from(d) + 1) * usize::from(hidden)
            + (usize::from(hidden) + 1) * usize::from(bits);
        let candidate = checked(MemoryCellArtifactV1::from_bytes(&encoded(
            d,
            hidden,
            bits,
            &vec![0; count],
        )));
        assert_eq!(
            source.head_edit_bound(&candidate),
            Err(MemoryCellHeadEditErrorV1::DimensionsDiffer)
        );
    }
    let mut weights = source.weights.clone();
    weights[0] += 1;
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        2, 2, 2, &weights,
    )));
    assert_eq!(
        source.head_edit_bound(&candidate),
        Err(MemoryCellHeadEditErrorV1::FeatureMapChanged)
    );
}

#[test]
fn memory_head_edit_mixed_sign_and_bias_bounds_are_sharp() {
    let first = [4_096, 0, 0, 4_096, 0, 0];
    let source = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        2,
        2,
        2,
        &[first.as_slice(), &[0; 6]].concat(),
    )));
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        2,
        2,
        2,
        &[first.as_slice(), &[3, -5, -2, 7, 1, -3]].concat(),
    )));
    let bounds = checked(source.head_edit_bound(&candidate));
    assert_eq!(bounds.source_weights_digest, source.digest());
    assert_eq!(bounds.candidate_weights_digest, candidate.digest());
    assert_ne!(
        bounds.source_weights_digest,
        bounds.candidate_weights_digest
    );
    assert_eq!(bounds.raw_logit_delta_bound_q24, vec![6 * Q12, 15 * Q12]);
    assert_eq!(
        bounds.drive_delta_bound_q24,
        vec![6 * Q12, 15 * Q12, 0, 0, 0]
    );
    let before = checked(source.predict_q12(&[4_096, -4_096]));
    let after = checked(candidate.predict_q12(&[4_096, -4_096]));
    assert_eq!(before.logits_q24, vec![0, 0]);
    assert_eq!(after.logits_q24, vec![6 * Q12, -15 * Q12]);
    for (difference, bound) in after
        .logits_q24
        .iter()
        .zip(&bounds.raw_logit_delta_bound_q24)
    {
        assert_eq!(difference.abs(), *bound);
    }
}

#[test]
fn memory_head_edit_bound_contains_fixed_boundary_grid() {
    let source = checked(MemoryCellArtifactV1::from_bytes(&artifact_bytes()));
    let mut weights = source.weights.clone();
    weights[6..].copy_from_slice(&[i16::MAX, i16::MIN, -12_345, 22_222, 123, -321]);
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&encoded(
        2, 2, 2, &weights,
    )));
    let bound = checked(source.head_edit_bound(&candidate));
    let grid = [-4_096, -2_049, -1, 0, 1, 2_049, 4_096];
    let mut pairs = 0;
    for x in grid {
        for y in grid {
            let before = checked(source.predict_q12(&[x, y]));
            let after = checked(candidate.predict_q12(&[x, y]));
            for bit in 0..2 {
                let old = before.logits_q24[bit];
                let new = after.logits_q24[bit];
                assert!((new - old).abs() <= bound.raw_logit_delta_bound_q24[bit]);
                assert!(
                    (new.clamp(-8 * Q24, 8 * Q24) - old.clamp(-8 * Q24, 8 * Q24)).abs()
                        <= bound.drive_delta_bound_q24[bit]
                );
            }
            pairs += 1;
        }
    }
    assert_eq!(pairs, 49);
}

fn head_edit_actual_port(bytes: &[u8], features: &[i16]) -> NeuronModelOutputV1 {
    let files = Files::new();
    let artifact = checked(MemoryCellArtifactV1::from_bytes(bytes));
    let (native, config, manifest) = configurations(&artifact);
    let scope = JournalScope {
        scope_digest: checked(crate::runtime_types::subject_scope_digest(&checked(
            StableId::new("memory.subject"),
        ))),
        objective_digest: Digest32::of_bytes(b"memory.objective"),
    };
    let witness = checked(FileAnchorWitnessStore::open(
        files.open("witness"),
        scope,
        native.generation,
        /*max_records*/ 8,
    ));
    let owner = checked(NeuronRuntime::bootstrap(
        files.open("journal"),
        native,
        scope,
        /*max_records*/ 8,
        config.clone(),
        witness,
    ));
    let mut tick = input(1, Digest32::ZERO, [0, 0]);
    tick.feature_vector_q24 = features
        .iter()
        .map(|value| i64::from(*value) * Q12)
        .collect();
    tick.input_feature_digest = canonical_feature_vector_digest_v1(&tick.feature_vector_q24);
    let request = checked(owner.model_request(&tick));
    let mut port = checked(MemoryCellModelPortV1::from_bytes(bytes, &manifest, &config));
    checked(port.execute(&request))
}

#[test]
fn memory_head_edit_maximum_shape_and_real_port_saturation() {
    let first = (MAX_INPUTS + 1) * MAX_HIDDEN;
    let total = first + (MAX_HIDDEN + 1) * MAX_BITS;
    let mut old_weights = vec![0; total];
    old_weights[MAX_INPUTS * MAX_HIDDEN..first].fill(Q12 as i16);
    old_weights[first..].fill(i16::MIN);
    let mut new_weights = old_weights.clone();
    new_weights[first..].fill(i16::MAX);
    let old_bytes = encoded(
        MAX_INPUTS as u16,
        MAX_HIDDEN as u16,
        MAX_BITS as u16,
        &old_weights,
    );
    let new_bytes = encoded(
        MAX_INPUTS as u16,
        MAX_HIDDEN as u16,
        MAX_BITS as u16,
        &new_weights,
    );
    assert_eq!(old_bytes.len(), MAX_MEMORY_CELL_ARTIFACT_BYTES);
    let source = checked(MemoryCellArtifactV1::from_bytes(&old_bytes));
    let candidate = checked(MemoryCellArtifactV1::from_bytes(&new_bytes));
    let bound = checked(source.head_edit_bound(&candidate));
    assert_eq!(
        bound.raw_logit_delta_bound_q24,
        vec![275_142_144_000; MAX_BITS]
    );
    assert_eq!(bound.drive_delta_bound_q24, vec![16 * Q24; MAX_BITS]);
    let features = vec![0; MAX_INPUTS];
    let before = checked(source.predict_q12(&features));
    let after = checked(candidate.predict_q12(&features));
    for bit in 0..MAX_BITS {
        assert_eq!(
            after.logits_q24[bit] - before.logits_q24[bit],
            bound.raw_logit_delta_bound_q24[bit]
        );
    }
    let old_port = head_edit_actual_port(&old_bytes, &features);
    let new_port = head_edit_actual_port(&new_bytes, &features);
    assert_eq!(old_port.drive_q24, vec![-8 * Q24; MAX_BITS]);
    assert_eq!(new_port.drive_q24, vec![8 * Q24; MAX_BITS]);
    assert_eq!(old_port.prediction_q24, vec![0; MAX_BITS]);
    assert_eq!(new_port.prediction_q24, vec![0; MAX_BITS]);
    assert_eq!(old_port.runtime_receipt.weights_digest, source.digest());
    assert_eq!(new_port.runtime_receipt.weights_digest, candidate.digest());
}

#[test]
fn memory_head_edit_bit_stability_needs_a_strict_margin() {
    let artifact = |bias| {
        checked(MemoryCellArtifactV1::from_bytes(&encoded(
            1,
            1,
            1,
            &[4_096, 0, 0, bias],
        )))
    };
    let tie = artifact(0);
    let negative = artifact(-1);
    let bound = checked(tie.head_edit_bound(&negative));
    assert_eq!(bound.raw_logit_delta_bound_q24, vec![Q12]);
    assert_eq!(checked(tie.predict_q12(&[0])).value, 1);
    assert_eq!(checked(negative.predict_q12(&[0])).value, 0);
    for (old_bias, new_bias) in [(2, 1), (-2, -1)] {
        let source = artifact(old_bias);
        let candidate = artifact(new_bias);
        let bound = checked(source.head_edit_bound(&candidate));
        let old = checked(source.predict_q12(&[0]));
        let new = checked(candidate.predict_q12(&[0]));
        assert!(old.logits_q24[0].abs() > bound.raw_logit_delta_bound_q24[0]);
        assert_eq!(old.value, new.value);
    }
}

#[path = "memory_head_edit_tests.rs"]
mod edit_tests;
