//! Mixed dispatch preserves the four phase probabilities and original owner time.
//! Observation transports below are fixtures, not daemon or device qualification.
use super::*;
use crate::cell_test_support::Encoder as SparseEncoder;
use crate::cell_test_support::RecordedControl;
use pretty_assertions::assert_eq;

const MIXED: &str = "phase-mixed-journal";
type MixedRun = CellPopulationRunV1<FileAnchorWitnessStore, CellMixedKernelV1>;
type MixedJournal = CellOwnerJournalV1<FileAnchorWitnessStore, CellMixedKernelV1>;
type Table = Vec<CellJournalPartitionV1<CellMixedKernelV1>>;

fn phase() -> CellDefinitionV1<PhaseBeliefConfigV1> {
    let mut value = phase_base_definition(NUMERIC);
    value.runtime.encoder_digest = d("phase-observation-input");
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
    let phase = phase();
    let peer = peer();
    let original = [
        checked(phase.semantic_digest()),
        checked(peer.semantic_digest()),
    ];
    [phase.into_mixed(), peer.into_mixed()]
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

struct MixedEncoder(Encoder);

impl CellInputEncoderV1<CellMixedKernelV1> for MixedEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if query.encoder_digest == d("phase-observation-input") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::PhaseBelief(value)) => Some(value.as_ref()),
                Some(CellMixedCheckpointV1::Sparse(_))
                | Some(CellMixedCheckpointV1::Temporal(_))
                | Some(CellMixedCheckpointV1::TemporalV2(_))
                | Some(CellMixedCheckpointV1::Program(_))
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
                Some(CellMixedCheckpointV1::Temporal(_))
                | Some(CellMixedCheckpointV1::TemporalV2(_))
                | Some(CellMixedCheckpointV1::Program(_))
                | Some(CellMixedCheckpointV1::PhaseBelief(_))
                | Some(CellMixedCheckpointV1::PhasePairProgram(_)) => {
                    return Err(CellExecutionError::StateTransitionRejected);
                }
                None => None,
            };
            SparseEncoder.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        }
    }
}

#[derive(Default)]
struct RetainedTransport {
    inner: Transport,
    reads: usize,
    receipt: Option<NeuronFeatureReceiptV1>,
}

impl NeuronInferenceControlPort for RetainedTransport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let receipt = self.inner.execute_feature(request)?;
        self.receipt = Some(receipt.clone());
        Ok(receipt)
    }
}

struct MixedTransport {
    phase: RetainedTransport,
    sparse: RecordedControl,
}

impl MixedTransport {
    fn new() -> Self {
        Self {
            phase: RetainedTransport::default(),
            sparse: RecordedControl::new(),
        }
    }
}

impl NeuronInferenceControlPort for MixedTransport {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if request.encoder_digest == d("phase-observation-input") {
            self.phase.execute_feature(request)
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
        if request.encoder_digest == d("phase-observation-input") {
            self.phase.reads += 1;
            Ok(self.phase.receipt.clone())
        } else {
            self.sparse.read_feature(request)
        }
    }
}

#[test]
fn phase_and_sparse_mixed_cold_reopen_preserves_full_typed_state_and_no_redispatch() {
    let fixture = Fixture::new();
    let reference_fixture = Fixture::new();
    let encoder = MixedEncoder(Encoder(Cell::new(/*value*/ 0)));
    let reference_encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = MixedTransport::new();
    let mut reference_transport = Transport::default();
    let mut reference = checked(CellPopulationRunV1::open_with_kernel(
        reference_fixture.file(MIXED),
        reference_fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: phase(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    let mut last = None;
    for (operation, time, observations) in [
        ("first", 10, [2, 1]),
        ("second", 400010, [1, 0]),
        ("third", 900010, [1, 1]),
    ] {
        let mut mixed = checked(open_mixed(&fixture, table()));
        assert!(!checked(mixed.uses_sparse_checkpoint(&scope("run1"))));
        assert!(checked(mixed.uses_sparse_checkpoint(&peer_scope())));
        let query = request(operation, time, observations);
        let receipt = checked(mixed.step(&encoder, &mut transport, query.clone(), || time + 1));
        assert_eq!(
            receipt,
            checked(reference.step(
                &reference_encoder,
                &mut reference_transport,
                query.clone(),
                || time + 1,
            ))
        );
        let state = checked(mixed.snapshot(&scope("run1")));
        let Some(CellMixedCheckpointV1::PhaseBelief(checkpoint)) = state.checkpoint.as_ref() else {
            panic!("missing full phase checkpoint")
        };
        assert_eq!(
            Some(checkpoint.as_ref()),
            checked(reference.snapshot(&scope("run1")))
                .checkpoint
                .as_ref()
        );
        if operation == "first" {
            // Zero elapsed time and dyadic emissions preserve an exact Q24 initial state.
            assert!(
                checkpoint
                    .probabilities()
                    .iter()
                    .all(|p| (p * Q as f64).fract() == 0.0)
            );
        } else {
            // Continuous propagation must retain probability bits beyond Q24 precision.
            assert!(
                checkpoint
                    .probabilities()
                    .iter()
                    .any(|p| (p * Q as f64).fract() != 0.0)
            );
        }
        assert_eq!(
            checked(mixed.step(&encoder, &mut transport, query.clone(), || time + 2)),
            receipt
        );
        let mut conflicting = query;
        conflicting.observation[0] = (conflicting.observation[0] + 1) % 3;
        assert!(
            mixed
                .step(&encoder, &mut transport, conflicting, || time + 2)
                .is_err()
        );
        let mut sparse = input("run1");
        sparse.scope = peer_scope();
        sparse.operation_id = id(operation);
        sparse.monotonic_micros = time;
        sparse.deadline_micros = time + 90;
        checked(mixed.step(&encoder, &mut transport, sparse, || time + 1));
        last = Some((state, checked(mixed.snapshot(&peer_scope()))));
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
            transport.phase.inner.calls,
            transport.phase.reads,
            encoder.0.0.get()
        ),
        (3, 0, 3)
    );
    assert_eq!(
        (
            transport.sparse.executions,
            transport.sparse.reads,
            reference_transport.calls
        ),
        (3, 0, 3)
    );
}

#[test]
fn phase_mixed_table_rejects_state_kind_and_rate_substitution_without_journal_write() {
    let fixture = Fixture::new();
    let encoder = MixedEncoder(Encoder(Cell::new(/*value*/ 0)));
    let mut transport = MixedTransport::new();
    let mut mixed = checked(open_mixed(&fixture, table()));
    checked(mixed.step(
        &encoder,
        &mut transport,
        request("first", /*time*/ 10, [2, 1]),
        || 11,
    ));
    let saved = checked(mixed.snapshot(&scope("run1")));
    let wrong_kernel = peer().into_mixed();
    let frontier = CellKernelFrontierV1 {
        scope: saved.scope.digest(),
        objective: d("objective"),
        body: wrong_kernel.bundle_digest,
        sequence: 2,
        monotonic_micros: 400010,
    };
    assert!(matches!(
        wrong_kernel
            .native
            .validate_frontier(&frontier, saved.checkpoint.as_ref()),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert!(matches!(
        saved
            .checkpoint
            .clone()
            .unwrap_or_else(|| panic!("missing phase checkpoint"))
            .into_sparse_checkpoint(),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    drop(mixed);
    let journal = checked(std::fs::read(fixture.0.join(MIXED)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    let mut numeric: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    numeric["rate_bits"] = serde_json::json!(2.0_f32.to_bits());
    let mut edited = phase_base_definition(&checked(serde_json::to_vec(&numeric)));
    edited.runtime.encoder_digest = d("phase-observation-input");
    let mut wrong_table = table();
    wrong_table[0].definition = edited.into_mixed();
    assert!(matches!(
        open_mixed(&fixture, wrong_table),
        Err(CellExecutionError::JournalCorrupt)
    ));
    let mut wrong_table = table();
    wrong_table[0].definition = definition().into_mixed();
    assert!(matches!(
        open_mixed(&fixture, wrong_table),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(fixture.0.join(MIXED))), journal);
    assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&scope("run1"))),
        saved
    );
    assert_eq!(transport.phase.inner.calls, 1);
}

#[path = "cell_phase_mixed_recovery_tests.rs"]
mod recovery_tests;
