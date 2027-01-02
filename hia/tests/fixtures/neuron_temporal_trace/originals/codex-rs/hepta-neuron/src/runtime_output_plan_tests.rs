//! Compare complete typed receipts with the fixed original function.
use pretty_assertions::assert_eq;

use super::*;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::SparseTick;
use crate::sparse_tick;

// This module is the byte-exact pinned oracle, not editable test scaffolding.
#[rustfmt::skip]
#[path = "../../../hia/tests/fixtures/neuron_output_plan/original_runtime_output.rs.txt"]
mod original;

fn sample(
    width: usize,
) -> (
    NeuronRuntimeConfigV1,
    NeuronTickInputV1,
    NeuronModelOutputV1,
    SparseCheckpoint,
    SparseSignalReceipt,
) {
    let mut native = native_config();
    native.width = width;
    native.top_k = width.div_ceil(100);
    let mut config = runtime_config(&native);
    config.calibration.minimum_confidence_ppm = 0;
    config.calibration.maximum_ood_ppm = 1_000_000;
    config.calibration.minimum_active_ppm = 0;
    config.calibration.maximum_active_ppm = 1_000_000;
    config.calibration.maximum_projection_count = u32::MAX;
    let input = input(/*sequence*/ 1, Digest32::ZERO);
    let request = NeuronModelRequestV1 {
        request_id: input.tick_id.clone(),
        config_id: config.config_id.clone(),
        generation: config.generation,
        model_id: config.model_id.clone(),
        encoder_digest: config.encoder_digest,
        head_digest: config.head_digest,
        weights_digest: config.weights_digest,
        input_digest: checked(input.semantic_digest()),
        feature_vector_q24: input.feature_vector_q24.clone(),
        expected_output_width: width,
    };
    let model = checked(FakeModel::new().execute(&request));
    let tick = SparseTick {
        scope_digest: checked(subject_scope_digest(&input.subject_id)),
        objective_digest: input.objective_digest,
        ndu_digest: input.ndu_snapshot_digest,
        body_digest: body_digest(&config, &input),
        input_digest: request.input_digest,
        sequence: input.logical_sequence,
        monotonic_micros: input.monotonic_time_micros,
        drive_q24: model.drive_q24.clone(),
        prediction_q24: model.prediction_q24.clone(),
    };
    let (checkpoint, signal) = checked(sparse_tick(&native, &tick, None));
    (config, input, model, checkpoint, signal)
}

#[test]
fn frozen_output_function_retains_its_original_repository_bytes() {
    let original = include_str!(
        "../../../hia/tests/fixtures/neuron_output_plan/original_runtime_output.rs.txt"
    );
    assert_eq!(
        Digest32::of_bytes(original.as_bytes()).to_string(),
        "48dbb58c88153f7f1407a971f76e4015b593466816d8b9c33aa7e9710d9b413c"
    );
}

#[test]
fn complete_output_matches_original_for_every_admitted_width_and_unsigned_limits() {
    for width in 5..=256 {
        let (mut config, input, mut model, checkpoint, signal) = sample(width);
        for measurement in [0, 1, (1_u64 << 63) - 1, 1_u64 << 63, u64::MAX] {
            for limit in [measurement.saturating_sub(1), measurement, u64::MAX] {
                config.resource_envelope.p99_latency_micros = limit;
                config.resource_envelope.transient_allocation_bytes = limit;
                config.resource_envelope.checkpoint_bytes = limit;
                model.transient_allocation_bytes = measurement;
                assert_eq!(
                    super::super::output::prepare_output(
                        &config,
                        &input,
                        &model,
                        &checkpoint,
                        &signal,
                        measurement,
                    ),
                    original::prepare_output(
                        &config,
                        &input,
                        &model,
                        &checkpoint,
                        &signal,
                        measurement,
                    ),
                    "width={width}, measurement={measurement}, limit={limit}"
                );
            }
        }
    }
}

#[test]
fn all_envelope_equalities_and_one_unit_overages_match_original_soft_abstention() {
    let (mut config, input, model, checkpoint, signal) = sample(/*width*/ 5);
    let initial = checked(original::prepare_output(
        &config,
        &input,
        &model,
        &checkpoint,
        &signal,
        /*execution_micros*/ 17,
    ));
    config.resource_envelope.p99_latency_micros = 17;
    config.resource_envelope.transient_allocation_bytes = model.transient_allocation_bytes;
    config.resource_envelope.checkpoint_bytes = initial.tick.resource_receipt.checkpoint_bytes;
    config.resource_envelope.write_amplification_ppm =
        initial.tick.resource_receipt.write_amplification_ppm;
    for field in 0..5 {
        let mut variant = config.clone();
        match field {
            1 => variant.resource_envelope.p99_latency_micros -= 1,
            2 => variant.resource_envelope.transient_allocation_bytes -= 1,
            3 => variant.resource_envelope.checkpoint_bytes -= 1,
            4 => variant.resource_envelope.write_amplification_ppm -= 1,
            _ => {}
        }
        let current = checked(super::super::output::prepare_output(
            &variant,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ 17,
        ));
        let expected = checked(original::prepare_output(
            &variant,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ 17,
        ));
        assert_eq!(current, expected);
        assert_eq!(current.tick.abstain, field != 0);
        assert_eq!(current.signal.abstain, field != 0);
        assert_eq!(current.tick.active_indices, initial.tick.active_indices);
        assert!(!current.signal.authority.grants_any());
    }
}

#[test]
fn calibrated_abstention_and_error_priority_survive_the_new_plan_boundary() {
    let (mut config, input, mut model, checkpoint, mut signal) = sample(/*width*/ 5);
    config.calibration.expires_after_sequence = 0;
    let current = checked(super::super::output::prepare_output(
        &config,
        &input,
        &model,
        &checkpoint,
        &signal,
        /*execution_micros*/ 0,
    ));
    assert_eq!(
        current,
        checked(original::prepare_output(
            &config,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ 0,
        ))
    );
    assert!(current.tick.abstain && current.signal.abstain);
    assert!(!current.tick.active_indices.is_empty());

    config.calibration.expires_after_sequence = u64::MAX;
    signal.prediction_error_q24 = -1;
    model.runtime_receipt.model_manifest_digest = Digest32::ZERO;
    assert_eq!(
        super::super::output::prepare_output(
            &config,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ u64::MAX,
        ),
        Err(NeuronRuntimeError::Arithmetic)
    );
    signal.prediction_error_q24 = 0;
    assert_eq!(
        super::super::output::prepare_output(
            &config,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ 0,
        ),
        Err(NeuronRuntimeError::EmptyDigest("model manifest"))
    );
}

#[cfg(feature = "hia-native")]
#[test]
fn calibration_error_precedes_even_a_refused_native_output_transport() {
    use crate::runtime::output::native::tests::Fault;
    use crate::runtime::output::native::tests::calls;
    use crate::runtime::output::native::tests::with_fault;

    let (config, input, model, checkpoint, mut signal) = sample(/*width*/ 5);
    signal.prediction_error_q24 = -1;
    let before = calls();
    let result = with_fault(Fault::Reject, || {
        super::super::output::prepare_output(
            &config,
            &input,
            &model,
            &checkpoint,
            &signal,
            /*execution_micros*/ 0,
        )
    });
    assert_eq!(result, Err(NeuronRuntimeError::Arithmetic));
    assert_eq!(calls(), before);
}
