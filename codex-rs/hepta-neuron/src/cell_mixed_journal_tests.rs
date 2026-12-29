use super::*;
use crate::cell_test_support::Encoder;
use crate::cell_test_support::RecordedControl;
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;

type Bound = CellRoleKernelV1<CellMixedKernelV1>;
type MixedRun = CellPopulationRunV1<FileAnchorWitnessStore, Bound>;
type Table = Vec<CellJournalPartitionV1<Bound>>;
const SLOTS: [(CellFamilyV1, CellRoleV1); 7] = [
    (CellFamilyV1::Perception, CellRoleV1::Representation),
    (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
    (CellFamilyV1::Prediction, CellRoleV1::Predictor),
    (CellFamilyV1::Control, CellRoleV1::Decision),
    (CellFamilyV1::Action, CellRoleV1::ActionProposal),
    (CellFamilyV1::Verification, CellRoleV1::Evaluator),
    (CellFamilyV1::Learning, CellRoleV1::Plasticity),
];

fn temporal(i: usize) -> bool {
    matches!(i, 1 | 2)
}

fn scope_of(i: usize) -> CellScopeV1 {
    let mut key = scope("run1");
    key.cell_id = id(&format!("member-{i}"));
    key
}

fn table(sparse_only: bool) -> Table {
    SLOTS
        .iter()
        .copied()
        .enumerate()
        .map(|(i, (family, role))| {
            let scope = scope_of(i);
            let (base, original) = if temporal(i) && !sparse_only {
                let mut trace = temporal_definition();
                trace.cell_id = scope.cell_id.clone();
                trace.runtime.encoder_digest = d("trace-input");
                let digest = checked(trace.semantic_digest());
                (trace.into_mixed(), digest)
            } else {
                let mut sparse = definition();
                sparse.cell_id = scope.cell_id.clone();
                let digest = checked(sparse.semantic_digest());
                (sparse.into_mixed(), digest)
            };
            assert_eq!(checked(base.semantic_digest()), original);
            let (mut desc, profile) = super::super::roles::describe(&base, role);
            desc.scope_digest = scope.digest();
            CellJournalPartitionV1 {
                definition: checked(base.bind_role(family, &scope, desc, profile)),
                scope,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn open_mixed(fixture: &Fixture, table: Table) -> Result<MixedRun, CellExecutionError> {
    MixedRun::open_with_kernel(
        fixture.file("mixed"),
        fixture.witness(),
        table,
        /*max_records*/ 96,
    )
}

struct BothEncoders {
    trace: TraceEncoder,
}

impl CellInputEncoderV1<CellMixedKernelV1> for BothEncoders {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if query.encoder_digest == d("trace-input") {
            let old = match query.checkpoint {
                Some(CellMixedCheckpointV1::Temporal(value)) => Some(value.as_ref()),
                Some(_) => return Err(CellExecutionError::StateTransitionRejected),
                None => None,
            };
            self.trace.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint: old,
            })
        } else {
            let old = match query.checkpoint {
                Some(CellMixedCheckpointV1::Sparse(value)) => Some(value.as_ref()),
                Some(_) => return Err(CellExecutionError::StateTransitionRejected),
                None => None,
            };
            Encoder.encode(&CellEncodingRequestV1 {
                scope: query.scope,
                source_frontier: query.source_frontier,
                encoder_digest: query.encoder_digest,
                observation: query.observation,
                checkpoint: old,
            })
        }
    }
}

struct BothControls {
    sparse: RecordedControl,
    trace: RecordedModel,
}

impl NeuronInferenceControlPort for BothControls {
    fn execute_feature(
        &mut self,
        input: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if input.encoder_digest == d("trace-input") {
            self.trace.execute_feature(input)
        } else {
            self.sparse.execute_feature(input)
        }
    }
}

impl CellInferenceReadbackPortV1 for BothControls {
    fn read_feature(
        &mut self,
        input: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        if input.encoder_digest == d("trace-input") {
            self.trace.read_feature(input)
        } else {
            self.sparse.read_feature(input)
        }
    }
}

fn step(i: usize, name: &str, time: u64, first: bool) -> CellStepInputV1 {
    let mut value = if temporal(i) {
        let level = if first { if i == 1 { 4 } else { 2 } } else { 0 };
        request(name, time, level)
    } else {
        let mut original = input("run1");
        original.operation_id = id(name);
        original.monotonic_micros = time;
        original.deadline_micros = time + 90;
        original
    };
    value.scope = scope_of(i);
    value
}

#[test]
fn mixed_reopen_preserves_both_trace_histories_and_all_five_sparse_outputs() {
    let fixture = Fixture::new();
    let reference = Fixture::new();
    let combined = BothEncoders {
        trace: TraceEncoder(Cell::new(/*value*/ 0)),
    };
    let adapter = CellRoleEncoderV1(&combined);
    let mut mixed_control = BothControls {
        sparse: RecordedControl::new(),
        trace: RecordedModel::default(),
    };
    let mut sparse_control = RecordedControl::new();
    let mut old = [Digest32::ZERO; 7];
    for (name, time, seq) in [("first", 10, 1), ("next", 40, 2)] {
        let mut owner = checked(open_mixed(&fixture, table(false)));
        let mut baseline = checked(open_mixed(&reference, table(true)));
        for (i, role) in SLOTS.iter().enumerate() {
            let query = step(i, name, time, seq == 1);
            assert_eq!(checked(owner.role_for(&query.scope)), Some(*role));
            let receipt =
                checked(owner.step(&adapter, &mut mixed_control, query.clone(), || time + 1));
            assert_eq!(receipt.checkpoint_before, old[i]);
            old[i] = receipt.checkpoint_after;
            let state = checked(owner.snapshot(&query.scope));
            let Some(value) = state.checkpoint else {
                panic!("missing mixed state")
            };
            assert_eq!(value.sequence(), seq);
            assert_eq!(value.digest(), receipt.checkpoint_after);
            assert!(value.bounded_encoded_bytes() > 0);
            assert_eq!(
                matches!(&value, CellMixedCheckpointV1::Temporal(_)),
                temporal(i)
            );
            checked(owner.current_role_evidence_digest(&query, d("observations")));
            if !temporal(i) {
                let expected =
                    checked(
                        baseline.step(&adapter, &mut sparse_control, query.clone(), || time + 1),
                    );
                assert_eq!(receipt, expected);
            }
            assert_eq!(
                receipt,
                checked(owner.step(&adapter, &mut mixed_control, query, || time + 2))
            );
        }
    }
    let restored = checked(open_mixed(&fixture, table(false)));
    for (i, digest) in old.iter().enumerate() {
        let state = checked(restored.snapshot(&scope_of(i)));
        assert_eq!(
            state.checkpoint.as_ref().map(CellCheckpointV1::digest),
            Some(*digest)
        );
    }
    assert_eq!(
        mixed_control.trace.features,
        vec![
            vec![4 * Q, 0],
            vec![2 * Q, 0],
            vec![0, 4 * Q],
            vec![0, 2 * Q]
        ]
    );
    assert_eq!(
        (
            mixed_control.trace.calls,
            mixed_control.trace.reads,
            combined.trace.0.get()
        ),
        (4, 0, 4)
    );
    assert_eq!(
        (mixed_control.sparse.executions, mixed_control.sparse.reads),
        (10, 0)
    );
    assert_eq!(sparse_control.executions, 10);
}

#[test]
fn mixed_rejects_wrong_checkpoint_kind_and_cannot_change_table_on_reopen() {
    let fixture = Fixture::new();
    let combined = BothEncoders {
        trace: TraceEncoder(Cell::new(/*value*/ 0)),
    };
    let adapter = CellRoleEncoderV1(&combined);
    let mut control = BothControls {
        sparse: RecordedControl::new(),
        trace: RecordedModel::default(),
    };
    let mut owner = checked(open_mixed(&fixture, table(false)));
    for i in 0..2 {
        let query = step(i, "first", /*time*/ 10, /*first*/ true);
        checked(owner.step(&adapter, &mut control, query, || 11));
        let snapshot = checked(owner.snapshot(&scope_of(i)));
        let other = if i == 0 {
            temporal_definition().into_mixed()
        } else {
            definition().into_mixed()
        };
        let frontier = CellKernelFrontierV1 {
            scope: scope_of(i).digest(),
            objective: d("objective"),
            body: other.bundle_digest,
            sequence: 2,
            monotonic_micros: 40,
        };
        assert!(matches!(
            other
                .native
                .validate_frontier(&frontier, snapshot.checkpoint.as_ref()),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
    drop(owner);
    let bytes = checked(std::fs::read(fixture.0.join("mixed")));
    assert!(open_mixed(&fixture, table(true)).is_err());
    let mut incorrect = table(false);
    incorrect[1].definition.runtime.native_config_digest =
        definition().runtime.native_config_digest;
    assert!(open_mixed(&fixture, incorrect).is_err());
    assert_eq!(bytes, checked(std::fs::read(fixture.0.join("mixed"))));
    let mut recovered = checked(open_mixed(&fixture, table(false)));
    for i in 0..2 {
        checked(recovered.step(
            &adapter,
            &mut control,
            step(i, "first", /*time*/ 10, /*first*/ true),
            || 80,
        ));
    }
    assert_eq!((control.sparse.executions, control.trace.calls), (1, 1));
}

#[test]
fn deferred_mixed_actions_respect_each_frozen_definition_and_input_mask() {
    let fixture = Fixture::new();
    let combined = BothEncoders {
        trace: TraceEncoder(Cell::new(/*value*/ 0)),
    };
    let adapter = CellRoleEncoderV1(&combined);
    let owner = checked(open_mixed(&fixture, table(false)));
    let definitions = table(false);
    let mut covered = 0;
    for (i, spec) in definitions.iter().enumerate() {
        let original = step(i, "proposed", /*time*/ 10, /*first*/ true);
        let mut filtered = original.clone();
        for mask in &mut filtered.candidates {
            mask.allowed = false;
        }
        assert!(matches!(
            owner.prepare_deferred_step(&adapter, filtered.clone(), /*now_micros*/ 11),
            Err(CellExecutionError::IncompleteCandidates)
        ));
        for mask in &mut filtered.candidates {
            mask.allowed = spec.definition.candidates.iter().any(|item| {
                item.candidate_id == mask.candidate_id
                    && item.kind == crate::CellCandidateKindV1::Abstain
            });
        }
        for query in [original, filtered] {
            let mut expected = Vec::new();
            for mask in &query.candidates {
                if mask.allowed
                    && spec.definition.candidates.iter().any(|item| {
                        item.candidate_id == mask.candidate_id
                            && item.kind == crate::CellCandidateKindV1::Action
                    })
                {
                    expected.push(mask.candidate_id.clone());
                }
            }
            expected.sort();
            covered += expected.len();
            let prepared = checked(owner.prepare_deferred_step(&adapter, query, /*now_micros*/ 11));
            let crate::CellDeferredPreparationV1::Ready(token) = prepared else {
                panic!("unadmitted query cannot have a stored receipt")
            };
            assert_eq!(token.allowed_action_ids(), expected);
        }
        assert!(checked(owner.snapshot(&spec.scope)).checkpoint.is_none());
    }
    assert!(covered > 0);
}
