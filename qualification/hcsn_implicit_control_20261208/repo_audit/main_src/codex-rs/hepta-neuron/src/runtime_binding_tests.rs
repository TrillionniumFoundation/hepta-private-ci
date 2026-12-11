use super::*;

use pretty_assertions::assert_eq;

use crate::NeuronRuntimeBindingErrorV2;
use crate::NeuronRuntimeBindingV2;
use crate::runtime_binding::RuntimeBindingRecordV2;

fn binding() -> NeuronRuntimeBindingV2 {
    let native = native_config();
    let config = runtime_config(&native);
    checked(NeuronRuntimeBindingV2::new(native, config))
}

fn write_binding(fixture: &Fixture) -> Vec<u8> {
    let record = checked(RuntimeBindingRecordV2::bootstrap(
        fixture.named_file("binding"),
        scope(),
        binding(),
    ));
    drop(record);
    checked(fs::read(fixture.0.join("binding")))
}

#[test]
fn independent_binding_record_reopens_without_changing_bytes_or_native_identity() {
    let fixture = Fixture::new();
    let bytes = write_binding(&fixture);
    let prepared = binding();
    let original_native = native_config();
    assert_ne!(prepared.tuple_digest(), original_native.model_digest);
    assert_ne!(
        prepared.native_config_digest(),
        checked(original_native.digest())
    );
    let record = checked(RuntimeBindingRecordV2::recover(
        fixture.named_file("binding"),
        scope(),
        prepared.clone(),
    ));
    assert_eq!(record.binding.native, prepared.native);
    assert_eq!(record.binding.config, prepared.config);
    assert_eq!(
        record.binding.native_config_digest(),
        checked(record.binding.native.digest())
    );
    assert!(matches!(
        RuntimeBindingRecordV2::recover(fixture.named_file("binding"), scope(), binding()),
        Err(NeuronRuntimeBindingErrorV2::Storage(JournalError::Busy))
    ));
    drop(record);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
    assert!(
        RuntimeBindingRecordV2::recover(fixture.named_file("binding"), scope(), binding()).is_ok()
    );
}

#[test]
fn binding_record_rejects_valid_changes_across_the_full_runtime_tuple() {
    let fixture = Fixture::new();
    let bytes = write_binding(&fixture);
    let mutations: &[fn(&mut NeuronRuntimeConfigV1)] = &[
        |c| c.config_id = checked(StableId::new("other-config")),
        |c| c.model_id = checked(StableId::new("other-model")),
        |c| c.model_manifest_digest = Digest32::of_bytes(b"other manifest"),
        |c| c.encoder_digest = Digest32::of_bytes(b"other encoder"),
        |c| c.head_digest = Digest32::of_bytes(b"other head"),
        |c| c.weights_digest = Digest32::of_bytes(b"other weights"),
        |c| c.tokenizer_digest = Digest32::of_bytes(b"other tokenizer"),
        |c| c.preprocessor_digest = Digest32::of_bytes(b"other preprocessor"),
        |c| c.quantization_digest = Digest32::of_bytes(b"other quantization"),
        |c| c.runtime_digest = Digest32::of_bytes(b"other runtime"),
        |c| c.device_digest = Digest32::of_bytes(b"other device"),
        |c| c.normalization_digest = Digest32::of_bytes(b"other normalization"),
        |c| c.input_feature_dimension += 1,
        |c| c.modulator_dimension += 1,
        |c| c.calibration.calibration_artifact_digest = Digest32::of_bytes(b"other calibration"),
        |c| c.calibration.ood_artifact_digest = Digest32::of_bytes(b"other ood"),
        |c| c.calibration.expires_after_sequence += 1,
        |c| c.resource_envelope.p99_latency_micros += 1,
    ];
    for mutate in mutations {
        let mut native = native_config();
        let mut config = runtime_config(&native);
        mutate(&mut config);
        native.model_digest = config.head_digest;
        native.normalization_digest = config.normalization_digest;
        config.native_config_digest = checked(native.digest());
        let changed = checked(NeuronRuntimeBindingV2::new(native, config));
        assert!(matches!(
            RuntimeBindingRecordV2::recover(fixture.named_file("binding"), scope(), changed),
            Err(NeuronRuntimeBindingErrorV2::Mismatch)
        ));
        assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
    }
    let mut changed_scope = scope();
    changed_scope.objective_digest = Digest32::of_bytes(b"other objective");
    assert!(matches!(
        RuntimeBindingRecordV2::recover(fixture.named_file("binding"), changed_scope, binding()),
        Err(NeuronRuntimeBindingErrorV2::Mismatch)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
}

#[test]
fn recovery_never_repairs_missing_unknown_or_corrupt_binding_records() {
    let fixture = Fixture::new();
    let bytes = write_binding(&fixture);
    let mut unknown = bytes.clone();
    unknown[7] = b'3';
    let mut corrupt = bytes.clone();
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    let mut trailing = bytes.clone();
    trailing.push(0);
    let cases = [
        (Vec::new(), NeuronRuntimeBindingErrorV2::Missing),
        (unknown, NeuronRuntimeBindingErrorV2::UnsupportedVersion),
        (corrupt, NeuronRuntimeBindingErrorV2::Corrupt),
        (trailing, NeuronRuntimeBindingErrorV2::Corrupt),
        (bytes[..50].to_vec(), NeuronRuntimeBindingErrorV2::Corrupt),
    ];
    for (contents, error) in cases {
        checked(fs::write(fixture.0.join("binding"), &contents));
        let result =
            RuntimeBindingRecordV2::recover(fixture.named_file("binding"), scope(), binding());
        assert_eq!(result.err(), Some(error));
        assert_eq!(checked(fs::read(fixture.0.join("binding"))), contents);
    }
}

#[test]
fn bootstrap_resumes_only_an_identified_matching_binding_prefix() {
    let fixture = Fixture::new();
    let bytes = write_binding(&fixture);
    let prefix = bytes[..60].to_vec();
    checked(fs::write(fixture.0.join("binding"), &prefix));
    let native = native_config();
    let mut config = runtime_config(&native);
    config.encoder_digest = Digest32::of_bytes(b"other encoder");
    let changed = checked(NeuronRuntimeBindingV2::new(native, config));
    assert!(matches!(
        RuntimeBindingRecordV2::bootstrap(fixture.named_file("binding"), scope(), changed),
        Err(NeuronRuntimeBindingErrorV2::Mismatch)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), prefix);
    let record = checked(RuntimeBindingRecordV2::bootstrap(
        fixture.named_file("binding"),
        scope(),
        binding(),
    ));
    drop(record);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
    let repeated = checked(RuntimeBindingRecordV2::bootstrap(
        fixture.named_file("binding"),
        scope(),
        binding(),
    ));
    drop(repeated);
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), bytes);
    let unidentified = bytes[..40].to_vec();
    checked(fs::write(fixture.0.join("binding"), &unidentified));
    assert!(matches!(
        RuntimeBindingRecordV2::bootstrap(fixture.named_file("binding"), scope(), binding()),
        Err(NeuronRuntimeBindingErrorV2::UnverifiablePartialCommit)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("binding"))), unidentified);
}
