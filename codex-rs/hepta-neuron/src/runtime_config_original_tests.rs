use super::*;
use pretty_assertions::assert_eq;

fn compare_original(config: &NeuronRuntimeConfigV1, native: &SparseConfig) {
    assert_eq!(
        config.validate_native(native),
        crate::runtime_types::config_original::validate(config, native),
        "config={config:?}, native={native:?}"
    );
}

#[test]
fn original_numeric_contract_keeps_dimension_budget_and_full_width_boundaries() {
    let native = native_config();
    let base = runtime_config(&native);
    for width in [0, 1, 4, 5, 6, 512, usize::MAX] {
        let mut config = base.clone();
        config.state_width = width;
        compare_original(&config, &native);
    }
    for features in [0, 1, 511, 512, 513, usize::MAX] {
        for modulators in [0, 1, 7, 8, 9, usize::MAX] {
            let mut config = base.clone();
            config.input_feature_dimension = features;
            config.modulator_dimension = modulators;
            compare_original(&config, &native);
        }
    }
    let values = [
        0,
        1,
        2,
        u64::MAX / 2,
        u64::MAX / 2 + 1,
        u64::MAX - 1,
        u64::MAX,
    ];
    for p95 in values {
        for p99 in values {
            let mut config = base.clone();
            config.resource_envelope.p95_latency_micros = p95;
            config.resource_envelope.p99_latency_micros = p99;
            compare_original(&config, &native);
        }
    }
    for allocation in values {
        for checkpoint in values {
            let mut config = base.clone();
            config.resource_envelope.transient_allocation_bytes = allocation;
            config.resource_envelope.checkpoint_bytes = checkpoint;
            compare_original(&config, &native);
        }
    }
    for amplification in [
        0,
        999_999,
        1_000_000,
        1_000_001,
        3_999_999,
        4_000_000,
        4_000_001,
        u32::MAX,
    ] {
        let mut config = base.clone();
        config.resource_envelope.write_amplification_ppm = amplification;
        compare_original(&config, &native);
    }
    let mut config = base;
    config.resource_envelope.p95_latency_micros = u64::MAX;
    config.resource_envelope.p99_latency_micros = u64::MAX;
    config.resource_envelope.transient_allocation_bytes = u64::MAX;
    config.resource_envelope.checkpoint_bytes = u64::MAX;
    compare_original(&config, &native);
    assert_eq!(config.validate_native(&native), Ok(()));
}

fn zero_digest(config: &mut NeuronRuntimeConfigV1, index: usize) {
    let digest = match index {
        0 => &mut config.model_manifest_digest,
        1 => &mut config.encoder_digest,
        2 => &mut config.head_digest,
        3 => &mut config.weights_digest,
        4 => &mut config.tokenizer_digest,
        5 => &mut config.preprocessor_digest,
        6 => &mut config.quantization_digest,
        7 => &mut config.runtime_digest,
        8 => &mut config.device_digest,
        9 => &mut config.normalization_digest,
        10 => &mut config.native_config_digest,
        _ => panic!("unknown fixture digest"),
    };
    *digest = Digest32::ZERO;
}

#[test]
fn original_config_error_precedence_keeps_digest_binding_native_and_calibration_order() {
    let native = native_config();
    let base = runtime_config(&native);
    let fields = [
        "model manifest",
        "encoder",
        "head",
        "weights",
        "tokenizer",
        "preprocessor",
        "quantization",
        "runtime",
        "device",
        "normalization",
        "native config",
    ];
    let mut invalid_native = native.clone();
    invalid_native.width = 0;
    for (first, field) in fields.into_iter().enumerate() {
        let mut config = base.clone();
        for index in first..fields.len() {
            zero_digest(&mut config, index);
        }
        config.input_feature_dimension = 0;
        config.calibration.calibration_artifact_digest = Digest32::ZERO;
        compare_original(&config, &invalid_native);
        assert_eq!(
            config.validate_native(&invalid_native),
            Err(NeuronRuntimeError::EmptyDigest(field))
        );
    }
    for binding in 0..3 {
        let mut config = base.clone();
        match binding {
            0 => config.generation = checked(Generation::new(2)),
            1 => config.head_digest = Digest32::of_bytes(b"foreign head"),
            _ => config.normalization_digest = Digest32::of_bytes(b"foreign normalization"),
        }
        config.input_feature_dimension = 0;
        config.calibration.calibration_artifact_digest = Digest32::ZERO;
        compare_original(&config, &invalid_native);
        assert_eq!(
            config.validate_native(&invalid_native),
            Err(NeuronRuntimeError::InvalidConfig)
        );
    }
    let mut config = base.clone();
    config.input_feature_dimension = 0;
    config.calibration.calibration_artifact_digest = Digest32::ZERO;
    for width in [0, usize::MAX] {
        invalid_native.width = width;
        compare_original(&config, &invalid_native);
        assert!(matches!(
            config.validate_native(&invalid_native),
            Err(NeuronRuntimeError::Journal(JournalError::Mechanism(_)))
        ));
    }
    config.native_config_digest = Digest32::of_bytes(b"foreign native configuration");
    compare_original(&config, &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::InvalidConfig)
    );
    config.native_config_digest = base.native_config_digest;
    compare_original(&config, &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::InvalidConfig)
    );
    config.input_feature_dimension = base.input_feature_dimension;
    compare_original(&config, &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::EmptyDigest("calibration artifact"))
    );
    config.calibration.calibration_artifact_digest = base.calibration.calibration_artifact_digest;
    config.calibration.ood_artifact_digest = Digest32::ZERO;
    compare_original(&config, &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::EmptyDigest("ood artifact"))
    );
    config.calibration.ood_artifact_digest = base.calibration.ood_artifact_digest;
    config.calibration.valid_from_sequence = 0;
    compare_original(&config, &native);
    assert_eq!(
        config.validate_native(&native),
        Err(NeuronRuntimeError::InvalidCalibration)
    );
}

#[test]
fn actual_bootstrap_validates_numeric_contract_before_journal_and_witness_access() {
    for variant in 0..11 {
        let fixture = Fixture::new();
        let native = native_config();
        let mut config = runtime_config(&native);
        match variant {
            0 => config.state_width = 0,
            1 => config.input_feature_dimension = 0,
            2 => config.input_feature_dimension = 513,
            3 => config.modulator_dimension = 0,
            4 => config.modulator_dimension = 9,
            5 => config.resource_envelope.p95_latency_micros = 0,
            6 => config.resource_envelope.p99_latency_micros = 999_999,
            7 => config.resource_envelope.transient_allocation_bytes = 0,
            8 => config.resource_envelope.checkpoint_bytes = 0,
            9 => config.resource_envelope.write_amplification_ppm = 999_999,
            _ => config.resource_envelope.write_amplification_ppm = 4_000_001,
        }
        config.calibration.calibration_artifact_digest = Digest32::ZERO;
        let expected = crate::runtime_types::config_original::validate(&config, &native);
        assert_eq!(expected, Err(NeuronRuntimeError::InvalidConfig));
        let bytes = b"preexisting journal";
        checked(fixture.file().write_all(bytes));
        let witness = MemoryWitness::default();
        witness.fail_current.store(true, Ordering::SeqCst);
        let actual = NeuronRuntime::bootstrap(
            fixture.file(),
            native,
            scope(),
            /*max_records*/ 16,
            config,
            witness.clone(),
        );
        assert_eq!(actual.err(), expected.err());
        assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes.to_vec());
        assert!(witness.fail_current.load(Ordering::SeqCst));
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
    }
    for features in [1, 512] {
        for modulators in [1, 8] {
            for amplification in [1_000_000, 4_000_000] {
                let fixture = Fixture::new();
                let native = native_config();
                let mut config = runtime_config(&native);
                config.input_feature_dimension = features;
                config.modulator_dimension = modulators;
                config.resource_envelope.p95_latency_micros = u64::MAX;
                config.resource_envelope.p99_latency_micros = u64::MAX;
                config.resource_envelope.transient_allocation_bytes = u64::MAX;
                config.resource_envelope.checkpoint_bytes = u64::MAX;
                config.resource_envelope.write_amplification_ppm = amplification;
                assert_eq!(
                    crate::runtime_types::config_original::validate(&config, &native),
                    Ok(())
                );
                let witness = MemoryWitness::default();
                let runtime = checked(NeuronRuntime::bootstrap(
                    fixture.file(),
                    native,
                    scope(),
                    /*max_records*/ 16,
                    config.clone(),
                    witness.clone(),
                ));
                assert_eq!(runtime.config, config);
                assert_eq!(checked(runtime.current_anchor()), None);
                assert_eq!(checked(witness.current()), None);
                assert_eq!(witness.cas_calls.load(Ordering::SeqCst), 0);
            }
        }
    }
}
