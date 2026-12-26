//! One admitted HMCELL3 per local process. No vote history at prediction time.
#![forbid(unsafe_code)]
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::io::{BufRead, Write};

// Test calibration fields match the earlier local fixture. They do not select actions.
const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn configuration(
    a: &MemoryCellArtifactV1,
    pin: Digest32,
    generation: u64,
) -> NeuronRuntimeConfigV1 {
    let native = SparseConfig {
        model_digest: a.head_digest(),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(generation)),
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("q12-continuation"),
        model_manifest_digest: pin,
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: a.digest(),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 5,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 64,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 2_000_000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    runtime
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
enum Open {
    Edit {
        weights: Vec<u8>,
        examples: Vec<(u8, i8)>,
    },
    Load {
        weights: Vec<u8>,
        manifest: String,
        pin: String,
        generation: u64,
        source: String,
    },
}
fn input_for(x: u8) -> [i16; 5] {
    assert!(x < 32);
    std::array::from_fn(|i| if x & (1u8 << i) != 0 { 4096 } else { 0 })
}
fn load(raw: &[u8]) -> MemoryCellArtifactV1 {
    let a = checked(MemoryCellArtifactV1::from_bytes(raw));
    assert_eq!(a.input_dimension(), 5);
    assert!(matches!(a.hidden_width(), 2 | 5));
    assert_eq!(a.output_bits(), 1);
    a
}
fn edit(mut raw: Vec<u8>, examples: &[(u8, i8)]) -> serde_json::Value {
    let old = load(&raw);
    assert_eq!(old.hidden_width(), 2);
    assert_eq!(examples.len(), 7);
    let word = |n| {
        let i: usize = 24 + 2 * n;
        f64::from(i16::from_le_bytes([raw[i], raw[i + 1]])) / 4096.0
    };
    let binding = WeightEditBindingV1 {
        checkpoint: old.digest(),
        encoder: d("encoder"),
        state_schema: d("HMCELL3-5x2x1"),
        decoder: d("q24-affine-continuation-nonnegative-D"),
        objective: d("centered-next-call-v1"),
    };
    let head = FrozenAffineHeadV1 {
        binding: binding.clone(),
        groups: vec![WeightOutputGroupV1 {
            target: WeightTargetV1::ContinuationQ,
            decoder: WeightDecoderV1::Affine,
            width: 1,
        }],
        feature_width: 2,
        parameters: (12..15).map(word).collect(),
    };
    let mut rows = Vec::new();
    for (index, (x, sign)) in examples.iter().copied().enumerate() {
        assert!(matches!(sign, -1 | 1));
        let target = f64::from(sign) * 0.25;
        let input = input_for(x);
        let features = (0..2)
            .map(|i| {
                let value = word(10 + i)
                    + input
                        .iter()
                        .enumerate()
                        .map(|(j, y)| f64::from(*y) * word(j * 2 + i) / 4096.0)
                        .sum::<f64>();
                value.clamp(-1.0, 1.0)
            })
            .collect();
        let goal = if index == 6 {
            assert_eq!(x.count_ones(), 2);
            AffineEditGoalV1::ReplaceOutputs(vec![target])
        } else {
            assert_eq!(x, if index == 0 { 0 } else { 1u8 << (index - 1) });
            assert_eq!(
                checked(old.predict_q12(&input)).logits_q24[0],
                i64::from(sign) * (Q / 4)
            );
            AffineEditGoalV1::PreserveOutputs
        };
        rows.push(AffineEditConstraintV1 {
            binding: binding.clone(),
            features,
            goal,
        });
    }
    let result = checked(compile_affine_weight_edit_v1(&head, &rows, 1.0));
    assert_eq!(result.rank, 3);
    assert!(result.maximum_output_residual <= 1.0e-10);
    let mut displacement = 0;
    for (pair, param) in raw[48..].chunks_exact_mut(2).zip(&result.parameters) {
        let q = (*param * 4096.0).round();
        assert!((-32768.0..=32767.0).contains(&q));
        let new = q as i16;
        let old = i16::from_le_bytes([pair[0], pair[1]]);
        let delta = i64::from(new) - i64::from(old);
        displacement += delta * delta;
        pair.copy_from_slice(&new.to_le_bytes());
    }
    assert!(displacement <= 4096 * 4096);
    let current = load(&raw);
    for &(x, sign) in examples {
        assert_eq!(
            checked(current.predict_q12(&input_for(x))).logits_q24[0],
            i64::from(sign) * (Q / 4)
        );
    }
    json!({"weights":raw,"rank":result.rank,"delta_sq":displacement})
}
fn predict(
    config: &NeuronRuntimeConfigV1,
    backend: &mut MemoryCellModelPortV1,
    x: u8,
) -> serde_json::Value {
    let input = input_for(x);
    let feature_vector_q24: Vec<_> = input.iter().map(|v| i64::from(*v) * 4096).collect();
    let job = NeuronModelRequestV1 {
        request_id: id("read"),
        config_id: config.config_id.clone(),
        generation: config.generation,
        model_id: config.model_id.clone(),
        encoder_digest: config.encoder_digest,
        head_digest: config.head_digest,
        weights_digest: config.weights_digest,
        input_digest: canonical_feature_vector_digest_v1(&feature_vector_q24),
        feature_vector_q24,
        expected_output_width: 5,
    };
    let output = checked(backend.execute(&job));
    let value = checked(backend.predict_q12(&input));
    assert_eq!(output.drive_q24[0], value.logits_q24[0]);
    assert_eq!(output.drive_q24[1..], [0; 4]);
    assert_eq!(output.head_digest, config.head_digest);
    assert_eq!(output.runtime_receipt.weights_digest, config.weights_digest);
    assert_eq!(
        output.runtime_receipt.model_manifest_digest,
        config.model_manifest_digest
    );
    assert_eq!(value.value, u32::from(output.drive_q24[0] >= 0));
    json!({"q24":output.drive_q24[0],"bit":value.value,"resident":output.runtime_receipt.resident_bytes})
}
fn answer(out: &mut impl Write, value: serde_json::Value) {
    checked(serde_json::to_writer(&mut *out, &value));
    checked(out.write_all(b"\n"));
    checked(out.flush());
}
fn main() {
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut line = Vec::new();
    checked(input.read_until(b'\n', &mut line));
    assert!(line.len() <= 4096);
    match checked(serde_json::from_slice(&line)) {
        Open::Edit { weights, examples } => answer(&mut output, edit(weights, &examples)),
        Open::Load {
            weights,
            manifest,
            pin,
            generation,
            source,
        } => {
            let parsed = load(&weights);
            let config = configuration(&parsed, checked(pin.parse()), generation);
            let mut backend = checked(MemoryCellModelPortV1::from_bytes(
                &weights,
                manifest.as_bytes(),
                &config,
            ));
            assert_eq!(
                backend.source_set_digest(),
                checked(source.parse::<Digest32>())
            );
            answer(&mut output, json!(generation));
            for _ in 0..64 {
                line.clear();
                if checked(input.read_until(b'\n', &mut line)) == 0 {
                    return;
                }
                assert!(line.len() <= 64);
                let (revision, x): (u64, u8) = checked(serde_json::from_slice(&line));
                assert_eq!(revision, generation);
                answer(&mut output, predict(&config, &mut backend, x));
            }
        }
    }
}
