use super::super::super::FailOnce;
use super::*;
use crate::cell_journal::next_anchor;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::fs;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;

type TraceSpec = CellJournalPartitionV1<TemporalTraceConfigV2>;
type TraceJournal = CellOwnerJournalV1<FileAnchorWitnessStore, TemporalTraceConfigV2>;
type TraceRun = CellPopulationRunV1<FileAnchorWitnessStore, TemporalTraceConfigV2>;

fn held_journal_bytes(owner: &mut TraceJournal, path: &Path) -> Vec<u8> {
    if cfg!(windows) {
        checked(crate::journal_lock::snapshot_bytes(&mut owner.file))
    } else {
        checked(fs::read(path))
    }
}

fn held_witness_bytes(witness: &mut FileAnchorWitnessStore, path: &Path) -> Vec<u8> {
    if cfg!(windows) {
        checked(witness.snapshot_bytes())
    } else {
        checked(fs::read(path))
    }
}

#[derive(Default)]
struct RawEncoder(RefCell<Vec<Option<Vec<i128>>>>);

impl CellInputEncoderV1<TemporalTraceConfigV2> for RawEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, TemporalTraceConfigV2>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0
            .borrow_mut()
            .push(query.checkpoint.map(|c| c.trace_q61().to_vec()));
        Ok(CellEncodedInputV1 {
            encoder_digest: query.encoder_digest,
            feature_vector_q24: query
                .observation
                .iter()
                .map(|&b| i64::from(b as i8))
                .collect(),
            consumed_bytes: query.observation.len(),
            truncated_bytes: 0,
        })
    }
}

#[derive(Default)]
struct Echo(usize);

impl NeuronInferenceControlPort for Echo {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.0 += 1;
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
                drive_q24: request.feature_vector_q24.clone(),
                prediction_q24: vec![0; request.feature_vector_q24.len()],
                queue_age_micros: 0,
                latency_micros: 0,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

fn spec(cell: &str, width: usize, generation: u64) -> TraceSpec {
    let mut definition = definition_v2();
    definition.cell_id = id(cell);
    definition.bundle_digest = d(cell);
    definition.native.width = width;
    definition.native.generation = checked(Generation::new(generation));
    definition.runtime.generation = definition.native.generation;
    definition.runtime.calibration.generation = definition.native.generation;
    definition.runtime.state_width = width;
    definition.runtime.input_feature_dimension = width;
    definition.runtime.native_config_digest = checked(definition.native.digest());
    let mut scope = scope("run1");
    scope.cell_id = definition.cell_id.clone();
    TraceSpec {
        scope,
        definition,
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn raw_input(spec: &TraceSpec, operation: &str, time: u64, drive: &[i8]) -> CellStepInputV1 {
    let mut input = request(operation, time, /*observation*/ 0);
    input.scope = spec.scope.clone();
    input.observation = drive.iter().map(|&value| value as u8).collect();
    input
}

struct Source {
    fixture: Fixture,
    spec: TraceSpec,
    journal: TraceJournal,
    last: CellStepInputV1,
    encoder: RawEncoder,
    model: Echo,
}

impl Source {
    fn new() -> Self {
        Self::at_generation(/*generation*/ 1)
    }

    fn at_generation(generation: u64) -> Self {
        let fixture = Fixture::new();
        let spec = spec("parent", /*width*/ 4, generation);
        let mut journal = checked(TraceJournal::open(
            fixture.file("source"),
            fixture.witness(),
            vec![spec.clone()],
            /*max_records*/ 64,
        ));
        let encoder = RawEncoder::default();
        let mut model = Echo::default();
        let mut last = raw_input(&spec, "initial", /*time*/ 10, &[0; 4]);
        for (operation, time, drive) in [
            ("initial", 10, [0; 4]),
            ("low-one", 11, [1, -1, 3, -3]),
            ("low-two", 12, [1, -1, 3, -3]),
        ] {
            last = raw_input(&spec, operation, time, &drive);
            let prepared = checked(prepare_cell_step(
                &spec.definition,
                &journal,
                &encoder,
                last.clone(),
                time,
            ));
            let inferred = checked(infer_cell(prepared, &mut journal, &mut model, time));
            checked(commit_cell_step(
                &mut journal,
                checked(decide_cell(inferred, time)),
                time,
            ));
        }
        Self {
            fixture,
            spec,
            journal,
            last,
            encoder,
            model,
        }
    }

    fn prepare(
        &self,
        children: Vec<CellTemporalSplitChildV1>,
    ) -> Result<CellTemporalSplitGenesisV1, CellExecutionError> {
        self.journal.prepare_split_genesis(
            &self.spec.scope,
            &self.last.operation_id,
            checked(canonical_cell_step_request_digest_v1(
                &self.spec.definition,
                &self.last,
            )),
            id("split-original"),
            children,
        )
    }
}

fn children() -> Vec<CellTemporalSplitChildV1> {
    [
        spec("child-a", /*width*/ 2, /*generation*/ 2),
        spec("child-b", /*width*/ 2, /*generation*/ 2),
    ]
    .into_iter()
    .zip([vec![2, 0], vec![3, 1]])
    .map(|(partition, indices)| CellTemporalSplitChildV1 { partition, indices })
    .collect()
}

#[test]
fn actual_source_clock_must_leave_room_for_a_tick_and_its_deadline() {
    for time in [u64::MAX - 2, u64::MAX - 1] {
        let mut source = Source::new();
        let mut input = source.last.clone();
        input.operation_id = id("extreme-clock");
        input.monotonic_micros = time;
        input.deadline_micros = time + 1;
        let prepared = checked(prepare_cell_step(
            &source.spec.definition,
            &source.journal,
            &source.encoder,
            input.clone(),
            time,
        ));
        let inferred = checked(infer_cell(
            prepared,
            &mut source.journal,
            &mut source.model,
            time,
        ));
        checked(commit_cell_step(
            &mut source.journal,
            checked(decide_cell(inferred, time)),
            time,
        ));
        source.last = input;
        let before = held_journal_bytes(&mut source.journal, &source.fixture.0.join("source"));
        if time == u64::MAX - 1 {
            assert!(matches!(
                source.prepare(children()),
                Err(CellExecutionError::CapacityExceeded)
            ));
        } else {
            let genesis = checked(source.prepare(children()));
            let fixture = Fixture::new();
            let mut run = checked(TraceRun::open_with_split_genesis(
                fixture.file("children"),
                fixture.witness(),
                genesis,
                /*max_records*/ 64,
            ));
            let child = &children()[0].partition;
            let mut next = raw_input(child, "last-representable-step", /*time*/ 13, &[3, 1]);
            next.monotonic_micros = time;
            next.deadline_micros = u64::MAX;
            let encoder = RawEncoder::default();
            let mut model = Echo::default();
            let journal_before =
                held_journal_bytes(run.journal_for_split_tests(), &fixture.0.join("children"));
            assert!(matches!(
                run.step(&encoder, &mut model, next.clone(), || time),
                Err(CellExecutionError::StateTransitionRejected)
            ));
            assert_eq!((encoder.0.borrow().len(), model.0), (0, 0));
            assert_eq!(
                held_journal_bytes(run.journal_for_split_tests(), &fixture.0.join("children")),
                journal_before
            );
            next.monotonic_micros = time + 1;
            checked(run.step(&encoder, &mut model, next, || time + 1));
            assert_eq!(model.0, 1);
        }
        assert_eq!(
            held_journal_bytes(&mut source.journal, &source.fixture.0.join("source")),
            before
        );
    }
    let source = Source::at_generation(u64::MAX);
    assert!(matches!(
        source.prepare(children()),
        Err(CellExecutionError::CapacityExceeded)
    ));
}

#[test]
fn exact_genesis_preserves_reachable_low_bits_and_population_cold_successors() {
    let mut source = Source::new();
    let original = checked(source.journal.snapshot(&source.spec.scope));
    let parent = original
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    assert_eq!(parent.trace_q61(), &[2, -2, 8, -8]);
    let q24_roundtrip: Vec<_> = parent
        .trace_q24()
        .map(|x| i128::from(x) * (1_i128 << 37))
        .collect();
    assert_eq!(q24_roundtrip, vec![0; 4]);
    assert_ne!(q24_roundtrip, parent.trace_q61());
    let source_bytes = held_journal_bytes(&mut source.journal, &source.fixture.0.join("source"));
    let source_witness = held_witness_bytes(
        &mut source.journal.witness,
        &source.fixture.0.join("witness"),
    );
    let children = children();
    let specs: Vec<_> = children.iter().map(|c| c.partition.clone()).collect();
    let genesis = checked(source.prepare(children.clone()));
    let left_files = Fixture::new();
    let right_files = Fixture::new();
    let mut left = checked(TraceRun::open_with_split_genesis(
        left_files.file("children"),
        left_files.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    let right = checked(TraceRun::open_with_split_genesis(
        right_files.file("children"),
        right_files.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    assert_eq!(
        checked(left.split_genesis_receipt()),
        checked(right.split_genesis_receipt())
    );
    for child in &children {
        let state = checked(right.snapshot(&child.partition.scope));
        let checkpoint = state
            .checkpoint
            .unwrap_or_else(|| panic!("missing child seed"));
        let projected: Vec<_> = child
            .indices
            .iter()
            .map(|&i| parent.trace_q61()[i])
            .collect();
        assert_eq!(checkpoint.trace_q61(), projected);
        assert_eq!(
            (
                checkpoint.sequence(),
                checkpoint.monotonic_micros(),
                state.revision
            ),
            (3, 12, 1)
        );
    }
    drop(right);
    let mut right = checked(TraceRun::reopen_with_split_genesis(
        right_files.file("children"),
        right_files.witness(),
        source.spec.clone(),
        specs,
        genesis.identity(),
        /*max_records*/ 64,
    ));
    let left_encoder = RawEncoder::default();
    let right_encoder = RawEncoder::default();
    let mut left_model = Echo::default();
    let mut right_model = Echo::default();
    let mut continued_parent = Source::new();
    assert_eq!(
        checked(
            continued_parent
                .journal
                .snapshot(&continued_parent.spec.scope)
        ),
        original
    );
    let parent_input = raw_input(
        &continued_parent.spec,
        "parent-next",
        /*time*/ 13,
        &[1, -1, 3, -3],
    );
    let prepared = checked(prepare_cell_step(
        &continued_parent.spec.definition,
        &continued_parent.journal,
        &continued_parent.encoder,
        parent_input,
        /*now_micros*/ 13,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut continued_parent.journal,
        &mut continued_parent.model,
        /*now_micros*/ 13,
    ));
    checked(commit_cell_step(
        &mut continued_parent.journal,
        checked(decide_cell(inferred, /*now_micros*/ 13)),
        /*now_micros*/ 13,
    ));
    let parent_next = checked(
        continued_parent
            .journal
            .snapshot(&continued_parent.spec.scope),
    )
    .checkpoint
    .unwrap_or_else(|| panic!("missing continued parent"));
    for (child, drive) in children.iter().zip([[3, 1], [-3, -1]]) {
        let next = raw_input(&child.partition, "after-split", /*time*/ 13, &drive);
        assert_eq!(
            checked(left.step(&left_encoder, &mut left_model, next.clone(), || 13)),
            checked(right.step(&right_encoder, &mut right_model, next, || 13))
        );
        let a = checked(left.snapshot(&child.partition.scope));
        let b = checked(right.snapshot(&child.partition.scope));
        assert_eq!(a, b);
        let tau = i128::from(source.spec.definition.native.time_constant_micros);
        let expected: Vec<_> = child
            .indices
            .iter()
            .zip(drive)
            .map(|(&i, u)| {
                (tau * parent.trace_q61()[i] + (1_i128 << 37) * i128::from(u)) / (tau + 1)
            })
            .collect();
        assert_eq!(
            child
                .indices
                .iter()
                .map(|&i| parent_next.trace_q61()[i])
                .collect::<Vec<_>>(),
            expected
        );
        assert_eq!(
            b.checkpoint
                .unwrap_or_else(|| panic!("missing successor"))
                .trace_q61(),
            expected
        );
    }
    assert_eq!(*left_encoder.0.borrow(), *right_encoder.0.borrow());
    assert_eq!(
        (
            source.model.0,
            left_model.0,
            right_model.0,
            continued_parent.model.0
        ),
        (3, 2, 2, 4)
    );
    assert_eq!(
        checked(source.journal.snapshot(&source.spec.scope)),
        original
    );
    assert_eq!(
        held_journal_bytes(&mut source.journal, &source.fixture.0.join("source")),
        source_bytes
    );
    assert_eq!(
        held_witness_bytes(
            &mut source.journal.witness,
            &source.fixture.0.join("witness")
        ),
        source_witness
    );
}

#[test]
fn retained_checkpoint_bounds_survive_recomputed_checksums() {
    use crate::cell_journal_codec::Reader;
    let source = Source::new();
    let original = checked(source.prepare(children()));
    let mut read = Reader(&original.payload[9..]);
    checked(read.id());
    checked(read.id());
    checked(read.digest());
    checked(read.digest());
    checked(read.u64());
    for _ in 0..4 {
        checked(read.digest());
    }
    checked(read.u64());
    checked(read.digest());
    checked(read.u64());
    checked(read.u64());
    let start = original.payload.len() - read.0.len();
    let state_bytes = checked(source.journal.snapshot(&source.spec.scope))
        .checkpoint
        .unwrap_or_else(|| panic!("missing source"))
        .bounded_encoded_bytes();
    // Malformed retained material, not a fabricated source-owner success.
    for (field, bytes) in [
        (192, u64::MAX.to_be_bytes().to_vec()),
        (200, (u64::MAX - 1).to_be_bytes().to_vec()),
        (208, u64::MAX.to_be_bytes().to_vec()),
        (216, ((1_i128 << 64) + 1).to_be_bytes().to_vec()),
        (216, i128::MIN.to_be_bytes().to_vec()),
    ] {
        let mut changed = original.clone();
        changed.payload[start + field..start + field + bytes.len()].copy_from_slice(&bytes);
        let mut binding = b"hepta.cell.temporal-trace.checkpoint.v2".to_vec();
        binding.extend_from_slice(&changed.payload[start..start + state_bytes - 32]);
        changed.payload[start + state_bytes - 32..start + state_bytes]
            .copy_from_slice(Digest32::of_bytes(&binding).as_array());
        let fixture = Fixture::new();
        assert!(
            TraceRun::open_with_split_genesis(
                fixture.file("children"),
                fixture.witness(),
                changed,
                /*max_records*/ 64
            )
            .is_err()
        );
        assert_eq!(
            checked(std::fs::metadata(fixture.0.join("children"))).len(),
            0
        );
        assert_eq!(checked(fixture.witness().current()), None);
    }
    let mut oversized = original;
    oversized
        .payload
        .resize(crate::cell_journal_codec::MAX_FRAME_BYTES + 1, 0);
    let fixture = Fixture::new();
    assert!(
        TraceRun::open_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            oversized,
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(
        checked(std::fs::metadata(fixture.0.join("children"))).len(),
        0
    );
}

#[test]
fn cold_open_rejects_changed_source_legacy_mode_and_oversized_frame() {
    let source = Source::new();
    let genesis = checked(source.prepare(children()));
    let targets = genesis.targets.clone();
    let fixture = Fixture::new();
    drop(checked(TraceJournal::open_with_split_genesis(
        fixture.file("children"),
        fixture.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    )));
    let bytes = checked(fs::read(fixture.0.join("children")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    let mut changed_source = source.spec.clone();
    changed_source.source_frontier = d("different-original-frontier");
    assert!(matches!(
        TraceJournal::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            changed_source,
            targets.clone(),
            genesis.identity(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    assert!(matches!(
        TraceJournal::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            source.spec.clone(),
            targets.clone(),
            d("wrong-genesis"),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        TraceJournal::open(
            fixture.file("children"),
            fixture.witness(),
            targets.clone(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("children"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    let mut oversized = bytes;
    oversized[72..76].copy_from_slice(&u32::MAX.to_be_bytes());
    checked(fs::write(fixture.0.join("children"), &oversized));
    assert!(matches!(
        TraceJournal::reopen_with_split_genesis(
            fixture.file("children"),
            fixture.witness(),
            source.spec,
            targets,
            genesis.identity(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("children"))), oversized);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
}

#[path = "cell_temporal_split_fault_tests.rs"]
mod faults;

#[path = "cell_temporal_split_process_tests.rs"]
mod process_tests;

#[path = "cell_parent_fence_tests.rs"]
mod parent_fence;

#[path = "cell_parent_fence_fault_tests.rs"]
mod parent_fence_faults;
