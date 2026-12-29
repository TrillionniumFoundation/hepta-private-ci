use super::*;
use pretty_assertions::assert_eq;

const JOURNAL_FILE: &str = "temporal-v2-journal";

fn definition_v2() -> CellDefinitionV1<TemporalTraceConfigV2> {
    let base = temporal_definition();
    let native = TemporalTraceConfigV2 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        generation: base.native.generation,
        width: base.native.width,
        time_constant_micros: 86_400_000_000,
    };
    let mut runtime = base.runtime;
    runtime.native_config_digest = checked(native.digest());
    runtime.encoder_digest = d("trace-v2-input");
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("temporal-v2-bundle"),
        state_schema_digest: d("temporal-v2-schema"),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn open_typed<K: CellKernelV1>(
    fixture: &Fixture,
    definition: CellDefinitionV1<K>,
) -> Result<CellOwnerJournalV1<FileAnchorWitnessStore, K>, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(JOURNAL_FILE),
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

struct TraceEncoderV2(Cell<usize>);

impl CellInputEncoderV1<TemporalTraceConfigV2> for TraceEncoderV2 {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, TemporalTraceConfigV2>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        if query.observation.len() != 1 || query.observation[0] > 8 {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: query.encoder_digest,
            feature_vector_q24: vec![
                i64::from(query.observation[0]) * Q,
                query
                    .checkpoint
                    .and_then(|state| state.trace_q24().next())
                    .unwrap_or(0),
            ],
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

fn commit<K: CellKernelV1>(
    owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    definition: &CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
    model: &mut impl NeuronInferenceControlPort,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn cold_reopen_keeps_sub_q24_state_and_matches_an_uninterrupted_owner() {
    let uninterrupted = Fixture::new();
    let restarted = Fixture::new();
    let definition = definition_v2();
    let left_encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let right_encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let mut left_model = RecordedModel::default();
    let mut right_model = RecordedModel::default();
    let mut left = checked(open_typed(&uninterrupted, definition.clone()));
    let mut right = checked(open_typed(&restarted, definition.clone()));
    for (operation, time, observation) in [("initial", 10, 0), ("fraction", 20, 1)] {
        let input = request(operation, time, observation);
        assert_eq!(
            commit(
                &mut left,
                &definition,
                &left_encoder,
                &mut left_model,
                input.clone()
            ),
            commit(
                &mut right,
                &definition,
                &right_encoder,
                &mut right_model,
                input
            )
        );
    }
    let saved = checked(right.snapshot(&scope("run1")));
    assert_eq!(checked(left.snapshot(&scope("run1"))), saved);
    let state = saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing checkpoint"));
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    let bytes = if cfg!(windows) {
        checked(crate::journal_lock::snapshot_bytes(&mut right.file))
    } else {
        checked(std::fs::read(restarted.0.join(JOURNAL_FILE)))
    };
    drop(right);
    let mut right = checked(open_typed(&restarted, definition.clone()));
    assert_eq!(checked(right.snapshot(&scope("run1"))), saved);
    assert_eq!(
        if cfg!(windows) {
            checked(crate::journal_lock::snapshot_bytes(&mut right.file))
        } else {
            checked(std::fs::read(restarted.0.join(JOURNAL_FILE)))
        },
        bytes
    );
    assert_eq!(
        (right_model.calls, right_model.reads, right_encoder.0.get()),
        (2, 0, 2)
    );

    let next = request("after-reopen", /*time*/ 8212, /*observation*/ 1);
    assert_eq!(
        commit(
            &mut left,
            &definition,
            &left_encoder,
            &mut left_model,
            next.clone()
        ),
        commit(
            &mut right,
            &definition,
            &right_encoder,
            &mut right_model,
            next
        )
    );
    let final_snapshot = checked(right.snapshot(&scope("run1")));
    assert_eq!(checked(left.snapshot(&scope("run1"))), final_snapshot);
    let state = final_snapshot
        .checkpoint
        .unwrap_or_else(|| panic!("missing final checkpoint"));
    assert!(state.trace_q24().next().unwrap_or(0) > 0);
    assert_eq!(left_model.features, right_model.features);
    assert_eq!(
        (
            left_model.calls,
            left_model.reads,
            right_model.calls,
            right_model.reads
        ),
        (3, 0, 3, 0)
    );
}

#[test]
fn v1_journal_cannot_reopen_as_v2_even_with_the_same_declared_schema_and_parameters() {
    let fixture = Fixture::new();
    let v2 = definition_v2();
    let mut v1 = temporal_definition();
    v1.native.time_constant_micros = v2.native.time_constant_micros;
    // Isolate the native version binding: all other declared identities agree.
    v1.runtime = v2.runtime.clone();
    v1.runtime.native_config_digest = checked(v1.native.digest());
    v1.bundle_digest = v2.bundle_digest;
    v1.state_schema_digest = v2.state_schema_digest;
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut journal = checked(open_typed(&fixture, v1.clone()));
    commit(
        &mut journal,
        &v1,
        &encoder,
        &mut model,
        request("v1-original", /*time*/ 10, /*observation*/ 1),
    );
    let snapshot = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let bytes = checked(std::fs::read(fixture.0.join(JOURNAL_FILE)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    assert!(matches!(
        open_typed(&fixture, v2),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(std::fs::read(fixture.0.join(JOURNAL_FILE))), bytes);
    assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    let original = checked(open_typed(&fixture, v1));
    assert_eq!(checked(original.snapshot(&scope("run1"))), snapshot);
    assert_eq!((model.calls, model.reads, encoder.0.get()), (1, 0, 1));
}

#[test]
fn role_bound_v2_checkpoint_retains_its_fractional_state_on_reopen() {
    let fixture = Fixture::new();
    let base = definition_v2();
    let (description, metrics) =
        super::super::roles::describe(&base, codex_hepta_types::CellRoleV1::Predictor);
    let definition = checked(base.bind_role(
        CellFamilyV1::Prediction,
        &scope("run1"),
        description,
        metrics,
    ));
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let adapter = CellRoleEncoderV1(&encoder);
    let mut model = RecordedModel::default();
    let mut journal = checked(open_typed(&fixture, definition.clone()));
    for (operation, time, observation) in [("role-initial", 10, 0), ("role-fraction", 20, 1)] {
        commit(
            &mut journal,
            &definition,
            &adapter,
            &mut model,
            request(operation, time, observation),
        );
    }
    let saved = checked(journal.snapshot(&scope("run1")));
    let state = saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing role checkpoint"));
    assert!(state.trace_q61()[0] > 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    drop(journal);
    let reopened = checked(open_typed(&fixture, definition));
    assert_eq!(checked(reopened.snapshot(&scope("run1"))), saved);
    assert_eq!((model.calls, model.reads, encoder.0.get()), (2, 0, 2));
}

#[path = "cell_temporal_v2_mixed_tests.rs"]
mod mixed;

#[path = "cell_temporal_split_tests.rs"]
mod split;
