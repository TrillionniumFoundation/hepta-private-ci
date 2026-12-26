use super::*;
use crate::SparseSignalReceipt;
use crate::SparseTick;
use crate::sparse_tick;
use pretty_assertions::assert_eq;

mod original {
    include!("../../../hia/tests/fixtures/neuron_calibration/original_constants.rs.txt");
    include!("../../../hia/tests/fixtures/neuron_calibration/original_calibrate.rs.txt");
    include!("../../../hia/tests/fixtures/neuron_calibration/original_prepare_output.rs.txt");
}

#[derive(Debug, Eq, PartialEq)]
enum CalibrationOutcome {
    Returned(u32, u32, bool),
    Arithmetic,
    DivisionByZero,
}

type Calibration = fn(
    &NeuronCalibrationProfileV1,
    &SparseSignalReceipt,
    u64,
) -> Result<(u32, u32, bool), NeuronRuntimeError>;

fn outcome(
    call: Calibration,
    profile: &NeuronCalibrationProfileV1,
    receipt: &SparseSignalReceipt,
    sequence: u64,
) -> CalibrationOutcome {
    match std::panic::catch_unwind(|| call(profile, receipt, sequence)) {
        Ok(Ok((confidence, ood, abstain))) => {
            CalibrationOutcome::Returned(confidence, ood, abstain)
        }
        Ok(Err(NeuronRuntimeError::Arithmetic)) => CalibrationOutcome::Arithmetic,
        Ok(Err(error)) => panic!("unexpected calibration error: {error:?}"),
        Err(payload) => {
            let message = payload
                .downcast_ref::<&str>()
                .copied()
                .or_else(|| payload.downcast_ref::<String>().map(String::as_str));
            assert_eq!(message, Some("attempt to divide by zero"));
            CalibrationOutcome::DivisionByZero
        }
    }
}

fn signal() -> SparseSignalReceipt {
    let native = native_config();
    let tick = SparseTick {
        scope_digest: checked(subject_scope_digest(&subject())),
        objective_digest: objective(),
        ndu_digest: Digest32::of_bytes(b"calibration.ndu"),
        body_digest: Digest32::of_bytes(b"calibration.body"),
        input_digest: Digest32::of_bytes(b"calibration.input"),
        sequence: 1,
        monotonic_micros: 1000,
        drive_q24: vec![Q, Q / 2, 0, 0, 0],
        prediction_q24: vec![0; native.width],
    };
    checked(sparse_tick(&native, &tick, None)).1
}

#[test]
fn original_calibration_preserves_integer_saturation_casts_and_all_thresholds() {
    let mut profile = runtime_config(&native_config()).calibration;
    let mut receipt = signal();
    let saturation_edge = (u64::MAX / 1_000_000) as i64;
    let errors = [
        i64::MIN,
        -1,
        0,
        1,
        Q - 1,
        Q,
        Q + 1,
        16 * Q,
        saturation_edge - 1,
        saturation_edge,
        saturation_edge + 1,
        i64::MAX,
    ];
    let denominators = [
        (1, 1),
        (Q, Q),
        (1, Q),
        (Q, 1),
        (i64::MIN, -1),
        (-1, i64::MIN),
        (i64::MAX, 1),
        (1, i64::MAX),
        (-1, -1),
    ];
    let thresholds = [
        (0, 1_000_000, 0, 1_000_000, u32::MAX, 0, 0),
        (1_000_000, 0, 0, 1_000_000, 0, 200_000, 0),
        (500_000, 500_000, 100_000, 300_000, 8, 200_000, 8),
        (500_000, 500_000, 100_000, 300_000, 8, 100_000, 8),
        (500_000, 500_000, 100_000, 300_000, 8, 300_000, 9),
        (0, u32::MAX, 0, u32::MAX, u32::MAX, u32::MAX, u32::MAX),
        (u32::MAX, 0, u32::MAX, 0, 0, 0, u32::MAX),
    ];
    for (start, end) in [(1, 32), (0, u64::MAX), (u64::MAX, u64::MAX), (u64::MAX, 0)] {
        profile.valid_from_sequence = start;
        profile.expires_after_sequence = end;
        for sequence in [0, 1, 31, 32, 33, u64::MAX] {
            for error in errors {
                receipt.prediction_error_q24 = error;
                for (confidence_denominator, domain_denominator) in denominators {
                    profile.zero_confidence_error_q24 = confidence_denominator;
                    profile.maximum_in_domain_error_q24 = domain_denominator;
                    for (
                        minimum_confidence,
                        maximum_ood,
                        minimum_active,
                        maximum_active,
                        maximum_projections,
                        active,
                        projections,
                    ) in thresholds
                    {
                        profile.minimum_confidence_ppm = minimum_confidence;
                        profile.maximum_ood_ppm = maximum_ood;
                        profile.minimum_active_ppm = minimum_active;
                        profile.maximum_active_ppm = maximum_active;
                        profile.maximum_projection_count = maximum_projections;
                        receipt.active_fraction_ppm = active;
                        receipt.projection_count = projections;
                        assert_eq!(
                            outcome(
                                crate::runtime_types::calibrate,
                                &profile,
                                &receipt,
                                sequence
                            ),
                            outcome(original::calibrate, &profile, &receipt, sequence),
                            "sequence={sequence}, error={error}, denominators=({confidence_denominator},{domain_denominator})"
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn original_calibration_keeps_expiry_arithmetic_and_division_panic_precedence() {
    let mut profile = runtime_config(&native_config()).calibration;
    let mut receipt = signal();
    for sequence in [0, 1, 32, 33, u64::MAX] {
        for error in [i64::MIN, -1, 0, i64::MAX] {
            receipt.prediction_error_q24 = error;
            for (confidence_denominator, domain_denominator) in [(0, 1), (1, 0), (0, 0)] {
                profile.zero_confidence_error_q24 = confidence_denominator;
                profile.maximum_in_domain_error_q24 = domain_denominator;
                assert_eq!(
                    outcome(
                        crate::runtime_types::calibrate,
                        &profile,
                        &receipt,
                        sequence
                    ),
                    outcome(original::calibrate, &profile, &receipt, sequence)
                );
            }
        }
    }
    receipt.prediction_error_q24 = -1;
    profile.zero_confidence_error_q24 = 0;
    profile.maximum_in_domain_error_q24 = 0;
    assert_eq!(
        outcome(
            crate::runtime_types::calibrate,
            &profile,
            &receipt,
            /*sequence*/ 0
        ),
        CalibrationOutcome::Returned(0, 1_000_000, true)
    );
    assert_eq!(
        outcome(
            crate::runtime_types::calibrate,
            &profile,
            &receipt,
            /*sequence*/ 1
        ),
        CalibrationOutcome::Arithmetic
    );
    receipt.prediction_error_q24 = 0;
    assert_eq!(
        outcome(
            crate::runtime_types::calibrate,
            &profile,
            &receipt,
            /*sequence*/ 1
        ),
        CalibrationOutcome::DivisionByZero
    );
    receipt.prediction_error_q24 = i64::MAX;
    profile.zero_confidence_error_q24 = -1;
    profile.maximum_in_domain_error_q24 = -1;
    assert_eq!(
        outcome(
            crate::runtime_types::calibrate,
            &profile,
            &receipt,
            /*sequence*/ 1
        ),
        CalibrationOutcome::Returned(999_999, 1, false)
    );
}

struct RecordingModel {
    model: FakeModel,
    request: Option<NeuronModelRequestV1>,
    output: Option<NeuronModelOutputV1>,
}

impl NeuronModelPort for RecordingModel {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        let output = self.model.execute(request)?;
        self.request = Some(request.clone());
        self.output = Some(output.clone());
        Ok(output)
    }
}

#[test]
fn actual_runtime_preparation_matches_original_receipts_without_publication() {
    for variant in 0..7 {
        let fixture = Fixture::new();
        let native = native_config();
        let mut config = runtime_config(&native);
        match variant {
            1 => config.calibration.minimum_confidence_ppm = 1_000_000,
            2 => config.calibration.maximum_ood_ppm = 0,
            3 => {
                config.calibration.minimum_active_ppm = 200_001;
                config.calibration.maximum_active_ppm = 1_000_000;
            }
            4 => {
                config.calibration.minimum_active_ppm = 0;
                config.calibration.maximum_active_ppm = 199_999;
            }
            5 => config.calibration.maximum_projection_count = 0,
            6 => config.calibration.expires_after_sequence = 1,
            _ => {}
        }
        let witness = MemoryWitness::default();
        let mut runtime = checked(NeuronRuntime::bootstrap(
            fixture.file(),
            native,
            scope(),
            /*max_records*/ 16,
            config.clone(),
            witness.clone(),
        ));
        let before_anchor = checked(runtime.current_anchor());
        let before_bytes = checked(fixture.file().metadata()).len();
        let before_witness = checked(witness.current());
        let before_cas = witness.cas_calls.load(Ordering::SeqCst);
        let input = input(/*sequence*/ 1, Digest32::ZERO);
        let mut model = RecordingModel {
            model: FakeModel::new(),
            request: None,
            output: None,
        };
        let prepared = checked(runtime.prepare_model(&mut model, input.clone()));
        assert_eq!(prepared.input(), &input);
        let request = checked(model.request.as_ref().ok_or("missing model request"));
        let output = checked(model.output.as_ref().ok_or("missing model output"));
        let tick = SparseTick {
            scope_digest: checked(subject_scope_digest(&input.subject_id)),
            objective_digest: input.objective_digest,
            ndu_digest: input.ndu_snapshot_digest,
            body_digest: body_digest(&config, &input),
            input_digest: request.input_digest,
            sequence: input.logical_sequence,
            monotonic_micros: input.monotonic_time_micros,
            drive_q24: output.drive_q24.clone(),
            prediction_q24: output.prediction_q24.clone(),
        };
        let (checkpoint, receipt) =
            checked(runtime.journal.preview(input.checkpoint_digest, &tick));
        assert_eq!(checkpoint.digest(), prepared.checkpoint().digest());
        let expected = checked(original::prepare_output(
            &config,
            &input,
            output,
            &checkpoint,
            &receipt,
            prepared.preview().tick.resource_receipt.execution_micros,
        ));
        assert_eq!(prepared.preview(), &expected);
        assert_eq!(model.model.calls, 1);
        assert_eq!(checked(runtime.current_anchor()), before_anchor);
        assert_eq!(checked(fixture.file().metadata()).len(), before_bytes);
        assert_eq!(checked(witness.current()), before_witness);
        assert_eq!(witness.cas_calls.load(Ordering::SeqCst), before_cas);
        drop(prepared);
        assert_eq!(checked(runtime.current_anchor()), before_anchor);
    }
}
