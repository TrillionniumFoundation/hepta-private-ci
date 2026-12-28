use super::*;
use pretty_assertions::assert_eq;

fn compare_profile(profile: NeuronCalibrationProfileV1, native: &SparseConfig) {
    let expected =
        crate::runtime_types::calibration_profile_original::validate(&profile, native.generation);
    let mut config = runtime_config(native);
    config.calibration = profile;
    assert_eq!(
        config.validate_native(native),
        expected,
        "config={config:?}"
    );
}

#[test]
fn calibration_profile_keeps_signed_unsigned_and_pair_boundaries() {
    let native = native_config();
    let base = runtime_config(&native).calibration;
    for value in [1, 2, u64::MAX] {
        let mut profile = base.clone();
        profile.generation = checked(Generation::new(value));
        compare_profile(profile, &native);
    }
    for start in [0, 1, 2, 1 << 63, u64::MAX] {
        for end in [0, 1, 2, 1 << 63, u64::MAX] {
            let mut profile = base.clone();
            profile.valid_from_sequence = start;
            profile.expires_after_sequence = end;
            compare_profile(profile, &native);
        }
    }
    let errors = [i64::MIN, -1, 0, 1, 16 * Q - 1, 16 * Q, 16 * Q + 1, i64::MAX];
    for zero in errors {
        for maximum in errors {
            let mut profile = base.clone();
            profile.zero_confidence_error_q24 = zero;
            profile.maximum_in_domain_error_q24 = maximum;
            compare_profile(profile, &native);
        }
    }
    for value in [0, 1, 999_999, 1_000_000, 1_000_001, u32::MAX] {
        for field in 0..8 {
            let mut profile = base.clone();
            match field {
                0 => profile.minimum_confidence_ppm = value,
                1 => profile.maximum_ood_ppm = value,
                2 => profile.minimum_active_ppm = value,
                3 => profile.maximum_active_ppm = value,
                4 => profile.measured_ece_ppm = value,
                5 => profile.maximum_ece_ppm = value,
                6 => profile.measured_false_acceptance_ppm = value,
                7 => profile.maximum_false_acceptance_ppm = value,
                _ => unreachable!("fixture field is bounded"),
            }
            compare_profile(profile, &native);
        }
    }
    for low in [0, 1, 1_000_000, 1_000_001, u32::MAX] {
        for high in [0, 1, 1_000_000, 1_000_001, u32::MAX] {
            let mut profile = base.clone();
            profile.minimum_active_ppm = low;
            profile.maximum_active_ppm = high;
            compare_profile(profile, &native);
            let mut profile = base.clone();
            profile.measured_ece_ppm = low;
            profile.maximum_ece_ppm = high;
            compare_profile(profile, &native);
            let mut profile = base.clone();
            profile.measured_false_acceptance_ppm = low;
            profile.maximum_false_acceptance_ppm = high;
            compare_profile(profile, &native);
        }
    }
    for projection in [0, 1, u32::MAX] {
        let mut config = runtime_config(&native);
        config.calibration.maximum_projection_count = projection;
        compare_profile(config.calibration.clone(), &native);
        assert_eq!(config.validate_native(&native), Ok(()));
    }
}

#[test]
fn calibration_profile_keeps_digest_priority_over_numeric_refusal() {
    let native = native_config();
    let mut config = runtime_config(&native);
    config.calibration.calibration_artifact_digest = Digest32::ZERO;
    config.calibration.ood_artifact_digest = Digest32::ZERO;
    config.calibration.valid_from_sequence = 0;
    compare_profile(config.calibration.clone(), &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::EmptyDigest("calibration artifact"))
    );
    config.calibration.calibration_artifact_digest = Digest32::of_bytes(b"calibration");
    compare_profile(config.calibration.clone(), &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::EmptyDigest("ood artifact"))
    );
    config.calibration.ood_artifact_digest = Digest32::of_bytes(b"ood");
    compare_profile(config.calibration.clone(), &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::InvalidCalibration)
    );
}

#[test]
fn actual_bootstrap_and_recovery_refuse_bad_calibration_before_state_access() {
    for variant in 0..15 {
        let fixture = Fixture::new();
        let native = native_config();
        let mut config = runtime_config(&native);
        match variant {
            0 => config.calibration.calibration_artifact_digest = Digest32::ZERO,
            1 => config.calibration.ood_artifact_digest = Digest32::ZERO,
            2 => config.calibration.generation = checked(Generation::new(/*value*/ 2)),
            3 => config.calibration.valid_from_sequence = 0,
            4 => config.calibration.expires_after_sequence = 0,
            5 => config.calibration.zero_confidence_error_q24 = 0,
            6 => config.calibration.maximum_in_domain_error_q24 = -1,
            7 => config.calibration.minimum_confidence_ppm = 1_000_001,
            8 => config.calibration.maximum_ood_ppm = 1_000_001,
            9 => config.calibration.minimum_active_ppm = 300_001,
            10 => config.calibration.maximum_active_ppm = 1_000_001,
            11 => config.calibration.measured_ece_ppm = 50_001,
            12 => config.calibration.maximum_ece_ppm = 1_000_001,
            13 => config.calibration.measured_false_acceptance_ppm = 20_001,
            14 => config.calibration.maximum_false_acceptance_ppm = 1_000_001,
            _ => unreachable!("fixture variant is bounded"),
        }
        let expected = crate::runtime_types::calibration_profile_original::validate(
            &config.calibration,
            native.generation,
        );
        assert!(expected.is_err());
        let bytes = b"existing journal stays untouched";
        checked(fixture.file().write_all(bytes));
        let witness = MemoryWitness::default();
        witness.fail_current.store(true, Ordering::SeqCst);
        let bootstrap = NeuronRuntime::bootstrap(
            fixture.file(),
            native.clone(),
            scope(),
            /*max_records*/ 16,
            config.clone(),
            witness.clone(),
        );
        assert_eq!(bootstrap.as_ref().err(), expected.as_ref().err());
        drop(bootstrap);
        let recovered = NeuronRuntime::recover(
            fixture.file(),
            native,
            scope(),
            /*max_records*/ 16,
            config,
            JournalAnchor {
                sequence: 1,
                checkpoint_digest: Digest32::of_bytes(b"anchor"),
            },
            witness.clone(),
        );
        assert_eq!(recovered.as_ref().err(), expected.as_ref().err());
        drop(recovered);
        assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes.to_vec());
        assert!(witness.fail_current.load(Ordering::SeqCst));
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
    }
}
