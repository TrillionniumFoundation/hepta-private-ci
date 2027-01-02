use super::*;
use crate::cell_test_support::Encoder;
use crate::cell_test_support::RecordedControl;
use pretty_assertions::assert_eq;

type VersionTable = Vec<CellJournalPartitionV1<CellMixedKernelV1>>;

fn version_table() -> VersionTable {
    let mut v1 = temporal_definition();
    v1.native.time_constant_micros = definition_v2().native.time_constant_micros;
    v1.runtime.native_config_digest = checked(v1.native.digest());
    v1.runtime.encoder_digest = d("trace-v1-input");
    [
        v1.into_mixed(),
        definition_v2().into_mixed(),
        definition().into_mixed(),
    ]
    .into_iter()
    .enumerate()
    .map(|(index, mut definition)| {
        let mut scope = scope("run1");
        scope.cell_id = id(&format!("mixed-version-{index}"));
        definition.cell_id = scope.cell_id.clone();
        CellJournalPartitionV1 {
            scope,
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }
    })
    .collect()
}

fn open_versions(
    fixture: &Fixture,
    table: VersionTable,
) -> CellOwnerJournalV1<FileAnchorWitnessStore, CellMixedKernelV1> {
    checked(CellOwnerJournalV1::open(
        fixture.file("mixed-versions"),
        fixture.witness(),
        table,
        /*max_records*/ 64,
    ))
}

struct VersionEncoders {
    v1: TraceEncoder,
    v2: TraceEncoderV2,
}

impl CellInputEncoderV1<CellMixedKernelV1> for VersionEncoders {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if query.encoder_digest == d("trace-v1-input") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::Temporal(value)) => Some(value.as_ref()),
                Some(
                    CellMixedCheckpointV1::Sparse(_)
                    | CellMixedCheckpointV1::TemporalV2(_)
                    | CellMixedCheckpointV1::Program(_)
                    | CellMixedCheckpointV1::PhaseBelief(_)
                    | CellMixedCheckpointV1::PhasePairProgram(_),
                ) => {
                    return Err(CellExecutionError::StateTransitionRejected);
                }
                None => None,
            };
            self.v1.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        } else if query.encoder_digest == d("trace-v2-input") {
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
            self.v2.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint,
            })
        } else if query.encoder_digest == d("encoder") {
            let checkpoint = match query.checkpoint {
                Some(CellMixedCheckpointV1::Sparse(value)) => Some(value.as_ref()),
                Some(
                    CellMixedCheckpointV1::Temporal(_)
                    | CellMixedCheckpointV1::TemporalV2(_)
                    | CellMixedCheckpointV1::Program(_)
                    | CellMixedCheckpointV1::PhaseBelief(_)
                    | CellMixedCheckpointV1::PhasePairProgram(_),
                ) => {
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
        } else {
            Err(CellExecutionError::EncodingMismatch)
        }
    }
}

struct VersionControl {
    trace: RecordedModel,
    sparse: RecordedControl,
}

impl NeuronInferenceControlPort for VersionControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if request.encoder_digest == d("trace-v1-input")
            || request.encoder_digest == d("trace-v2-input")
        {
            self.trace.execute_feature(request)
        } else if request.encoder_digest == d("encoder") {
            self.sparse.execute_feature(request)
        } else {
            Err(NeuronModelError::Rejected)
        }
    }
}

fn version_input(index: usize, scope: &CellScopeV1, time: u64, observation: u8) -> CellStepInputV1 {
    let operation = format!("version-{index}-{time}");
    let mut value = if index == 2 {
        let mut value = input("run1");
        value.operation_id = id(&operation);
        value.monotonic_micros = time;
        value.deadline_micros = time + 90;
        value
    } else {
        request(&operation, time, observation)
    };
    value.scope = scope.clone();
    value
}

#[test]
fn sparse_v1_and_v2_reopen_in_one_journal_without_changing_checkpoint_kinds() {
    let fixture = Fixture::new();
    let table = version_table();
    let encoders = VersionEncoders {
        v1: TraceEncoder(Cell::new(/*value*/ 0)),
        v2: TraceEncoderV2(Cell::new(/*value*/ 0)),
    };
    let mut model = VersionControl {
        trace: RecordedModel::default(),
        sparse: RecordedControl::new(),
    };
    let mut owner = open_versions(&fixture, table.clone());
    for (time, observation) in [(10, 0), (20, 1)] {
        for (index, spec) in table.iter().enumerate() {
            commit(
                &mut owner,
                &spec.definition,
                &encoders,
                &mut model,
                version_input(index, &spec.scope, time, observation),
            );
        }
    }
    let snapshots: Vec<_> = table
        .iter()
        .map(|spec| checked(owner.snapshot(&spec.scope)))
        .collect();
    assert!(matches!(
        &snapshots[0].checkpoint,
        Some(CellMixedCheckpointV1::Temporal(_))
    ));
    assert!(matches!(
        &snapshots[2].checkpoint,
        Some(CellMixedCheckpointV1::Sparse(_))
    ));
    let Some(CellMixedCheckpointV1::TemporalV2(state)) = &snapshots[1].checkpoint else {
        panic!("missing V2 checkpoint");
    };
    assert!(state.trace_q61()[0] > 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    let bytes = journal_bytes(&mut owner);
    drop(owner);
    let mut owner = open_versions(&fixture, table.clone());
    let restored: Vec<_> = table
        .iter()
        .map(|spec| checked(owner.snapshot(&spec.scope)))
        .collect();
    assert_eq!(restored, snapshots);
    assert_eq!(journal_bytes(&mut owner), bytes);
    assert_eq!(
        (
            model.trace.calls,
            model.trace.reads,
            model.sparse.executions,
            model.sparse.reads
        ),
        (4, 0, 2, 0)
    );
    for (index, spec) in table.iter().enumerate() {
        commit(
            &mut owner,
            &spec.definition,
            &encoders,
            &mut model,
            version_input(
                index,
                &spec.scope,
                /*time*/ 8212,
                /*observation*/ 1,
            ),
        );
    }
    let final_state = checked(owner.snapshot(&table[1].scope)).checkpoint;
    let Some(CellMixedCheckpointV1::TemporalV2(state)) = final_state else {
        panic!("V2 checkpoint kind changed");
    };
    assert!(state.trace_q24().next().unwrap_or(0) > 0);
    assert_eq!((model.trace.calls, model.sparse.executions), (6, 3));
    assert_eq!((encoders.v1.0.get(), encoders.v2.0.get()), (3, 3));
}

#[test]
fn every_mixed_checkpoint_kind_mismatch_is_rejected_without_conversion() {
    let kernels = [
        CellMixedKernelV1::from(definition().native),
        CellMixedKernelV1::from(temporal_definition().native),
        CellMixedKernelV1::from(definition_v2().native),
    ];
    let input_for = |index| {
        let width = if index == 0 { 5 } else { 2 };
        CellKernelTickV1 {
            scope_digest: d("scope"),
            objective_digest: d("objective"),
            ndu_digest: d("ndu"),
            body_digest: d("body"),
            input_digest: d("input"),
            sequence: 1,
            monotonic_micros: 10,
            drive_q24: vec![Q; width],
            prediction_q24: vec![0; width],
        }
    };
    let checkpoints: Vec<_> = kernels
        .iter()
        .enumerate()
        .map(|(index, kernel)| checked(kernel.step(&input_for(index), /*previous*/ None)).0)
        .collect();
    for (target, kernel) in kernels.iter().enumerate() {
        let mut input = input_for(target);
        input.sequence = 2;
        input.monotonic_micros = 11;
        let frontier = CellKernelFrontierV1 {
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
        };
        for (source, checkpoint) in checkpoints.iter().enumerate() {
            if target != source {
                assert_eq!(
                    kernel.validate_frontier(&frontier, Some(checkpoint)),
                    Err(CellExecutionError::StateTransitionRejected)
                );
                assert_eq!(
                    kernel.step(&input, Some(checkpoint)),
                    Err(CellExecutionError::StateTransitionRejected)
                );
            }
        }
    }
    assert!(checkpoints[0].clone().into_sparse_checkpoint().is_ok());
    for state in &checkpoints[1..] {
        assert_eq!(
            state.clone().into_sparse_checkpoint(),
            Err(CellExecutionError::IncompatibleBundle)
        );
    }
}

#[path = "cell_journal_typed_history_tests.rs"]
mod history;

#[path = "cell_update_typed_journal_tests.rs"]
mod update;
