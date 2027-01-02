//! Pair mixed dispatch uses the existing journal, exact joint state and clock.
//! Numeric transports are fixtures; this is not device or HIA Pair qualification.
use super::*;
use crate::cell_test_support::Encoder as SparseEncoder;
use crate::cell_test_support::RecordedControl;
use pretty_assertions::assert_eq;
use std::fs::File;

type MixedJournal = CellOwnerJournalV1<FileAnchorWitnessStore, CellMixedKernelV1>;
type Table = Vec<CellJournalPartitionV1<CellMixedKernelV1>>;

#[path = "cell_population_pair_value_tests.rs"]
mod population_value;

fn pair_from(bytes: &[u8]) -> Definition {
    let mut value = pair_definition(bytes);
    value.runtime.encoder_digest = d("pair-observation-input");
    value
}

fn pair() -> Definition {
    pair_from(NUMERIC)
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

fn partition<K: CellKernelV1>(
    definition: CellDefinitionV1<K>,
    scope: CellScopeV1,
) -> CellJournalPartitionV1<K> {
    CellJournalPartitionV1 {
        scope,
        definition,
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn table() -> Table {
    let pair = pair();
    let peer = peer();
    let original = [
        checked(pair.semantic_digest()),
        checked(peer.semantic_digest()),
    ];
    [pair.into_mixed(), peer.into_mixed()]
        .into_iter()
        .zip([scope("run1"), peer_scope()])
        .zip(original)
        .map(|((definition, scope), digest)| {
            assert_eq!(checked(definition.semantic_digest()), digest);
            partition(definition, scope)
        })
        .collect()
}

fn open_mixed(fixture: &Fixture, specs: Table) -> Result<MixedJournal, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(JOURNAL),
        fixture.witness(),
        specs,
        /*max_records*/ 64,
    )
}

fn open_single<K: CellKernelV1>(
    fixture: &Fixture,
    definition: CellDefinitionV1<K>,
    scope: CellScopeV1,
) -> CellOwnerJournalV1<FileAnchorWitnessStore, K> {
    checked(CellOwnerJournalV1::open(
        fixture.file(JOURNAL),
        fixture.witness(),
        vec![partition(definition, scope)],
        /*max_records*/ 64,
    ))
}

fn wrap_snapshot<K: CellKernelV1>(
    value: CellOwnerSnapshotV1<K>,
    wrap: impl FnOnce(K::Checkpoint) -> CellMixedCheckpointV1,
) -> CellOwnerSnapshotV1<CellMixedKernelV1> {
    CellOwnerSnapshotV1 {
        scope: value.scope,
        definition_digest: value.definition_digest,
        source_frontier: value.source_frontier,
        writer_epoch: value.writer_epoch,
        revision: value.revision,
        checkpoint: value.checkpoint.map(wrap),
    }
}

fn pair_state(value: &CellOwnerSnapshotV1<CellMixedKernelV1>) -> &PhasePairProgramCheckpointV1 {
    let Some(CellMixedCheckpointV1::PhasePairProgram(checkpoint)) = value.checkpoint.as_ref()
    else {
        panic!("mixed Pair lost its exact joint checkpoint");
    };
    checkpoint
}

struct MixedEncoder {
    pair: Encoder,
    sparse_calls: Cell<usize>,
}

impl MixedEncoder {
    fn new() -> Self {
        Self {
            pair: Encoder(Cell::new(/*value*/ 0)),
            sparse_calls: Cell::new(/*value*/ 0),
        }
    }
}

impl CellInputEncoderV1<CellMixedKernelV1> for MixedEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if query.encoder_digest == d("pair-observation-input") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::PhasePairProgram(value)) => Some(value.as_ref()),
                Some(_) => return Err(CellExecutionError::StateTransitionRejected),
                None => None,
            };
            self.pair.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        } else if query.encoder_digest == d("encoder") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::Sparse(value)) => Some(value.as_ref()),
                Some(_) => return Err(CellExecutionError::StateTransitionRejected),
                None => None,
            };
            self.sparse_calls.set(self.sparse_calls.get() + 1);
            SparseEncoder.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        } else {
            Err(CellExecutionError::InvalidDefinition)
        }
    }
}

struct MixedTransport {
    pair: Transport,
    pair_reads: usize,
    pair_receipt: Option<NeuronFeatureReceiptV1>,
    sparse: RecordedControl,
}

impl MixedTransport {
    fn new() -> Self {
        Self {
            pair: Transport::default(),
            pair_reads: 0,
            pair_receipt: None,
            sparse: RecordedControl::new(),
        }
    }

    fn contacts(&self, encoder: &MixedEncoder) -> (usize, usize, usize, usize, usize, usize) {
        (
            encoder.pair.0.get(),
            encoder.sparse_calls.get(),
            self.pair.calls,
            self.sparse.executions,
            self.pair_reads,
            self.sparse.reads,
        )
    }
}

impl NeuronInferenceControlPort for MixedTransport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if request.encoder_digest == d("pair-observation-input") {
            let receipt = self.pair.execute_feature(request)?;
            self.pair_receipt = Some(receipt.clone());
            Ok(receipt)
        } else if request.encoder_digest == d("encoder") {
            self.sparse.execute_feature(request)
        } else {
            Err(NeuronModelError::Rejected)
        }
    }
}

impl CellInferenceReadbackPortV1 for MixedTransport {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        if request.encoder_digest == d("pair-observation-input") {
            self.pair_reads += 1;
            Ok(self.pair_receipt.clone())
        } else if request.encoder_digest == d("encoder") {
            self.sparse.read_feature(request)
        } else {
            Err(NeuronModelError::Rejected)
        }
    }
}

fn commit_traced<K: CellKernelV1>(
    owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    definition: &CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
    transport: &mut impl NeuronInferenceControlPort,
    input: CellStepInputV1,
) -> (CellDecisionReceiptV1, CellKernelSignalV1) {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    // One extra numerical state check, not an additional transport execution.
    let (checkpoint, signal) = checked(
        definition
            .native
            .step(&proposal.tick, proposal.snapshot.checkpoint.as_ref()),
    );
    assert_eq!(checkpoint, proposal.checkpoint);
    (checked(commit_cell_step(owner, proposal, now + 3)), signal)
}

fn peer_request(operation: &str, time: u64) -> CellStepInputV1 {
    let mut value = input("run1");
    value.scope = peer_scope();
    value.operation_id = id(operation);
    value.monotonic_micros = time;
    value.deadline_micros = time + 90;
    value
}

fn append_history_expectation(
    journal: &MixedJournal,
    receipt: CellDecisionReceiptV1,
    queries: &mut Vec<CellHistoricalCheckpointQueryV1>,
    expected: &mut Vec<CellHistoricalCheckpointV1<CellMixedKernelV1>>,
) {
    let anchor = checked(journal.witness.current())
        .unwrap_or_else(|| panic!("committed Pair journal has no witness"));
    let snapshot = checked(journal.snapshot(&receipt.scope));
    queries.push(CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: anchor,
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    });
    expected.push(CellHistoricalCheckpointV1 {
        commit_frame_anchor: anchor,
        partition_snapshot: snapshot,
        receipt,
    });
}

#[test]
fn phase_pair_mixed_six_kernel_dispatch_rejects_all_30_cross_kind_checkpoints() {
    let base = definition().native;
    let normalization = base.normalization_digest;
    let generation = base.generation;
    let temporal = TemporalTraceConfigV1 {
        model_digest: base.model_digest,
        normalization_digest: normalization,
        generation,
        width: 2,
        time_constant_micros: 10,
    };
    let temporal_v2 = TemporalTraceConfigV2 {
        model_digest: base.model_digest,
        normalization_digest: normalization,
        generation,
        width: 2,
        time_constant_micros: 86_400_000_000,
    };
    let program = checked(ProgramCellConfigV1::parse_numeric(
        SELECTOR,
        normalization,
        generation,
    ));
    let phase = checked(PhaseBeliefConfigV1::parse_numeric(
        include_bytes!("../fixtures/phase_belief_numeric_v1.json"),
        normalization,
        generation,
        d("runtime"),
        d("clock-epoch"),
    ));
    let pair_config = pair().native;
    let kernels = [
        CellMixedKernelV1::from(base),
        CellMixedKernelV1::from(temporal),
        CellMixedKernelV1::from(temporal_v2),
        CellMixedKernelV1::from(program),
        CellMixedKernelV1::from(phase),
        CellMixedKernelV1::from(pair_config.clone()),
    ];
    let tick = |index: usize| {
        let drive = match index {
            0 => vec![Q; 5],
            1 | 2 => vec![Q; 2],
            3 => vec![0, Q, 0],
            4 => vec![Q, -Q, 0, 0],
            5 => vec![Q, -Q, 0, Q, 0, 0],
            _ => unreachable!(),
        };
        CellKernelTickV1 {
            scope_digest: d("scope"),
            objective_digest: d("objective"),
            ndu_digest: d("ndu"),
            body_digest: d("body"),
            input_digest: d("input"),
            sequence: 1,
            monotonic_micros: START,
            prediction_q24: vec![0; drive.len()],
            drive_q24: drive,
        }
    };
    let results: Vec<_> = kernels
        .iter()
        .enumerate()
        .map(|(index, kernel)| checked(kernel.step(&tick(index), /*previous*/ None)))
        .collect();
    let (typed, signal) = checked(pair_config.step(&tick(5), /*previous*/ None));
    assert_eq!(
        results[5],
        (
            CellMixedCheckpointV1::PhasePairProgram(Box::new(typed.clone())),
            signal
        )
    );
    assert_eq!(results[5].0.digest(), typed.digest());
    assert_eq!(results[5].0.sequence(), typed.sequence());
    assert_eq!(results[5].0.bounded_encoded_bytes(), 617);
    let mut refused = 0;
    for (target, kernel) in kernels.iter().enumerate() {
        assert_eq!(
            crate::cell_kernel::sealed::Kernel::uses_sparse_checkpoint(kernel),
            target == 0
        );
        let mut next = tick(target);
        next.sequence = 2;
        next.monotonic_micros += 1;
        let frontier = CellKernelFrontierV1 {
            scope: next.scope_digest,
            objective: next.objective_digest,
            body: next.body_digest,
            sequence: next.sequence,
            monotonic_micros: next.monotonic_micros,
        };
        for (source, (checkpoint, _)) in results.iter().enumerate() {
            if source == target {
                checked(kernel.validate_frontier(&frontier, Some(checkpoint)));
                checked(kernel.step(&next, Some(checkpoint)));
            } else {
                assert_eq!(
                    kernel.validate_frontier(&frontier, Some(checkpoint)),
                    Err(CellExecutionError::StateTransitionRejected)
                );
                assert_eq!(
                    kernel.step(&next, Some(checkpoint)),
                    Err(CellExecutionError::StateTransitionRejected)
                );
                refused += 1;
            }
        }
    }
    assert_eq!(refused, 30);
    assert!(results[0].0.clone().into_sparse_checkpoint().is_ok());
    for (checkpoint, _) in &results[1..] {
        assert_eq!(
            checkpoint.clone().into_sparse_checkpoint(),
            Err(CellExecutionError::IncompatibleBundle)
        );
    }
}

#[test]
fn phase_pair_mixed_interleaving_cold_history_and_readback_match_typed_owners() {
    let fixture = Fixture::new();
    let pair_fixture = Fixture::new();
    let peer_fixture = Fixture::new();
    let encoder = MixedEncoder::new();
    let pair_encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = MixedTransport::new();
    let mut pair_transport = Transport::default();
    let mut peer_transport = RecordedControl::new();
    let pair_definition = pair();
    let mixed_pair = pair_definition.clone().into_mixed();
    let peer_definition = peer();
    let mixed_peer = peer_definition.clone().into_mixed();
    let mut pair_owner = open_single(&pair_fixture, pair_definition.clone(), scope("run1"));
    let mut peer_owner = open_single(&peer_fixture, peer_definition.clone(), peer_scope());
    let mut queries = Vec::new();
    let mut expected = Vec::new();
    let mut last = None;
    for (operation, time, observations, goal) in [
        ("first", START, [2, 0], Goal::Fast),
        ("second", START + 400_000, [1, 2], Goal::Slow),
        ("third", START + 900_000, [0, 1], Goal::Keep),
    ] {
        let mut mixed = checked(open_mixed(&fixture, table()));
        let peer_before = checked(mixed.snapshot(&peer_scope()));
        let query = request(operation, time, observations, goal);
        let result = commit_traced(
            &mut mixed,
            &mixed_pair,
            &encoder,
            &mut transport,
            query.clone(),
        );
        assert_eq!(
            result,
            commit_traced(
                &mut pair_owner,
                &pair_definition,
                &pair_encoder,
                &mut pair_transport,
                query.clone(),
            )
        );
        let saved = checked(mixed.snapshot(&scope("run1")));
        assert_eq!(
            saved,
            wrap_snapshot(checked(pair_owner.snapshot(&scope("run1"))), |state| {
                CellMixedCheckpointV1::PhasePairProgram(Box::new(state))
            })
        );
        assert_eq!(checked(mixed.snapshot(&peer_scope())), peer_before);
        assert_eq!(pair_state(&saved).bounded_encoded_bytes(), 617);
        append_history_expectation(&mixed, result.0.clone(), &mut queries, &mut expected);
        let contacts = transport.contacts(&encoder);
        let CellStepEntryV1::Replayed(replayed) = checked(enter_cell_step(
            &mixed_pair,
            &mixed,
            &encoder,
            query.clone(),
            time + 10,
        )) else {
            panic!("mixed Pair re-dispatched a committed operation");
        };
        assert_eq!(*replayed, result.0);
        let mut conflicting = query;
        conflicting.observation[0] = (conflicting.observation[0] + 1) % 3;
        assert!(matches!(
            enter_cell_step(&mixed_pair, &mixed, &encoder, conflicting, time + 10),
            Err(CellExecutionError::OperationConflict)
        ));
        assert_eq!(transport.contacts(&encoder), contacts);
        let peer_query = peer_request(operation, time);
        let peer_result = commit_traced(
            &mut mixed,
            &mixed_peer,
            &encoder,
            &mut transport,
            peer_query.clone(),
        );
        assert_eq!(
            peer_result,
            commit_traced(
                &mut peer_owner,
                &peer_definition,
                &SparseEncoder,
                &mut peer_transport,
                peer_query,
            )
        );
        assert_eq!(checked(mixed.snapshot(&scope("run1"))), saved);
        let peer_saved = checked(mixed.snapshot(&peer_scope()));
        assert_eq!(
            peer_saved,
            wrap_snapshot(checked(peer_owner.snapshot(&peer_scope())), |state| {
                CellMixedCheckpointV1::Sparse(Box::new(state))
            })
        );
        append_history_expectation(&mixed, peer_result.0, &mut queries, &mut expected);
        last = Some((saved, peer_saved));
        // The next iteration opens the retained files with a fresh owner.
    }
    let last = last.unwrap_or_else(|| panic!("no mixed state"));
    assert!(
        pair_state(&last.0)
            .probabilities()
            .iter()
            .any(|p| (p * Q as f64).fract() != 0.0)
    );
    let contacts = transport.contacts(&encoder);
    let before = retained(&fixture);
    let mut reopened = checked(open_mixed(&fixture, table()));
    assert_eq!(
        (
            checked(reopened.snapshot(&scope("run1"))),
            checked(reopened.snapshot(&peer_scope()))
        ),
        last
    );
    let history = checked(reopened.witnessed_history(&queries));
    assert_eq!(history.checkpoints, expected);
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), contacts);
    save_evidence(
        "mixed-interleaved-history",
        &[
            ("mixed", &fixture),
            ("typed-pair", &pair_fixture),
            ("typed-sparse", &peer_fixture),
        ],
        &format!("snapshots={last:?}\nhistory={history:?}\ncontacts={contacts:?}\n"),
    );
    drop(reopened);
    let reader = checked(CellOwnerJournalReadbackV1::open(
        checked(File::open(fixture.0.join(JOURNAL))),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ));
    assert_eq!(
        (
            checked(reader.snapshot(&scope("run1"))),
            checked(reader.snapshot(&peer_scope()))
        ),
        last
    );
    for item in &expected {
        assert_eq!(
            checked(reader.lookup(
                &item.receipt.scope,
                &item.receipt.operation_id,
                item.receipt.semantic_request_digest,
            )),
            Some(item.receipt.clone())
        );
    }
    assert!(checked(reader.pending_inference(&scope("run1"))).is_none());
    assert_eq!(retained(&fixture), before);
    assert_eq!(transport.contacts(&encoder), (3, 3, 3, 3, 0, 0));
    assert_eq!(
        (
            pair_encoder.0.get(),
            pair_transport.calls,
            peer_transport.executions
        ),
        (3, 3, 3)
    );
}

#[path = "cell_phase_pair_mixed_recovery_tests.rs"]
mod recovery;
