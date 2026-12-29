use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

fn config() -> HcsnRenewalConfigV1 {
    HcsnRenewalConfigV1 {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        encoder_digest: d("hcsn-coefficient-encoder"),
        coefficient_profile_digest: d("host-coefficients-v1"),
        hia_core_digest: d("hia-core"),
        hia_elf_digest: d("hia-elf"),
        readout_contract_digest: d("state20-readout"),
        generation: checked(Generation::new(/*value*/ 1)),
        clock_origin_micros: 1,
    }
}

fn payload(config: &HcsnRenewalConfigV1, interval_micros: u64) -> HcsnRenewalTickV1 {
    HcsnRenewalTickV1 {
        config_digest: checked(config.digest()),
        observation_digest: d("event"),
        interval_micros,
        renewal_q24: [[Q / 2, Q / 8, Q / 8, Q / 2, Q / 4]; 4],
        decay_q24: [Q / 2; 12],
        source_q24: [Q, Q / 2, Q / 4, 0],
        prediction_q24: [0; 20],
    }
}

fn transport(payload: &HcsnRenewalTickV1, sequence: u64, time: u64) -> CellKernelTickV1 {
    let encoded = checked(payload.encode());
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("bundle"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: time,
        drive_q24: encoded.drive_q24,
        prediction_q24: encoded.prediction_q24,
    }
}

#[test]
fn codec_and_transition_preserve_exact_state_and_true_signal() {
    let config = config();
    let payload = payload(&config, /*interval_micros*/ 9);
    assert_eq!(
        checked(HcsnRenewalTickV1::decode(&checked(payload.encode()))),
        payload
    );
    let (checkpoint, signal) =
        checked(config.step(&transport(&payload, /*sequence*/ 1, /*time*/ 10), None));
    let expected = [
        5 * Q / 16,
        5 * Q / 16,
        5 * Q / 16,
        5 * Q / 16,
        Q / 2,
        Q / 2,
        Q / 2,
        Q / 2,
        Q / 2,
        Q / 2,
        Q / 2,
        Q / 4,
        Q / 4,
        Q / 4,
        Q / 8,
        Q / 8,
        Q / 8,
        0,
        0,
        0,
    ];
    assert_eq!(checkpoint.state_q24(), &expected);
    assert_eq!(
        signal,
        CellKernelSignalV1 {
            activation_q24: expected.to_vec(),
            active_fraction_ppm: 0,
            prediction_error_q24: expected.iter().sum::<i64>() / 20,
            projection_count: 0
        }
    );
    assert!(matches!(
        checkpoint.into_sparse_checkpoint(),
        Err(CellExecutionError::IncompatibleBundle)
    ));
}

#[test]
fn malformed_transport_and_unbounded_arithmetic_are_rejected() {
    let original = checked(payload(&config(), /*interval_micros*/ 1).encode());
    for (index, value) in [
        (0, 0),
        (1, 2),
        (2, 65_536),
        (38, i64::MAX),
        (39, -1),
        (40, Q),
        (58, Q + 1),
    ] {
        let mut corrupt = original.clone();
        corrupt.drive_q24[index] = value;
        assert!(HcsnRenewalTickV1::decode(&corrupt).is_err());
    }
    let mut corrupt = original.clone();
    corrupt.prediction_q24[20] = 1;
    assert!(HcsnRenewalTickV1::decode(&corrupt).is_err());
    corrupt = original;
    corrupt.drive_q24.clear();
    assert!(HcsnRenewalTickV1::decode(&corrupt).is_err());
    assert!(payload(&config(), /*interval_micros*/ 0).encode().is_err());
    assert!(
        payload(&config(), /*interval_micros*/ 3_600_000_001)
            .encode()
            .is_err()
    );
    assert!(q24_sum(&[(i64::MAX, i64::MAX); 3]).is_err());
}

#[test]
fn lineage_generation_clock_and_checkpoint_corruption_fail_closed() {
    let config = config();
    let first = transport(
        &payload(&config, /*interval_micros*/ 9),
        /*sequence*/ 1,
        /*time*/ 10,
    );
    let (prior, _) = checked(config.step(&first, None));
    let next = transport(
        &payload(&config, /*interval_micros*/ 10),
        /*sequence*/ 2,
        /*time*/ 20,
    );
    for field in 0..8 {
        let mut bad = next.clone();
        match field {
            0 => bad.scope_digest = d("other"),
            1 => bad.objective_digest = d("other"),
            2 => bad.body_digest = d("other"),
            3 => bad.sequence = 1,
            4 => bad.sequence = 3,
            5 => bad.monotonic_micros = 9,
            6 => bad.monotonic_micros = 21,
            7 => bad.ndu_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert!(config.step(&bad, Some(&prior)).is_err());
    }
    let mut changed = config.clone();
    changed.generation = checked(Generation::new(/*value*/ 2));
    assert!(changed.step(&next, Some(&prior)).is_err());
    for changed in [
        HcsnRenewalConfigV1 {
            model_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            normalization_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            encoder_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            coefficient_profile_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            hia_core_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            hia_elf_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            readout_contract_digest: d("other"),
            ..config.clone()
        },
        HcsnRenewalConfigV1 {
            clock_origin_micros: 2,
            ..config
        },
    ] {
        assert!(changed.step(&next, Some(&prior)).is_err());
    }
    for field in 0..4 {
        let mut corrupt = prior.clone();
        match field {
            0 => corrupt.digest = d("other"),
            1 => corrupt.state_q24[0] = Q + 1,
            2 => corrupt.sequence = u64::MAX,
            3 => corrupt.predecessor = d("other"),
            _ => unreachable!(),
        }
        if field != 0 {
            corrupt.digest = corrupt.calculate_digest();
        }
        assert!(config.step(&next, Some(&corrupt)).is_err());
    }
    let mut zero = payload(&config, /*interval_micros*/ 0);
    zero.renewal_q24 = [[Q, 0, 0, Q, 0]; 4];
    zero.decay_q24 = [Q; 12];
    let (same, _) =
        checked(config.step(&transport(&zero, /*sequence*/ 2, /*time*/ 10), Some(&prior)));
    assert_eq!(same.state_q24(), prior.state_q24());
    assert_ne!(same.digest(), prior.digest());
    assert_eq!(same.sequence(), 2);
}

#[path = "hcsn_renewal_native_tests.rs"]
mod native;
