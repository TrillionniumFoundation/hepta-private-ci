use super::super::*;
use super::test_calls::invocation_count;
use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const FIXTURE: &str = include_str!("../../utils/hia-native/fixtures/phase_belief_oracle_v1.tsv");
const NUMERIC: &[u8] = include_bytes!("../fixtures/phase_belief_numeric_v1.json");
const TOLERANCE: f64 = 2.0e-11;

fn words<const N: usize>(text: &str) -> [u64; N] {
    assert_eq!(text.len(), N * 16);
    std::array::from_fn(|index| {
        let bytes = std::array::from_fn(|byte| {
            let offset = index * 16 + byte * 2;
            checked(u8::from_str_radix(&text[offset..offset + 2], 16))
        });
        u64::from_le_bytes(bytes)
    })
}

#[derive(Clone, Copy)]
enum Backend {
    Rust,
    Hia,
}

fn config(backend: Backend) -> PhaseBeliefConfigV1 {
    let parse = match backend {
        Backend::Hia => PhaseBeliefConfigV1::parse_numeric_hia,
        Backend::Rust => PhaseBeliefConfigV1::parse_numeric,
    };
    checked(parse(
        NUMERIC,
        d("normalization"),
        checked(Generation::new(/*value*/ 1)),
        d("runtime"),
        d("clock-epoch"),
    ))
}

fn tick(sequence: u64, time: u64, observation: [i64; 2]) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: time,
        drive_q24: vec![observation[0] * Q, observation[1] * Q, 0, 0],
        prediction_q24: vec![0; 4],
    }
}

#[test]
fn phase_native_179_compares_existing_rust_numerics_and_independent_oracle() {
    let mut count = 0;
    let mut maximum_rust_error = 0.0_f64;
    let mut maximum_oracle_error = 0.0_f64;
    let mut changed_words = 0;
    let before = invocation_count();
    for line in FIXTURE
        .lines()
        .filter(|line| !line.starts_with('#') && !line.is_empty())
    {
        let fields: Vec<_> = line.split('\t').collect();
        assert_eq!(fields.len(), 5);
        let input = words::<25>(fields[1]);
        let oracle = words::<9>(fields[2]).map(f64::from_bits);
        let numeric = NumericPhase {
            schema: "hepta.phase-belief.numeric.v1".to_owned(),
            rate_bits: input[4] as u32,
            emission_bits: std::array::from_fn(|s| {
                std::array::from_fn(|o| {
                    std::array::from_fn(|p| input[5 + s * 8 + o * 4 + p] as u32)
                })
            }),
            max_gap_micros: MAX_GAP,
            forecast_horizon_micros: input[24],
        };
        let prior = std::array::from_fn(|index| f64::from_bits(input[index]));
        let observations = [(input[21] as i64 - 1) * Q, (input[22] as i64 - 1) * Q];
        let actual = checked(evaluate(&numeric, prior, observations, input[23]));
        // These are the existing production Rust numerical functions, not a
        // copied reference implementation or a Python call substituting for HIA.
        let rate = f64::from(f32::from_bits(numeric.rate_bits));
        let mut unnormalized = checked(propagate(prior, rate, input[23]));
        for (sensor, &observation) in observations.iter().enumerate() {
            if observation != 0 {
                let row = numeric.emission_bits[sensor][usize::from(observation > 0)];
                for (p, bits) in unnormalized.iter_mut().zip(row) {
                    *p *= f64::from(f32::from_bits(bits));
                }
            }
        }
        let evidence: f64 = unnormalized.iter().sum();
        let posterior = checked(normalize(unnormalized));
        let forecast = checked(propagate(posterior, rate, numeric.forecast_horizon_micros));
        let expected = [
            posterior[0],
            posterior[1],
            posterior[2],
            posterior[3],
            evidence,
            forecast[0],
            forecast[1],
            forecast[2],
            forecast[3],
        ];
        for ((value, rust), oracle) in actual.into_iter().zip(expected).zip(oracle) {
            let rust_error = (value - rust).abs();
            let oracle_error = (value - oracle).abs();
            assert!(
                rust_error <= TOLERANCE && oracle_error <= TOLERANCE,
                "{}",
                fields[0]
            );
            maximum_rust_error = maximum_rust_error.max(rust_error);
            maximum_oracle_error = maximum_oracle_error.max(oracle_error);
        }
        let hia_bits = actual.map(f64::to_bits);
        let rust_bits = expected.map(f64::to_bits);
        let case_changed_words = hia_bits
            .iter()
            .zip(&rust_bits)
            .filter(|(hia, rust)| hia != rust)
            .count();
        changed_words += case_changed_words;
        println!(
            "HIA_PHASE_RUST_BITS {}",
            serde_json::json!({
                "case": fields[0], "hia_bits": hia_bits, "rust_bits": rust_bits,
                "different_words": case_changed_words, "cumulative_different_words": changed_words,
            })
        );
        count += 1;
    }
    assert_eq!((count, invocation_count() - before), (179, 179));
    println!(
        "HIA_PHASE_RUST_ORACLE cases={count} maximum_rust_error={maximum_rust_error:e} maximum_oracle_error={maximum_oracle_error:e} different_words={changed_words}"
    );
}

#[test]
fn phase_native_backend_identity_and_integer_clock_are_explicit() {
    let rust = config(Backend::Rust);
    let hia = config(Backend::Hia);
    assert_eq!(rust.model_digest(), hia.model_digest());
    assert_ne!(rust.digest(), hia.digest());
    let mut legacy = b"hepta.cell.phase-belief.poisson32-square.v1".to_vec();
    for value in [
        rust.model_digest,
        rust.normalization_digest,
        rust.runtime_digest,
        rust.clock_epoch,
    ] {
        legacy.extend_from_slice(value.as_array());
    }
    legacy.extend_from_slice(&rust.generation.get().to_be_bytes());
    assert_eq!(rust.digest(), Digest32::of_bytes(&legacy));
    let start = (1_u64 << 63) + 17;
    let before = invocation_count();
    let (first, first_signal) = checked(hia.step(&tick(1, start, [1, 0]), None));
    assert_eq!(invocation_count() - before, 1);
    let (rust_first, rust_signal) = checked(rust.step(&tick(1, start, [1, 0]), None));
    assert_eq!(first_signal, rust_signal);
    let (next, signal) = checked(hia.step(&tick(2, start + 1, [0, -1]), Some(&first)));
    let (rust_next, rust_signal) =
        checked(rust.step(&tick(2, start + 1, [0, -1]), Some(&rust_first)));
    assert_eq!(invocation_count() - before, 2);
    assert_eq!(next.monotonic_micros(), start + 1);
    assert_eq!(signal, rust_signal);
    for (hia, rust) in next
        .probabilities()
        .into_iter()
        .zip(rust_next.probabilities())
    {
        assert!((hia - rust).abs() <= TOLERANCE);
    }
    let before = invocation_count();
    assert!(
        hia.step(&tick(2, start + 1, [0, 0]), Some(&rust_first))
            .is_err()
    );
    assert!(
        rust.step(&tick(2, start + 1, [0, 0]), Some(&first))
            .is_err()
    );
    let mut wrong_build = hia.clone();
    wrong_build.numerical_backend = NumericalBackend::HiaP32B3 {
        build_seal: d("not-admitted-archive"),
    };
    assert!(wrong_build.step(&tick(1, start, [0, 0]), None).is_err());
    // Synthetic private-state corruption: not a claim that legitimate updates
    // can create this state. HIA rejects the upper-bound breach, without clamp.
    let mut corrupted = first;
    corrupted.probability_bits = [1.0000000000000002_f64.to_bits(), 0, 0, 0];
    corrupted.digest = corrupted.calculate_digest();
    assert!(
        hia.step(&tick(2, start + 1, [0, 0]), Some(&corrupted))
            .is_err()
    );
    assert_eq!(invocation_count(), before);
}

#[test]
fn phase_native_decoder_rejects_failed_or_malformed_results_without_fallback() {
    let before = invocation_count();
    let output = [0_u8; 72];
    for result in [
        Ok(0),
        Ok(71),
        Ok(73),
        Err(NativeAbiError::InvalidRequest),
        Err(NativeAbiError::InvalidResult(0xffff_fffc)),
    ] {
        assert!(decode(result, &output).is_err());
    }
    assert!(decode(Ok(72), &output).is_err());
    let valid = [0.25_f64, 0.25, 0.25, 0.25, 0.5, 0.25, 0.25, 0.25, 0.25];
    for (index, value) in [
        (0, f64::NAN),
        (0, -0.0),
        (4, 0.0),
        (4, f64::INFINITY),
        (5, 1.0000000000000002),
    ] {
        let mut values = valid;
        values[index] = value;
        let mut bytes = [0_u8; 72];
        for (chunk, value) in bytes.chunks_exact_mut(8).zip(values) {
            chunk.copy_from_slice(&value.to_le_bytes());
        }
        assert!(decode(Ok(72), &bytes).is_err());
    }
    // This test injects decoder results only; it makes no native execution claim.
    assert_eq!(invocation_count(), before);
}
