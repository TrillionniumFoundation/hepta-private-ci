use super::*;
use pretty_assertions::assert_eq;

fn compare_tick_input(value: &NeuronTickInputV1) {
    let expected = crate::runtime_types::tick_input_original::validate_tick_input(value);
    assert_eq!(
        crate::runtime_types::validate_tick_input(value),
        expected,
        "tick={value:?}"
    );
    match expected {
        Ok(()) => assert!(value.semantic_digest().is_ok()),
        Err(error) => assert_eq!(value.semantic_digest(), Err(error)),
    }
}

fn invalid_tick_variant(variant: usize) -> NeuronTickInputV1 {
    let mut value = input(1, Digest32::ZERO);
    value.input_feature_digest = Digest32::of_bytes(b"wrong-feature-digest");
    match variant {
        0 => value.logical_sequence = 0,
        1 => value.monotonic_time_micros = 0,
        2 => value.feature_vector_q24.clear(),
        3 => value.feature_vector_q24 = vec![0; 513],
        4 => value.feature_vector_q24[0] = i64::MIN,
        5 => value.feature_vector_q24[2] = 8 * Q + 1,
        6 => value.objective_digest = Digest32::ZERO,
        7 => value.ndu_snapshot_digest = Digest32::ZERO,
        8 => value.modulator_digest = Some(Digest32::ZERO),
        9 => value.checkpoint_digest = Digest32::of_bytes(b"nonzero-first-checkpoint"),
        10 => value.logical_sequence = 2,
        _ => unreachable!("bounded invalid fixture index"),
    }
    value
}

#[test]
fn tick_input_preserves_invalid_input_before_feature_digest_error() {
    for variant in 0..11 {
        let value = invalid_tick_variant(variant);
        compare_tick_input(&value);
        assert_eq!(
            crate::runtime_types::validate_tick_input(&value),
            Err(NeuronRuntimeError::InvalidInput)
        );
    }
    let mut value = input(1, Digest32::ZERO);
    value.input_feature_digest = Digest32::of_bytes(b"wrong-feature-digest");
    compare_tick_input(&value);
    assert_eq!(
        crate::runtime_types::validate_tick_input(&value),
        Err(NeuronRuntimeError::FeatureDigestMismatch)
    );
    value.input_feature_digest = canonical_feature_vector_digest_v1(&value.feature_vector_q24);
    compare_tick_input(&value);
    assert_eq!(crate::runtime_types::validate_tick_input(&value), Ok(()));
}

#[test]
fn actual_runtime_tick_refuses_invalid_input_before_model_and_commit() {
    let fixture = Fixture::new();
    let native = native_config();
    let config = runtime_config(&native);
    let witness = MemoryWitness::default();
    let mut runtime = checked(NeuronRuntime::bootstrap(
        fixture.file(),
        native,
        scope(),
        /*max_records*/ 16,
        config,
        witness.clone(),
    ));
    let before = checked(fs::read(fixture.0.join("journal")));
    let before_anchor = checked(runtime.current_anchor());
    let before_witness = checked(witness.current());
    let before_cas = witness.cas_calls.load(Ordering::SeqCst);
    let mut model = FakeModel::new();
    for variant in 0..11 {
        let value = invalid_tick_variant(variant);
        let expected = crate::runtime_types::tick_input_original::validate_tick_input(&value);
        assert_eq!(runtime.tick(&mut model, value).map(|_| ()), expected);
        assert_eq!(model.calls, 0);
        assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
        assert_eq!(checked(runtime.current_anchor()), before_anchor);
        assert_eq!(checked(witness.current()), before_witness);
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), before_cas);
    }
    let first = checked(runtime.tick(&mut model, input(1, Digest32::ZERO)));
    assert_eq!(model.calls, 1);
    assert!(!first.tick.checkpoint_after.is_zero());
    assert_eq!(
        checked(runtime.current_anchor())
            .expect("first commit")
            .sequence,
        1
    );
}

#[test]
fn tick_input_keeps_original_unsigned_signed_and_optional_boundaries() {
    let base = input(1, Digest32::ZERO);
    let checkpoint = Digest32::of_bytes(b"existing-checkpoint");
    let modulator = Digest32::of_bytes(b"existing-modulator");
    for sequence in [0, 1, 2, u64::MAX] {
        for clock in [0, 1, u64::MAX] {
            for checkpoint_digest in [Digest32::ZERO, checkpoint] {
                for modulator_digest in [None, Some(Digest32::ZERO), Some(modulator)] {
                    for body_generation in [None, Some(0), Some(1), Some(u64::MAX)] {
                        let mut value = base.clone();
                        value.logical_sequence = sequence;
                        value.monotonic_time_micros = clock;
                        value.checkpoint_digest = checkpoint_digest;
                        value.modulator_digest = modulator_digest;
                        value.body_generation = body_generation;
                        compare_tick_input(&value);
                    }
                }
            }
        }
    }
    for count in [0, 1, 3, 511, 512, 513, 4096] {
        for last in [
            i64::MIN,
            -8 * Q - 1,
            -8 * Q,
            -1,
            0,
            1,
            8 * Q,
            8 * Q + 1,
            i64::MAX,
        ] {
            let mut value = base.clone();
            value.feature_vector_q24 = vec![0; count];
            if let Some(slot) = value.feature_vector_q24.last_mut() {
                *slot = last;
            }
            value.input_feature_digest =
                canonical_feature_vector_digest_v1(&value.feature_vector_q24);
            compare_tick_input(&value);
        }
    }
    let mut value = base;
    value.feature_vector_q24 = vec![0; 512];
    for index in 0..512 {
        value.feature_vector_q24[index] = if index % 2 == 0 {
            8 * Q + 1
        } else {
            -8 * Q - 1
        };
        value.input_feature_digest = canonical_feature_vector_digest_v1(&value.feature_vector_q24);
        compare_tick_input(&value);
        value.feature_vector_q24[index] = 0;
    }
}
