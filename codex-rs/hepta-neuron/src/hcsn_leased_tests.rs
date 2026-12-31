use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

#[path = "hcsn_leased_golden_tests.rs"]
mod golden;
#[path = "hcsn_leased_owner_tests.rs"]
mod owner;
#[path = "hcsn_leased_smoke_tests.rs"]
mod smoke;

fn readout() -> Vec<f32> {
    (0..28)
        .flat_map(|r| (0..11).map(move |c| (((r * 7 + c * 5) % 17) as f32 - 8.0) / 64.0))
        .collect()
}

fn model() -> HcsnLeasedModelV1 {
    let input = checked(HcsnLeasedDenseV1::new(
        /*columns*/ 32,
        (0..4)
            .flat_map(|r| (0..32).map(move |c| (((r * 7 + c * 3) % 13) as f32 - 6.0) / 32.0))
            .collect(),
        (0..4).map(|r| (r as f32 - 1.0) / 32.0).collect(),
    ));
    let blocks = (0..2)
        .map(|layer| {
            let dense = |site| {
                let seed = layer * 4 + site + 1;
                checked(HcsnLeasedDenseV1::new(
                    /*columns*/ 4,
                    (0..4)
                        .flat_map(|r| {
                            (0..4).map(move |c| (((r * 5 + c * 3 + seed) % 11) as f32 - 5.0) / 64.0)
                        })
                        .collect(),
                    (0..4)
                        .map(|r| {
                            if site == 0 {
                                0.75 + (((r + layer) % 3) as f32 - 1.0) * 0.5
                            } else {
                                (((r + seed) % 7) as f32 - 3.0) / 16.0
                            }
                        })
                        .collect(),
                ))
            };
            HcsnLeasedBlockV1 {
                drive: dense(/*site*/ 0),
                time: dense(/*site*/ 1),
                gate: dense(/*site*/ 2),
                out: dense(/*site*/ 3),
            }
        })
        .collect();
    checked(HcsnLeasedModelV1::new(
        input,
        blocks,
        HcsnLeasedDynamicsV1 {
            dt_min: 0.05,
            dt_max: 1.0,
            rms_epsilon: 1e-6,
            initial_boundary: 0.5,
            initial_ready: 0.5,
            residual_scale: 0.5,
        },
        readout(),
        golden::RATES.map(f64::from_bits),
        golden::MEMORY_WEIGHTS.map(f64::from_bits),
        HcsnLeasedReceiptModeV1::LatestNumericSign,
    ))
}

fn config() -> HcsnLeasedConfigV1 {
    checked(HcsnLeasedConfigV1::new(
        model(),
        d("normalizer"),
        checked(Generation::new(/*value*/ 1)),
    ))
}

fn numeric(event: usize) -> [f64; 32] {
    let mut input = std::array::from_fn(|i| (((i * 3 + event * 5) % 17) as f64 - 8.0) / 8.0);
    input[0] = [0.0, 1.0, 0.0, -1.0, 0.0][event % 5];
    input
}

fn tick(sequence: u64, monotonic_micros: u64, event: usize) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        body_digest: d("body"),
        input_digest: d(&format!("input-{event}")),
        sequence,
        monotonic_micros,
        drive_q24: numeric(event).map(|v| (v * Q as f64) as i64).to_vec(),
        prediction_q24: vec![0; 32],
    }
}

#[test]
fn hcsn_leased_matches_pinned_python_full_state_and_probes() {
    let model = model();
    let mut state = model.initial();
    let mut maximum = 0.0_f64;
    let elapsed = [0.0, 1.0, 0.0, 0.125, 17.375];
    for (event, dt) in elapsed.into_iter().enumerate() {
        let result = checked(model.step_numeric32(&numeric(event), dt, &state));
        let actual = result
            .state
            .boundary_bits()
            .iter()
            .chain(result.state.ready_bits())
            .chain(result.state.memory_bits())
            .map(|&v| f64::from_bits(v))
            .chain(result.features.iter().copied())
            .chain(result.probes);
        let expected = golden::BOUNDARY[event]
            .iter()
            .chain(&golden::READY[event])
            .chain(&golden::MEMORY[event])
            .chain(&golden::FEATURES[event])
            .chain(&golden::PROBES[event]);
        for (index, (a, b)) in actual.zip(expected).enumerate() {
            let error = (a - b).abs();
            maximum = maximum.max(error);
            assert!(
                error <= 2e-12,
                "event {event} item {index}: error {error}, actual {a}, expected {b}"
            );
        }
        assert_eq!(result.state.cursor(), event as u64 + 1);
        state = result.state;
    }
    assert_eq!(state.receipt(), (-1, Some(3)));
    assert_eq!(state.physical_time(), 18.5);
    eprintln!(
        "hcsn_leased: 575 independent Python oracle F64 comparisons; max absolute error={maximum:e}"
    );
}

#[test]
fn hcsn_leased_equal_clock_advances_event_state_and_preserves_physical_memory() {
    let config = config();
    let (first, _) = checked(config.step(
        &tick(
            /*sequence*/ 1, /*monotonic_micros*/ 10, /*event*/ 0,
        ),
        /*previous*/ None,
    ));
    let (second, signal) = checked(config.step(
        &tick(
            /*sequence*/ 2, /*monotonic_micros*/ 10, /*event*/ 1,
        ),
        Some(&first),
    ));
    assert_ne!(first.state.boundary_bits(), second.state.boundary_bits());
    assert_eq!(first.state.memory_bits(), second.state.memory_bits());
    assert_eq!(second.state.physical_time(), 0.0);
    assert_eq!(
        (second.origin_micros(), second.monotonic_micros()),
        (10, 10)
    );
    let direct = checked(config.model.step_numeric32(
        &numeric(/*event*/ 1),
        /*elapsed_seconds*/ 0.0,
        &first.state,
    ));
    let expected: Vec<_> = direct
        .probes
        .iter()
        .chain(&direct.memory_levels)
        .map(|v| (v * Q as f64).round() as i64)
        .collect();
    assert_eq!(signal.activation_q24, expected);
    assert_eq!(second.state, direct.state);
}

#[test]
fn hcsn_leased_codec_retains_full_f64_state_and_rejects_malformed_payloads() {
    let config = config();
    let (first, _) = checked(config.step(
        &tick(
            /*sequence*/ 1, /*monotonic_micros*/ 100, /*event*/ 1,
        ),
        /*previous*/ None,
    ));
    let (second, _) = checked(config.step(
        &tick(
            /*sequence*/ 2, /*monotonic_micros*/ 1_000_100, /*event*/ 2,
        ),
        Some(&first),
    ));
    let encoded = second.encode();
    assert_eq!(encoded.len(), second.bounded_encoded_bytes());
    assert_eq!(
        checked(HcsnLeasedCheckpointV1::decode(&encoded, &config)),
        second
    );
    let next_tick = tick(
        /*sequence*/ 3, /*monotonic_micros*/ 1_125_100, /*event*/ 3,
    );
    let decoded = checked(HcsnLeasedCheckpointV1::decode(&encoded, &config));
    assert_eq!(
        config.step(&next_tick, Some(&decoded)),
        config.step(&next_tick, Some(&second))
    );
    for length in [0, 8, encoded.len() - 1] {
        assert!(HcsnLeasedCheckpointV1::decode(&encoded[..length], &config).is_err());
    }
    let mut trailing = encoded.clone();
    trailing.push(0);
    assert!(HcsnLeasedCheckpointV1::decode(&trailing, &config).is_err());
    for (offset, word) in [
        (288, u64::MAX),
        (296, f64::NAN.to_bits()),
        (248, u64::MAX),
        (264, (-1.0_f64).to_bits()),
        (272, 3),
    ] {
        let mut invalid = encoded.clone();
        invalid[offset..offset + 8].copy_from_slice(&word.to_be_bytes());
        let end = invalid.len() - 32;
        let checksum = Digest32::of_bytes(&invalid[..end]);
        invalid[end..].copy_from_slice(checksum.as_array());
        assert!(HcsnLeasedCheckpointV1::decode(&invalid, &config).is_err());
    }
    let mut corrupt = encoded;
    corrupt[300] ^= 1;
    assert!(HcsnLeasedCheckpointV1::decode(&corrupt, &config).is_err());
}

#[test]
fn hcsn_leased_rejects_clock_rollback_numeric_domain_and_profile_mismatch() {
    let config = config();
    let (first, _) = checked(config.step(
        &tick(
            /*sequence*/ 1, /*monotonic_micros*/ 100, /*event*/ 1,
        ),
        /*previous*/ None,
    ));
    for time in [99, 1_000_000_000_101] {
        assert!(
            config
                .step(&tick(/*sequence*/ 2, time, /*event*/ 2), Some(&first))
                .is_err()
        );
    }
    let mut invalid = tick(
        /*sequence*/ 2, /*monotonic_micros*/ 101, /*event*/ 2,
    );
    invalid.drive_q24[1] = Q + 1;
    assert!(config.step(&invalid, Some(&first)).is_err());
    invalid.drive_q24[1] = 0;
    invalid.drive_q24[0] = Q / 2;
    assert!(config.step(&invalid, Some(&first)).is_err());
    let changed = checked(HcsnLeasedConfigV1::new(
        config.model.clone(),
        d("other-normalization"),
        config.generation,
    ));
    assert!(HcsnLeasedCheckpointV1::decode(&first.encode(), &changed).is_err());
    let mut source = first;
    source.state.boundary[0] ^= 1;
    assert!(
        config
            .step(
                &tick(
                    /*sequence*/ 2, /*monotonic_micros*/ 101, /*event*/ 2
                ),
                Some(&source)
            )
            .is_err()
    );
}

#[test]
fn hcsn_leased_head_candidate_preserves_core_but_cannot_adopt_existing_owner_checkpoint() {
    let config = config();
    let (first, _) = checked(config.step(
        &tick(
            /*sequence*/ 1, /*monotonic_micros*/ 100, /*event*/ 1,
        ),
        /*previous*/ None,
    ));
    let mut weights = readout();
    weights[0] += 0.125;
    let candidate = checked(config.model.with_readout(weights));
    assert_eq!(candidate.core_digest(), config.model.core_digest());
    assert_ne!(candidate.digest(), config.model.digest());
    let old = checked(config.model.step_numeric32(
        &numeric(/*event*/ 2),
        /*elapsed_seconds*/ 1.0,
        &first.state,
    ));
    let new = checked(candidate.step_numeric32(
        &numeric(/*event*/ 2),
        /*elapsed_seconds*/ 1.0,
        &first.state,
    ));
    assert_eq!(old.state, new.state);
    assert_ne!(old.probes, new.probes);
    let next = checked(HcsnLeasedConfigV1::new(
        candidate,
        config.normalization_digest,
        checked(Generation::new(/*value*/ 2)),
    ));
    assert!(
        next.step(
            &tick(
                /*sequence*/ 2, /*monotonic_micros*/ 101, /*event*/ 2
            ),
            Some(&first)
        )
        .is_err()
    );
}

#[test]
fn hcsn_leased_rejects_readout_overflow_instead_of_clipping_or_publishing() {
    let original = config();
    let mut weights = readout();
    weights[10] = 100.0;
    let model = checked(original.model.with_readout(weights));
    let config = checked(HcsnLeasedConfigV1::new(
        model,
        original.normalization_digest,
        original.generation,
    ));
    assert!(
        config
            .step(
                &tick(
                    /*sequence*/ 1, /*monotonic_micros*/ 1, /*event*/ 0
                ),
                /*previous*/ None
            )
            .is_err()
    );
}
