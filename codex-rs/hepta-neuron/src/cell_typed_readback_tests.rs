use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::File;
use std::io::Write;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[derive(Clone)]
struct ReadOnlyWitness(Arc<Mutex<Option<JournalAnchor>>>);

impl AnchorWitnessStore for ReadOnlyWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        Ok(*checked(self.0.lock()))
    }

    fn compare_and_swap(
        &mut self,
        _expected: Option<JournalAnchor>,
        _next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        panic!("typed readback must not advance the witness");
    }
}

fn exercise_typed_readback<K: CellKernelV1>(
    definition: CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
) -> CellOwnerSnapshotV1<K> {
    let fixture = Fixture::new();
    let table = vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: definition.clone(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }];
    let mut model = RecordedModel::default();
    let mut owner = checked(open_typed(&fixture, definition.clone()));
    let mut receipts = Vec::new();
    for (operation, time, observation) in [("initial", 10, 0), ("fraction", 20, 1)] {
        receipts.push(commit(
            &mut owner,
            &definition,
            encoder,
            &mut model,
            request(operation, time, observation),
        ));
    }
    let saved = checked(owner.snapshot(&scope("run1")));
    let prepared = checked(prepare_cell_step(
        &definition,
        &owner,
        encoder,
        request("pending", /*time*/ 30, /*observation*/ 1),
        /*now_micros*/ 30,
    ));
    // Dispatch once and leave the original admitted result unresolved. A reader
    // must expose this exact typed admission without repeating the model call.
    drop(checked(infer_cell(
        prepared, &mut owner, &mut model, /*now_micros*/ 31,
    )));
    let pending = checked(owner.pending_inference(&scope("run1")));
    assert!(pending.is_some());
    let acknowledged = checked(owner.witness.current());
    drop(owner);
    let path = fixture.0.join(JOURNAL_FILE);
    let bytes = checked(fs::read(&path));
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let anchor = Arc::new(Mutex::new(acknowledged));
    let witness = ReadOnlyWitness(Arc::clone(&anchor));
    let reader = checked(CellOwnerJournalReadbackV1::open(
        checked(File::open(&path)),
        witness.clone(),
        table.clone(),
        /*max_records*/ 64,
    ));
    let second = checked(CellOwnerJournalReadbackV1::open(
        checked(File::open(&path)),
        witness.clone(),
        table.clone(),
        /*max_records*/ 64,
    ));
    assert_eq!(checked(reader.snapshot(&scope("run1"))), saved);
    assert_eq!(checked(second.pending_inference(&scope("run1"))), pending);
    for receipt in &receipts {
        assert_eq!(
            checked(reader.lookup(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )),
            Some(receipt.clone())
        );
    }
    assert!(matches!(
        CellOwnerJournalV1::open(
            fixture.file(JOURNAL_FILE),
            witness.clone(),
            table.clone(),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    let mut changed = table;
    changed[0].source_frontier = d("different-source-frontier");
    assert!(matches!(
        CellOwnerJournalReadbackV1::open(
            checked(File::open(&path)),
            witness,
            changed,
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    *checked(anchor.lock()) = None;
    assert_eq!(
        reader.snapshot(&scope("run1")),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        reader.pending_inference(&scope("run1")),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        reader.lookup(
            &receipts[0].scope,
            &receipts[0].operation_id,
            receipts[0].semantic_request_digest,
        ),
        Err(CellExecutionError::CommitUncertain)
    );
    drop((reader, second));
    assert_eq!(checked(fs::read(path)), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
    assert_eq!((model.calls, model.reads), (3, 0));
    saved
}

#[test]
fn typed_readback_retains_v2_fractional_state_and_pending_admission() {
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let saved = exercise_typed_readback(definition_v2(), &encoder);
    let state = checked(saved.checkpoint.ok_or("missing checkpoint"));
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    assert_eq!(encoder.0.get(), 3);
}

#[test]
fn typed_readback_keeps_role_binding_and_fractional_state() {
    let base = definition_v2();
    let (description, metrics) =
        super::super::super::roles::describe(&base, codex_hepta_types::CellRoleV1::Predictor);
    let definition = checked(base.bind_role(
        CellFamilyV1::Prediction,
        &scope("run1"),
        description,
        metrics,
    ));
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let saved = exercise_typed_readback(definition, &CellRoleEncoderV1(&encoder));
    let state = checked(saved.checkpoint.ok_or("missing role checkpoint"));
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(encoder.0.get(), 3);
}

struct MixedV2Encoder(TraceEncoderV2);

impl CellInputEncoderV1<CellMixedKernelV1> for MixedV2Encoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let checkpoint = match query.checkpoint {
            Some(CellMixedCheckpointV1::TemporalV2(value)) => Some(value.as_ref()),
            Some(
                CellMixedCheckpointV1::Sparse(_)
                | CellMixedCheckpointV1::Temporal(_)
                | CellMixedCheckpointV1::Program(_)
                | CellMixedCheckpointV1::PhaseBelief(_)
                | CellMixedCheckpointV1::PhasePairProgram(_),
            ) => {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            None => None,
        };
        self.0.encode(&CellEncodingRequestV1 {
            scope: query.scope,
            source_frontier: query.source_frontier,
            encoder_digest: query.encoder_digest,
            observation: query.observation,
            checkpoint,
        })
    }
}

#[test]
fn typed_readback_preserves_the_mixed_checkpoint_variant() {
    let encoder = MixedV2Encoder(TraceEncoderV2(Cell::new(/*value*/ 0)));
    let saved = exercise_typed_readback(definition_v2().into_mixed(), &encoder);
    let Some(CellMixedCheckpointV1::TemporalV2(state)) = saved.checkpoint else {
        panic!("readback changed the checkpoint variant");
    };
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(encoder.0.0.get(), 3);
}

#[test]
fn typed_readback_does_not_acknowledge_or_repair_unwitnessed_tails() {
    let fixture = Fixture::new();
    let definition = definition_v2();
    let table = vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: definition.clone(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }];
    let fail = Arc::new(AtomicBool::new(false));
    let mut owner = checked(CellOwnerJournalV1::open(
        fixture.file(JOURNAL_FILE),
        super::super::super::FailOnce {
            inner: fixture.witness(),
            fail: Arc::clone(&fail),
        },
        table.clone(),
        /*max_records*/ 64,
    ));
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let prepared = checked(prepare_cell_step(
        &definition,
        &owner,
        &encoder,
        request("unwitnessed", /*time*/ 10, /*observation*/ 1),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared, &mut owner, &mut model, /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    let acknowledged = checked(owner.witness.current());
    let path = fixture.0.join(JOURNAL_FILE);
    let accepted_bytes = journal_bytes(&mut owner);
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        commit_cell_step(&mut owner, proposal, /*now_micros*/ 13),
        Err(CellExecutionError::CommitUncertain)
    );
    drop(owner);
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let complete_tail = checked(fs::read(&path));
    assert!(complete_tail.len() > accepted_bytes.len());
    let witness = ReadOnlyWitness(Arc::new(Mutex::new(acknowledged)));
    for expected in [complete_tail, [accepted_bytes, vec![0, 0]].concat()] {
        let mut file = checked(File::create(&path));
        checked(file.write_all(&expected));
        checked(file.sync_all());
        drop(file);
        assert!(matches!(
            CellOwnerJournalReadbackV1::open(
                checked(File::open(&path)),
                witness.clone(),
                table.clone(),
                /*max_records*/ 64,
            ),
            Err(CellExecutionError::CommitUncertain)
        ));
        assert_eq!(checked(fs::read(&path)), expected);
        assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
    }
    assert_eq!((model.calls, model.reads, encoder.0.get()), (1, 0, 1));
}
