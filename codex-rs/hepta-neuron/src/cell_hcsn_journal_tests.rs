use super::Fixture;
use crate::cell_test_support::*;
use crate::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;
use std::cell::RefCell;

const Q: i64 = 1 << 24;
type Kernel = CellRoleKernelV1<CellMixedKernelV1>;
type Run = CellPopulationRunV1<FileAnchorWitnessStore, Kernel>;

fn hcsn_definition() -> CellDefinitionV1<HcsnRenewalConfigV1> {
    let base = definition();
    let native = HcsnRenewalConfigV1 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        encoder_digest: d("hcsn-encoder"),
        coefficient_profile_digest: d("coefficient-profile"),
        hia_core_digest: d("hia-core"),
        hia_elf_digest: d("hia-elf"),
        readout_contract_digest: d("readout"),
        generation: base.runtime.generation,
        clock_origin_micros: 1,
    };
    let mut runtime = base.runtime;
    runtime.encoder_digest = native.encoder_digest;
    runtime.native_config_digest = checked(native.digest());
    runtime.state_width = HCSN_RENEWAL_WIRE_WIDTH_V1;
    // Deliberately permissive test-only legacy values must not unlock HCSN policy.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("hcsn-bundle"),
        state_schema_digest: HcsnRenewalConfigV1::state_schema_digest(),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn role_definition() -> CellDefinitionV1<Kernel> {
    let base = hcsn_definition().into_mixed();
    let (role, metrics) = super::roles::describe(&base, CellRoleV1::Predictor);
    checked(base.bind_role(CellFamilyV1::Prediction, &scope("run1"), role, metrics))
}

fn open(
    fixture: &Fixture,
    definition: CellDefinitionV1<Kernel>,
) -> Result<Run, CellExecutionError> {
    CellPopulationRunV1::open_with_kernel(
        fixture.file("hcsn-journal"),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
}

#[derive(Default)]
struct Encoder(RefCell<Vec<Option<[i64; 20]>>>);

impl CellInputEncoderV1<CellMixedKernelV1> for Encoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let state = match query.checkpoint {
            Some(CellMixedCheckpointV1::HcsnRenewal(state)) => Some(*state.state_q24()),
            None => None,
            Some(
                CellMixedCheckpointV1::Sparse(_)
                | CellMixedCheckpointV1::Temporal(_)
                | CellMixedCheckpointV1::TemporalV2(_),
            ) => return Err(CellExecutionError::EncodingMismatch),
        };
        self.0.borrow_mut().push(state);
        Ok(CellEncodedInputV1 {
            encoder_digest: query.encoder_digest,
            feature_vector_q24: vec![Q, state.map_or(0, |values| values[0])],
            consumed_bytes: query.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct CoefficientControl {
    calls: usize,
    interval_micros: u64,
}

impl NeuronInferenceControlPort for CoefficientControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let tick = HcsnRenewalTickV1 {
            config_digest: checked(hcsn_definition().native.digest()),
            observation_digest: request.input_digest,
            interval_micros: self.interval_micros,
            renewal_q24: [[Q / 2, Q / 8, Q / 8, Q / 2, Q / 4]; 4],
            decay_q24: [Q / 2; 12],
            source_q24: [request.feature_vector_q24[0], Q / 2, Q / 4, 0],
            prediction_q24: [0; 20],
        };
        let encoded = checked(tick.encode());
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: encoded.drive_q24,
                prediction_q24: encoded.prediction_q24,
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

fn request(operation: &str, time: u64) -> CellStepInputV1 {
    let mut request = input("run1");
    request.operation_id = id(operation);
    request.monotonic_micros = time;
    request.deadline_micros = time + 90;
    request
}

#[test]
fn role_mixed_population_cold_replay_and_next_state_match_uninterrupted_run() {
    let fixture = Fixture::new();
    let uninterrupted = Fixture::new();
    let definition = role_definition();
    let encoder = Encoder::default();
    let reference_encoder = Encoder::default();
    let mut control = CoefficientControl {
        calls: 0,
        interval_micros: 9,
    };
    let mut reference_control = CoefficientControl {
        calls: 0,
        interval_micros: 9,
    };
    let mut run = checked(open(&fixture, definition.clone()));
    let mut reference = checked(open(&uninterrupted, definition.clone()));
    assert!(!checked(run.uses_sparse_checkpoint(&scope("run1"))));
    assert_eq!(
        checked(run.role_for(&scope("run1"))),
        Some((CellFamilyV1::Prediction, CellRoleV1::Predictor))
    );
    let first = request("first", /*time*/ 10);
    let receipt = checked(run.step(
        &CellRoleEncoderV1(&encoder),
        &mut control,
        first.clone(),
        || 10,
    ));
    assert_eq!(
        receipt,
        checked(reference.step(
            &CellRoleEncoderV1(&reference_encoder),
            &mut reference_control,
            first.clone(),
            || 10
        ))
    );
    assert_eq!(receipt.selected_candidate, id("abstain"));
    let snapshot = checked(run.snapshot(&scope("run1")));
    let saved = checked(std::fs::read(fixture.0.join("hcsn-journal")));
    drop(run);
    let mut run = checked(open(&fixture, definition));
    assert_eq!(checked(run.snapshot(&scope("run1"))), snapshot);
    assert_eq!(
        checked(std::fs::read(fixture.0.join("hcsn-journal"))),
        saved
    );
    assert_eq!(
        checked(run.step(&CellRoleEncoderV1(&encoder), &mut control, first, || 20)),
        receipt
    );
    assert_eq!(control.calls, 1);
    control.interval_micros = 10;
    reference_control.interval_micros = 10;
    let next = request("next", /*time*/ 20);
    assert_eq!(
        checked(run.step(
            &CellRoleEncoderV1(&encoder),
            &mut control,
            next.clone(),
            || 20
        )),
        checked(reference.step(
            &CellRoleEncoderV1(&reference_encoder),
            &mut reference_control,
            next,
            || 20
        ))
    );
    assert_eq!(
        checked(run.snapshot(&scope("run1"))),
        checked(reference.snapshot(&scope("run1")))
    );
    assert_eq!(*encoder.0.borrow(), *reference_encoder.0.borrow());
    assert!(encoder.0.borrow()[1].is_some());
    assert_eq!((control.calls, reference_control.calls), (2, 2));
}

#[test]
fn journal_rollbacks_corruption_and_definition_drift_fail_without_repair() {
    let fixture = Fixture::new();
    let definition = role_definition();
    let encoder = Encoder::default();
    let mut control = CoefficientControl {
        calls: 0,
        interval_micros: 9,
    };
    let mut run = checked(open(&fixture, definition.clone()));
    checked(run.step(
        &CellRoleEncoderV1(&encoder),
        &mut control,
        request("first", /*time*/ 10),
        || 10,
    ));
    let stale = checked(std::fs::read(fixture.0.join("hcsn-journal")));
    control.interval_micros = 10;
    checked(run.step(
        &CellRoleEncoderV1(&encoder),
        &mut control,
        request("next", /*time*/ 20),
        || 20,
    ));
    let snapshot = checked(run.snapshot(&scope("run1")));
    drop(run);
    let current = checked(std::fs::read(fixture.0.join("hcsn-journal")));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    for mut bytes in [stale, current.clone()] {
        if bytes.len() == current.len() {
            bytes[100] ^= 1;
        }
        checked(std::fs::write(fixture.0.join("hcsn-journal"), &bytes));
        assert!(open(&fixture, definition.clone()).is_err());
        assert_eq!(
            checked(std::fs::read(fixture.0.join("hcsn-journal"))),
            bytes
        );
        assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    }
    checked(std::fs::write(fixture.0.join("hcsn-journal"), &current));
    let mut changed = definition.clone();
    changed.state_schema_digest = d("different-schema");
    assert!(open(&fixture, changed).is_err());
    let reopened = checked(open(&fixture, definition));
    assert_eq!(checked(reopened.snapshot(&scope("run1"))), snapshot);
    assert_eq!(control.calls, 2);
}

#[test]
fn transport_lanes_are_not_candidate_activations_or_sparse_history() {
    let mut definition = hcsn_definition();
    definition.candidates[0].activation_index = 20;
    assert!(definition.semantic_digest().is_err());
    let mut definition = hcsn_definition();
    definition.state_schema_digest = d("legacy-sparse-schema");
    assert!(definition.semantic_digest().is_err());
}

#[test]
fn a_new_process_recovers_and_advances_the_same_twenty_state_history() {
    let fixture = Fixture::new();
    let uninterrupted = Fixture::new();
    let definition = role_definition();
    let encoder = Encoder::default();
    let mut control = CoefficientControl {
        calls: 0,
        interval_micros: 9,
    };
    let mut run = checked(open(&fixture, definition.clone()));
    let mut reference = checked(open(&uninterrupted, definition.clone()));
    for owner in [&mut run, &mut reference] {
        checked(owner.step(
            &CellRoleEncoderV1(&encoder),
            &mut control,
            request("first", /*time*/ 10),
            || 10,
        ));
    }
    let before = checked(run.snapshot(&scope("run1")))
        .checkpoint
        .map(|state| state.digest());
    drop(run);
    control.interval_micros = 10;
    let expected_receipt = checked(reference.step(
        &CellRoleEncoderV1(&encoder),
        &mut control,
        request("next", /*time*/ 20),
        || 20,
    ));
    let expected = checked(reference.snapshot(&scope("run1")));
    let status = checked(
        std::process::Command::new(checked(std::env::current_exe()))
            .args([
                "--exact",
                "cell_journal::tests::hcsn::cold_process_worker",
                "--nocapture",
            ])
            .env("HEPTA_HCSN_TEST_CHILD", &fixture.0)
            .env(
                "HEPTA_HCSN_TEST_BEFORE",
                before.unwrap_or(Digest32::ZERO).to_string(),
            )
            .env(
                "HEPTA_HCSN_TEST_AFTER",
                expected_receipt.checkpoint_after.to_string(),
            )
            .status(),
    );
    assert!(status.success());
    let mut recovered = checked(open(&fixture, definition));
    assert_eq!(checked(recovered.snapshot(&scope("run1"))), expected);
    assert_eq!(
        checked(recovered.step(
            &CellRoleEncoderV1(&encoder),
            &mut control,
            request("next", /*time*/ 20),
            || 30
        )),
        expected_receipt
    );
    assert_eq!(control.calls, 3);
}

#[test]
fn cold_process_worker() {
    if let Some(path) = std::env::var_os("HEPTA_HCSN_TEST_CHILD") {
        let fixture = Fixture(path.into());
        let mut run = checked(open(&fixture, role_definition()));
        let before = checked(run.snapshot(&scope("run1")))
            .checkpoint
            .map(|state| state.digest());
        assert_eq!(
            before.unwrap_or(Digest32::ZERO).to_string(),
            checked(std::env::var("HEPTA_HCSN_TEST_BEFORE"))
        );
        let encoder = Encoder::default();
        let mut control = CoefficientControl {
            calls: 0,
            interval_micros: 10,
        };
        let receipt = checked(run.step(
            &CellRoleEncoderV1(&encoder),
            &mut control,
            request("next", /*time*/ 20),
            || 20,
        ));
        assert_eq!(
            receipt.checkpoint_after.to_string(),
            checked(std::env::var("HEPTA_HCSN_TEST_AFTER"))
        );
        assert_eq!(control.calls, 1);
        assert!(encoder.0.borrow()[0].is_some());
        std::process::exit(0);
    }
}

#[test]
fn journal_rejects_a_forged_nonabstaining_hcsn_proposal() {
    let fixture = Fixture::new();
    let definition = role_definition();
    let encoder = Encoder::default();
    let mut control = CoefficientControl {
        calls: 0,
        interval_micros: 9,
    };
    let mut owner = checked(CellOwnerJournalV1::open(
        fixture.file("hcsn-journal"),
        fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: definition.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    let prepared = checked(prepare_cell_step(
        &definition,
        &owner,
        &CellRoleEncoderV1(&encoder),
        request("first", /*time*/ 10),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut owner,
        &mut control,
        /*now_micros*/ 10,
    ));
    let mut proposal = checked(decide_cell(inferred, /*now_micros*/ 10));
    proposal.receipt.selected_candidate = id("a");
    for entry in &mut proposal.receipt.policy {
        entry.probability_ppm = if entry.candidate_id == id("a") {
            1_000_000
        } else {
            0
        };
    }
    let before = checked(std::fs::read(fixture.0.join("hcsn-journal")));
    assert!(commit_cell_step(&mut owner, proposal, /*now_micros*/ 10).is_err());
    assert_eq!(
        checked(std::fs::read(fixture.0.join("hcsn-journal"))),
        before
    );
    assert!(checked(owner.snapshot(&scope("run1"))).checkpoint.is_none());
}
