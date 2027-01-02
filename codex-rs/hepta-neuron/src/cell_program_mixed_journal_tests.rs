//! Discrete programs and sparse states retain their own transitions in one journal.
//! These transports are fixtures; no daemon or device-effect adoption is claimed.
use super::*;
use crate::cell_test_support::Encoder;
use crate::cell_test_support::RecordedControl;
use pretty_assertions::assert_eq;

const MIXED: &str = "program-mixed-journal";
type MixedRun = CellPopulationRunV1<FileAnchorWitnessStore, CellMixedKernelV1>;
type MixedJournal = CellOwnerJournalV1<FileAnchorWitnessStore, CellMixedKernelV1>;
type Table = Vec<CellJournalPartitionV1<CellMixedKernelV1>>;

fn program() -> CellDefinitionV1<ProgramCellConfigV1> {
    let mut value = program_definition(&numeric());
    value.runtime.encoder_digest = d("program-event-input");
    value
}

fn peer_scope() -> CellScopeV1 {
    let mut value = scope("run1");
    value.cell_id = id("sparse-peer");
    value
}

fn peer() -> CellDefinitionV1 {
    let mut value = definition();
    value.cell_id = peer_scope().cell_id;
    value
}

fn table() -> Table {
    let program = program();
    let peer = peer();
    let original = [
        checked(program.semantic_digest()),
        checked(peer.semantic_digest()),
    ];
    let definitions = [program.into_mixed(), peer.into_mixed()];
    definitions
        .into_iter()
        .zip([scope("run1"), peer_scope()])
        .zip(original)
        .map(|((definition, scope), digest)| {
            assert_eq!(checked(definition.semantic_digest()), digest);
            CellJournalPartitionV1 {
                scope,
                definition,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn open_mixed(fixture: &Fixture, table: Table) -> Result<MixedRun, CellExecutionError> {
    MixedRun::open_with_kernel(
        fixture.file(MIXED),
        fixture.witness(),
        table,
        /*max_records*/ 64,
    )
}

struct MixedEncoder(EventEncoder);

impl CellInputEncoderV1<CellMixedKernelV1> for MixedEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if query.encoder_digest == d("program-event-input") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::Program(value)) => Some(value.as_ref()),
                Some(CellMixedCheckpointV1::Sparse(_))
                | Some(CellMixedCheckpointV1::Temporal(_))
                | Some(CellMixedCheckpointV1::TemporalV2(_))
                | Some(CellMixedCheckpointV1::PhaseBelief(_))
                | Some(CellMixedCheckpointV1::PhasePairProgram(_)) => {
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
        } else {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::Sparse(value)) => Some(value.as_ref()),
                Some(CellMixedCheckpointV1::Program(_))
                | Some(CellMixedCheckpointV1::Temporal(_))
                | Some(CellMixedCheckpointV1::TemporalV2(_))
                | Some(CellMixedCheckpointV1::PhaseBelief(_))
                | Some(CellMixedCheckpointV1::PhasePairProgram(_)) => {
                    return Err(CellExecutionError::StateTransitionRejected);
                }
                None => None,
            };
            Encoder.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        }
    }
}

struct MixedTransport {
    program: NumericTransport,
    sparse: RecordedControl,
}

impl NeuronInferenceControlPort for MixedTransport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if request.encoder_digest == d("program-event-input") {
            self.program.execute_feature(request)
        } else {
            self.sparse.execute_feature(request)
        }
    }
}

impl CellInferenceReadbackPortV1 for MixedTransport {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        if request.encoder_digest == d("program-event-input") {
            self.program.read_feature(request)
        } else {
            self.sparse.read_feature(request)
        }
    }
}

#[test]
fn program_and_sparse_cold_reopen_match_their_typed_owners_without_redispatch() {
    let fixture = Fixture::new();
    let program_fixture = Fixture::new();
    let sparse_fixture = Fixture::new();
    let encoder = MixedEncoder(EventEncoder(Cell::new(/*value*/ 0)));
    let reference_encoder = EventEncoder(Cell::new(/*value*/ 0));
    let mut transport = MixedTransport {
        program: NumericTransport::default(),
        sparse: RecordedControl::new(),
    };
    let mut program_transport = NumericTransport::default();
    let mut sparse_transport = RecordedControl::new();
    let mut program_owner = checked(CellPopulationRunV1::open_with_kernel(
        program_fixture.file(MIXED),
        program_fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: program(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    let mut sparse_owner = checked(CellPopulationRunV1::open(
        sparse_fixture.file(MIXED),
        sparse_fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: peer_scope(),
            definition: peer(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    let mut last = None;
    for (operation, time, event) in [("first", 10, 0), ("priority", 30, 2), ("fallback", 50, 2)] {
        let mut mixed = checked(open_mixed(&fixture, table()));
        assert!(!checked(mixed.uses_sparse_checkpoint(&scope("run1"))));
        assert!(checked(mixed.uses_sparse_checkpoint(&peer_scope())));
        let query = request(operation, time, event);
        let receipt = checked(mixed.step(&encoder, &mut transport, query.clone(), || time + 1));
        assert_eq!(
            receipt,
            checked(program_owner.step(
                &reference_encoder,
                &mut program_transport,
                query.clone(),
                || time + 1
            ))
        );
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        let state = checked(mixed.snapshot(&scope("run1")));
        let Some(CellMixedCheckpointV1::Program(checkpoint)) = state.checkpoint.as_ref() else {
            panic!("missing typed program checkpoint")
        };
        assert_eq!(
            Some(checkpoint.as_ref()),
            checked(program_owner.snapshot(&scope("run1")))
                .checkpoint
                .as_ref()
        );
        assert_eq!(
            checked(mixed.step(&encoder, &mut transport, query.clone(), || time + 2)),
            receipt
        );
        let mut conflict = query;
        conflict.observation = vec![(event + 1) % 3];
        assert!(
            mixed
                .step(&encoder, &mut transport, conflict, || time + 2)
                .is_err()
        );
        let mut peer_query = input("run1");
        peer_query.scope = peer_scope();
        peer_query.operation_id = id(operation);
        peer_query.monotonic_micros = time;
        peer_query.deadline_micros = time + 90;
        assert_eq!(
            checked(mixed.step(&encoder, &mut transport, peer_query.clone(), || time + 1)),
            checked(sparse_owner.step(&Encoder, &mut sparse_transport, peer_query, || time + 1))
        );
        let sparse = checked(mixed.snapshot(&peer_scope()));
        let Some(CellMixedCheckpointV1::Sparse(checkpoint)) = sparse.checkpoint.as_ref() else {
            panic!("missing typed sparse checkpoint")
        };
        assert_eq!(
            Some(checkpoint.as_ref()),
            checked(sparse_owner.snapshot(&peer_scope()))
                .checkpoint
                .as_ref()
        );
        last = Some((state, sparse));
    }
    let restored = checked(open_mixed(&fixture, table()));
    assert_eq!(
        Some((
            checked(restored.snapshot(&scope("run1"))),
            checked(restored.snapshot(&peer_scope()))
        )),
        last
    );
    assert_eq!(
        (
            transport.program.calls,
            transport.program.reads,
            encoder.0.0.get()
        ),
        (3, 0, 3)
    );
    assert_eq!(
        (transport.sparse.executions, transport.sparse.reads),
        (3, 0)
    );
    assert_eq!(
        (program_transport.calls, sparse_transport.executions),
        (3, 3)
    );
}

#[test]
fn mixed_program_rejects_checkpoint_substitution_and_changed_table_on_reopen() {
    let fixture = Fixture::new();
    let encoder = MixedEncoder(EventEncoder(Cell::new(/*value*/ 0)));
    let mut transport = MixedTransport {
        program: NumericTransport::default(),
        sparse: RecordedControl::new(),
    };
    let mut mixed = checked(open_mixed(&fixture, table()));
    checked(mixed.step(
        &encoder,
        &mut transport,
        request("first", /*time*/ 10, /*event*/ 0),
        || 11,
    ));
    let mut query = input("run1");
    query.scope = peer_scope();
    checked(mixed.step(&encoder, &mut transport, query, || 11));
    let snapshots = [
        checked(mixed.snapshot(&scope("run1"))),
        checked(mixed.snapshot(&peer_scope())),
    ];
    for (snapshot, other) in snapshots
        .iter()
        .zip([peer().into_mixed(), program().into_mixed()])
    {
        let frontier = CellKernelFrontierV1 {
            scope: snapshot.scope.digest(),
            objective: d("objective"),
            body: other.bundle_digest,
            sequence: 2,
            monotonic_micros: 30,
        };
        assert!(matches!(
            other
                .native
                .validate_frontier(&frontier, snapshot.checkpoint.as_ref()),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
    let Some(program_checkpoint) = snapshots[0].checkpoint.clone() else {
        panic!("missing program checkpoint")
    };
    assert!(matches!(
        program_checkpoint.into_sparse_checkpoint(),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    drop(mixed);
    let journal_bytes = checked(std::fs::read(fixture.0.join(MIXED)));
    let witness_bytes = checked(std::fs::read(fixture.0.join("witness")));
    let mut changed = numeric();
    changed["update_weights"][1] = serde_json::json!(0);
    let mut edited = program_definition(&changed);
    edited.runtime.encoder_digest = d("program-event-input");
    let mut edited_table = table();
    edited_table[0].definition = edited.into_mixed();
    assert!(matches!(
        open_mixed(&fixture, edited_table),
        Err(CellExecutionError::JournalCorrupt)
    ));
    let mut substituted = table();
    substituted[0].definition = definition().into_mixed();
    assert!(matches!(
        open_mixed(&fixture, substituted),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(fixture.0.join(MIXED))), journal_bytes);
    assert_eq!(
        checked(std::fs::read(fixture.0.join("witness"))),
        witness_bytes
    );
    let restored = checked(open_mixed(&fixture, table()));
    assert_eq!(
        [
            checked(restored.snapshot(&scope("run1"))),
            checked(restored.snapshot(&peer_scope()))
        ],
        snapshots
    );
    assert_eq!(
        (transport.program.calls, transport.sparse.executions),
        (1, 1)
    );
}

#[test]
fn mixed_pending_program_readback_reopens_original_state_and_preserves_deadline() {
    let fixture = Fixture::new();
    let definition = program().into_mixed();
    let encoder = MixedEncoder(EventEncoder(Cell::new(/*value*/ 0)));
    let mut transport = MixedTransport {
        program: NumericTransport::default(),
        sparse: RecordedControl::new(),
    };
    let input = request("pending", /*time*/ 10, /*event*/ 0);
    let mut journal = checked(MixedJournal::open(
        fixture.file(MIXED),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ));
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        input.clone(),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut transport,
        /*now_micros*/ 11,
    ));
    drop(inferred);
    drop(journal);
    let mut journal = checked(MixedJournal::open(
        fixture.file(MIXED),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ));
    let recovered = checked(recover_cell_inference(
        &definition,
        &journal,
        &encoder,
        input.clone(),
        &mut transport,
        /*now_micros*/ 100,
    ));
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 101));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 102,
    ));
    assert_eq!((transport.program.calls, transport.program.reads), (1, 1));
    assert_eq!(
        (transport.sparse.executions, transport.sparse.reads),
        (0, 0)
    );
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert!(checked(journal.pending_inference(&input.scope)).is_none());
    let snapshot = checked(journal.snapshot(&input.scope));
    let Some(CellMixedCheckpointV1::Program(checkpoint)) = snapshot.checkpoint.as_ref() else {
        panic!("pending recovery lost program checkpoint kind")
    };
    assert_eq!(checkpoint.state_bits(), &[1, 0]);
    drop(journal);
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&input.scope)),
        snapshot
    );
}
