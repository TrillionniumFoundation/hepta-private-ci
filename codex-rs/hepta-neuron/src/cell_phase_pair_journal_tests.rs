//! Real owner transitions with a bounded numeric transport, not device admission.
use super::Fixture;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use crate::*;
use codex_hepta_infer_core::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::io::Write;

const Q: i64 = 1 << 24;
const START: u64 = (1 << 63) + 17;
const JOURNAL: &str = "phase-pair-journal";
const NUMERIC: &[u8] = include_bytes!("../fixtures/phase_pair_numeric_v1.json");
const SELECTOR: &[u8] = include_bytes!("../fixtures/phase_pair_program_selector_v1.json");
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, PhasePairProgramConfigV1>;
type Definition = CellDefinitionV1<PhasePairProgramConfigV1>;

fn pair_definition(bytes: &[u8]) -> Definition {
    let base = definition();
    let native = checked(PhasePairProgramConfigV1::parse_numeric(
        bytes,
        SELECTOR,
        base.runtime.normalization_digest,
        base.runtime.generation,
        base.runtime.runtime_digest,
        d("pair-clock"),
    ));
    let mut runtime = base.runtime;
    runtime.head_digest = native.model_digest();
    runtime.weights_digest = native.model_digest();
    runtime.native_config_digest = native.digest();
    runtime.input_feature_dimension = 5;
    runtime.state_width = 6;
    // Functional routing fixture, not empirical ECE/OOD or deployment admission.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    Definition {
        cell_id: base.cell_id,
        bundle_digest: d("pair-bundle"),
        state_schema_digest: d("pair-state-schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("b"),
                activation_index: 1,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 2,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn open(fixture: &Fixture, definition: Definition) -> Result<Journal, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(JOURNAL),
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

#[derive(Clone, Copy)]
enum Goal {
    Keep,
    Fast,
    Slow,
}

fn request(operation: &str, time: u64, observations: [u8; 2], goal: Goal) -> CellStepInputV1 {
    let mut value = input("run1");
    value.operation_id = id(operation);
    value.monotonic_micros = time;
    value.deadline_micros = time + 90;
    let code = match goal {
        Goal::Keep => 0,
        Goal::Fast => 1,
        Goal::Slow => 2,
    };
    value.observation = vec![observations[0], observations[1], code];
    value.candidates = pair_definition(NUMERIC)
        .candidates
        .iter()
        .map(|candidate| CellCandidateMaskV1 {
            candidate_id: candidate.candidate_id.clone(),
            allowed: true,
        })
        .collect();
    value
}

struct Encoder(Cell<usize>);
impl CellInputEncoderV1<PhasePairProgramConfigV1> for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, PhasePairProgramConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        let observation = request.observation;
        if observation.len() != 3 || observation.iter().any(|v| *v > 2) {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut features = vec![
            (i64::from(observation[0]) - 1) * Q,
            (i64::from(observation[1]) - 1) * Q,
            0,
            0,
            0,
        ];
        features[2 + usize::from(observation[2])] = Q;
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: features,
            consumed_bytes: 3,
            truncated_bytes: 0,
        })
    }
}

#[derive(Default)]
struct Transport {
    calls: usize,
}
impl NeuronInferenceControlPort for Transport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let mut drive = request.feature_vector_q24.clone();
        drive.resize(/*new_len*/ 6, /*value*/ 0);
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
                drive_q24: drive,
                prediction_q24: vec![0; 6],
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

// One extra numerical evaluation captures the signal; no second transport call.
fn traced_commit(
    owner: &mut Journal,
    definition: &Definition,
    encoder: &Encoder,
    transport: &mut Transport,
    input: CellStepInputV1,
) -> (CellDecisionReceiptV1, CellKernelSignalV1) {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    let (checkpoint, signal) = checked(
        definition
            .native
            .step(&proposal.tick, proposal.snapshot.checkpoint.as_ref()),
    );
    assert_eq!(checkpoint, proposal.checkpoint);
    let receipt = checked(commit_cell_step(owner, proposal, now + 3));
    println!(
        "PHASE_PAIR_OWNER {}",
        serde_json::json!({
            "operation": receipt.operation_id.as_str(), "time": checkpoint.monotonic_micros(),
            "sequence": checkpoint.sequence(), "posterior_bits": checkpoint.probability_bits(),
            "program_bits": checkpoint.program_state_bits(), "q24": signal.activation_q24,
            "selected": receipt.selected_candidate.as_str(), "trace_numerical_recomputations": 1,
            "checkpoint": checkpoint.digest().to_string(), "model": definition.native.model_digest().to_string(),
        })
    );
    (receipt, signal)
}

fn retained(fixture: &Fixture) -> (Vec<u8>, Vec<u8>) {
    (
        checked(std::fs::read(fixture.0.join(JOURNAL))),
        checked(std::fs::read(fixture.0.join("witness"))),
    )
}

fn save_evidence(case: &str, fixtures: &[(&str, &Fixture)], text: &str) {
    let Some(directory) = std::env::var_os("HCSN_PHASE_PAIR_EVIDENCE_DIR") else {
        return;
    };
    let base = std::path::PathBuf::from(directory);
    checked(std::fs::create_dir_all(&base));
    let path = base.join(format!("{case}-{}", std::process::id()));
    checked(std::fs::create_dir(&path));
    for (label, fixture) in fixtures {
        let (journal, witness) = retained(fixture);
        for (extension, bytes) in [("journal", journal), ("witness", witness)] {
            let mut file = checked(
                std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(path.join(format!("{label}.{extension}"))),
            );
            checked(file.write_all(&bytes));
            checked(file.sync_all());
        }
    }
    let mut file = checked(
        std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path.join("snapshots_receipts.debug.txt")),
    );
    checked(file.write_all(text.as_bytes()));
    checked(file.sync_all());
    println!("PHASE_PAIR_EVIDENCE {}", path.display());
}

#[test]
fn phase_pair_owner_goals_reopen_and_dedup_share_one_atomic_checkpoint() {
    let fast_fixture = Fixture::new();
    let slow_fixture = Fixture::new();
    let control_fixture = Fixture::new();
    let future_fixture = Fixture::new();
    let definition = pair_definition(NUMERIC);
    let mut value: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    value["forecast_horizon_micros"] = 1_600_000_u64.into();
    let future_definition = pair_definition(&checked(serde_json::to_vec(&value)));
    let mut fast = checked(open(&fast_fixture, definition.clone()));
    let mut slow = checked(open(&slow_fixture, definition.clone()));
    let mut control = checked(open(&control_fixture, definition.clone()));
    let mut future = checked(open(&future_fixture, future_definition.clone()));
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut fast_transport = Transport::default();
    let mut slow_transport = Transport::default();
    let mut control_transport = Transport::default();
    let mut future_transport = Transport::default();
    let first = request("first", START, [2, 0], Goal::Slow);
    let (fast_receipt, fast_signal) = traced_commit(
        &mut fast,
        &definition,
        &encoder,
        &mut fast_transport,
        request("first", START, [2, 0], Goal::Fast),
    );
    let (slow_receipt, slow_signal) = traced_commit(
        &mut slow,
        &definition,
        &encoder,
        &mut slow_transport,
        first.clone(),
    );
    assert_eq!(
        traced_commit(
            &mut control,
            &definition,
            &encoder,
            &mut control_transport,
            first.clone()
        ),
        (slow_receipt.clone(), slow_signal.clone())
    );
    let (future_receipt, future_signal) = traced_commit(
        &mut future,
        &future_definition,
        &encoder,
        &mut future_transport,
        request("first", START, [2, 0], Goal::Fast),
    );
    assert_eq!(
        (
            fast_receipt.selected_candidate.clone(),
            slow_receipt.selected_candidate.clone(),
            future_receipt.selected_candidate.clone()
        ),
        (id("a"), id("b"), id("b"))
    );
    assert_eq!(
        (
            &fast_receipt.authority,
            &slow_receipt.authority,
            &future_receipt.authority
        ),
        (
            &AuthorityPosture::DENY_ALL,
            &AuthorityPosture::DENY_ALL,
            &AuthorityPosture::DENY_ALL
        )
    );
    assert_eq!(
        fast_signal,
        CellKernelSignalV1 {
            activation_q24: vec![3 * Q / 4, Q / 4, 0, 0, Q, 0],
            active_fraction_ppm: 500_000,
            prediction_error_q24: Q / 4,
            projection_count: 0,
        }
    );
    assert_eq!(
        slow_signal,
        CellKernelSignalV1 {
            activation_q24: vec![5 * Q / 16, 11 * Q / 16, 0, Q, Q, 0],
            active_fraction_ppm: 666_666,
            prediction_error_q24: 5 * Q / 16,
            projection_count: 0,
        }
    );
    let future_plus = ((0.5 + 0.25 * (-2.0_f64).exp() * 2.0_f64.cos()) * Q as f64).round() as i64;
    assert_eq!(
        future_signal,
        CellKernelSignalV1 {
            activation_q24: vec![future_plus, Q - future_plus, 0, 0, Q, 0],
            active_fraction_ppm: 500_000,
            prediction_error_q24: future_plus,
            projection_count: 0,
        }
    );
    let fast_saved = checked(fast.snapshot(&scope("run1")));
    let slow_saved = checked(slow.snapshot(&scope("run1")));
    let future_saved = checked(future.snapshot(&scope("run1")));
    assert_eq!(checked(control.snapshot(&scope("run1"))), slow_saved);
    let fast_state = fast_saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing fast state"));
    let slow_state = slow_saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing slow state"));
    let future_state = future_saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing forecast state"));
    assert_eq!(fast_state.probability_bits(), slow_state.probability_bits());
    assert_eq!(
        fast_state.probability_bits(),
        future_state.probability_bits()
    );
    assert_eq!(
        (
            fast_state.program_state_bits(),
            slow_state.program_state_bits()
        ),
        (&[0][..], &[1][..])
    );
    let before = retained(&slow_fixture);
    drop(slow);
    let mut slow = checked(open(&slow_fixture, definition.clone()));
    assert_eq!(checked(slow.snapshot(&scope("run1"))), slow_saved);
    assert_eq!(retained(&slow_fixture), before);
    let contact_before = (encoder.0.get(), slow_transport.calls);
    let replay = checked(enter_cell_step(
        &definition,
        &slow,
        &encoder,
        first,
        /*now_micros*/ START + 10,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("re-dispatched committed event");
    };
    assert_eq!(*replay, slow_receipt);
    assert!(matches!(
        enter_cell_step(
            &definition,
            &slow,
            &encoder,
            request("first", START, [2, 0], Goal::Fast),
            /*now_micros*/ START + 10
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!((encoder.0.get(), slow_transport.calls), contact_before);
    assert_eq!(checked(slow.snapshot(&scope("run1"))), slow_saved);
    assert_eq!(retained(&slow_fixture), before);
    let mut later_receipts = Vec::new();
    for input in [
        request("keep", START + 64_000_000, [1, 1], Goal::Keep),
        request("new-evidence", START + 64_000_001, [0, 2], Goal::Keep),
    ] {
        let result = traced_commit(
            &mut slow,
            &definition,
            &encoder,
            &mut slow_transport,
            input.clone(),
        );
        assert_eq!(
            traced_commit(
                &mut control,
                &definition,
                &encoder,
                &mut control_transport,
                input
            ),
            result
        );
        later_receipts.push(result.0);
        assert_eq!(
            checked(slow.snapshot(&scope("run1"))),
            checked(control.snapshot(&scope("run1")))
        );
    }
    let final_state = checked(slow.snapshot(&scope("run1")));
    let state = final_state
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing final state"));
    assert_eq!(
        (
            state.sequence(),
            state.monotonic_micros(),
            state.program_state_bits()
        ),
        (3, START + 64_000_001, &[1][..])
    );
    assert_eq!(checked(fast.snapshot(&scope("run1"))), fast_saved);
    assert_eq!(checked(future.snapshot(&scope("run1"))), future_saved);
    assert_eq!(
        (
            fast_transport.calls,
            slow_transport.calls,
            control_transport.calls,
            future_transport.calls,
            encoder.0.get()
        ),
        (1, 3, 3, 1, 8)
    );
    save_evidence(
        "owner-goal-replay",
        &[
            ("fast", &fast_fixture),
            ("slow", &slow_fixture),
            ("uninterrupted-control", &control_fixture),
            ("future", &future_fixture),
        ],
        &format!(
            "initial={:?}\nfinal={final_state:?}\nreceipts={:?}\nlater={later_receipts:?}\n",
            (&fast_saved, &slow_saved, &future_saved),
            (&fast_receipt, &slow_receipt, &future_receipt)
        ),
    );
}

#[test]
fn phase_pair_owner_changed_law_and_clock_reject_without_writes() {
    let fixture = Fixture::new();
    let original = pair_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut owner = checked(open(&fixture, original.clone()));
    let (receipt, _) = traced_commit(
        &mut owner,
        &original,
        &encoder,
        &mut transport,
        request("first", START, [2, 0], Goal::Slow),
    );
    let saved = checked(owner.snapshot(&scope("run1")));
    drop(owner);
    let before = retained(&fixture);
    let frontier = CellKernelFrontierV1 {
        scope: scope("run1").digest(),
        objective: d("objective"),
        body: original.bundle_digest,
        sequence: 2,
        monotonic_micros: START + 1,
    };
    let mut rejected = Vec::new();
    for kind in [
        "rate",
        "sensor",
        "horizon",
        "clock",
        "runtime",
        "generation",
    ] {
        let mut numeric: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
        match kind {
            "rate" => numeric["rate_bits"][0] = 2.0_f32.to_bits().into(),
            "sensor" => {
                numeric["correct_wrong_bits"][0] =
                    serde_json::json!([0.875_f32.to_bits(), 0.125_f32.to_bits(),])
            }
            "horizon" => numeric["forecast_horizon_micros"] = 1_600_000_u64.into(),
            "clock" | "runtime" | "generation" => {}
            _ => unreachable!(),
        }
        // Identity-only controls keep exactly the original parameter byte stream.
        let bytes = if matches!(kind, "clock" | "runtime" | "generation") {
            NUMERIC.to_vec()
        } else {
            checked(serde_json::to_vec(&numeric))
        };
        let mut changed = pair_definition(&bytes);
        let clock = if kind == "clock" {
            d("new-clock")
        } else {
            d("pair-clock")
        };
        if kind == "generation" {
            changed.runtime.generation = checked(Generation::new(/*value*/ 2));
            changed.runtime.calibration.generation = changed.runtime.generation;
        }
        if kind == "runtime" {
            changed.runtime.runtime_digest = d("new-runtime");
        }
        changed.native = checked(PhasePairProgramConfigV1::parse_numeric(
            &bytes,
            SELECTOR,
            changed.runtime.normalization_digest,
            changed.runtime.generation,
            changed.runtime.runtime_digest,
            clock,
        ));
        changed.runtime.native_config_digest = changed.native.digest();
        checked(changed.semantic_digest());
        assert!(
            changed
                .native
                .validate_frontier(&frontier, saved.checkpoint.as_ref())
                .is_err()
        );
        let changed_digest = checked(changed.semantic_digest());
        assert!(matches!(
            open(&fixture, changed),
            Err(CellExecutionError::JournalCorrupt)
        ));
        assert_eq!(retained(&fixture), before, "{kind}");
        rejected.push((kind, changed_digest));
    }
    let mut changed_program = SELECTOR.to_vec();
    changed_program.push(b' ');
    assert!(
        PhasePairProgramConfigV1::parse_numeric(
            NUMERIC,
            &changed_program,
            original.runtime.normalization_digest,
            original.runtime.generation,
            original.runtime.runtime_digest,
            d("pair-clock")
        )
        .is_err()
    );
    assert_eq!(retained(&fixture), before);
    let owner = checked(open(&fixture, original.clone()));
    assert_eq!(checked(owner.snapshot(&scope("run1"))), saved);
    assert_eq!(retained(&fixture), before);
    for time in [START, START + 64_000_001] {
        assert!(
            prepare_cell_step(
                &original,
                &owner,
                &encoder,
                request("bad-frontier", time, [1, 1], Goal::Keep),
                time
            )
            .is_err()
        );
        assert_eq!(checked(owner.snapshot(&scope("run1"))), saved);
        assert_eq!(retained(&fixture), before);
    }
    assert_eq!(transport.calls, 1);
    println!(
        "PHASE_PAIR_REJECTED {}",
        serde_json::json!({
            "cases": rejected.iter().map(|(kind, digest)| (kind, digest.to_string())).collect::<Vec<_>>(),
            "same_snapshot": true, "same_journal_and_witness": true,
        })
    );
    save_evidence(
        "owner-rejection",
        &[("original", &fixture)],
        &format!("snapshot={saved:?}\nreceipt={receipt:?}\nrejected={rejected:?}\n"),
    );
}

#[path = "cell_phase_pair_mixed_journal_tests.rs"]
mod mixed;

#[path = "cell_phase_pair_clone_tests.rs"]
mod exact_clone;
