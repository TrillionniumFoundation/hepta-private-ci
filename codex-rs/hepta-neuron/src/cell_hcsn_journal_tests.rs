use super::*;
use pretty_assertions::assert_eq;

#[path = "cell_hcsn_process_tests.rs"]
mod process;

const FILE: &str = "hcsn-renewal-journal";
type HcsnJournal = CellOwnerJournalV1<FileAnchorWitnessStore, HcsnRenewalConfigV1>;

fn hcsn_definition() -> CellDefinitionV1<HcsnRenewalConfigV1> {
    let base = temporal_definition();
    let native = HcsnRenewalConfigV1 {
        model_digest: base.native.model_digest,
        normalization_digest: base.native.normalization_digest,
        generation: base.native.generation,
        width: base.native.width,
        model_step_q24: (Q / 2) as u32,
        initial_boundary_q24: (Q / 2) as u32,
        initial_ready_q24: (Q / 2) as u32,
    };
    let mut runtime = base.runtime;
    runtime.native_config_digest = checked(native.digest());
    runtime.encoder_digest = d("hcsn-renewal-input");
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("hcsn-renewal-bundle"),
        state_schema_digest: d("hcsn-renewal-q56-schema"),
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn hcsn_open(
    fixture: &Fixture,
    definition: CellDefinitionV1<HcsnRenewalConfigV1>,
) -> Result<HcsnJournal, CellExecutionError> {
    CellOwnerJournalV1::open(
        fixture.file(FILE),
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

struct HcsnEncoder(Cell<usize>);

impl CellInputEncoderV1<HcsnRenewalConfigV1> for HcsnEncoder {
    fn encode(
        &self,
        query: &CellEncodingRequestV1<'_, HcsnRenewalConfigV1>,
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
                    .and_then(|state| state.boundary_q24().next())
                    .unwrap_or(0),
            ],
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

fn hcsn_commit(
    owner: &mut HcsnJournal,
    definition: &CellDefinitionV1<HcsnRenewalConfigV1>,
    encoder: &HcsnEncoder,
    model: &mut RecordedModel,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, owner, encoder, input, now));
    let inferred = checked(infer_cell(prepared, owner, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn hcsn_cold_replay_preserves_full_state_and_next_real_kernel_output() {
    let uninterrupted = Fixture::new();
    let restarted = Fixture::new();
    let definition = hcsn_definition();
    let encoder = HcsnEncoder(Cell::new(/*value*/ 0));
    let mut left_model = RecordedModel::default();
    let mut right_model = RecordedModel::default();
    let mut left = checked(hcsn_open(&uninterrupted, definition.clone()));
    let mut right = checked(hcsn_open(&restarted, definition.clone()));
    let mut last_receipt = None;
    for (operation, time, observation) in [("initial", 10, 0), ("second", 20, 1)] {
        let input = request(operation, time, observation);
        let a = hcsn_commit(
            &mut left,
            &definition,
            &encoder,
            &mut left_model,
            input.clone(),
        );
        let b = hcsn_commit(&mut right, &definition, &encoder, &mut right_model, input);
        assert_eq!(a, b);
        last_receipt = Some(b);
    }
    let saved = checked(right.snapshot(&scope("run1")));
    assert_eq!(checked(left.snapshot(&scope("run1"))), saved);
    let state = saved
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing HCSN state"));
    assert_eq!(state.model_time_q24(), Q as u64);
    assert!(
        state
            .states_q56()
            .iter()
            .flatten()
            .any(|value| value % (1 << 32) != 0)
    );
    let journal_bytes = checked(std::fs::read(restarted.0.join(FILE)));
    let witness_bytes = checked(std::fs::read(restarted.0.join("witness")));
    drop(right);
    let mut right = checked(hcsn_open(&restarted, definition.clone()));
    assert_eq!(checked(right.snapshot(&scope("run1"))), saved);
    assert_eq!(
        checked(std::fs::read(restarted.0.join(FILE))),
        journal_bytes
    );
    assert_eq!(
        checked(std::fs::read(restarted.0.join("witness"))),
        witness_bytes
    );
    let calls_before = encoder.0.get();
    let replay = checked(enter_cell_step(
        &definition,
        &right,
        &encoder,
        request("second", 20, 1),
        /*now_micros*/ 30,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("committed HCSN operation prepared again")
    };
    assert_eq!(Some(*replay), last_receipt);
    assert_eq!(encoder.0.get(), calls_before);
    assert_eq!((right_model.calls, right_model.reads), (2, 0));
    let next = request("after-reopen", /*time*/ 1000, /*observation*/ 8);
    assert_eq!(
        hcsn_commit(
            &mut left,
            &definition,
            &encoder,
            &mut left_model,
            next.clone()
        ),
        hcsn_commit(&mut right, &definition, &encoder, &mut right_model, next),
    );
    assert_eq!(
        checked(left.snapshot(&scope("run1"))),
        checked(right.snapshot(&scope("run1")))
    );
    assert_eq!(left_model.features, right_model.features);
    assert_eq!(
        (left_model.calls, right_model.calls, right_model.reads),
        (3, 3, 0)
    );
}

#[test]
fn hcsn_reset_clears_both_states_model_time_and_fences_prepared_work() {
    let fixture = Fixture::new();
    let definition = hcsn_definition();
    let encoder = HcsnEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut owner = checked(hcsn_open(&fixture, definition.clone()));
    hcsn_commit(
        &mut owner,
        &definition,
        &encoder,
        &mut model,
        request("before-reset", 10, 4),
    );
    let initial = checked(owner.snapshot(&scope("run1")))
        .checkpoint
        .unwrap_or_else(|| panic!("missing state"));
    let stale = checked(prepare_cell_step(
        &definition,
        &owner,
        &encoder,
        request("stale", 20, 8),
        /*now_micros*/ 20,
    ));
    checked(owner.reset_at_frontier(&scope("run1"), d("new-frontier"), /*writer_epoch*/ 2));
    assert!(matches!(
        infer_cell(stale, &mut owner, &mut model, /*now_micros*/ 21),
        Err(CellExecutionError::CommitConflict)
    ));
    assert_eq!(model.calls, 1);
    let reset = checked(owner.snapshot(&scope("run1")));
    assert_eq!(reset.checkpoint, None);
    drop(owner);
    let mut owner = checked(hcsn_open(&fixture, definition.clone()));
    assert_eq!(checked(owner.snapshot(&scope("run1"))), reset);
    let mut input = request("after-reset", /*time*/ 30, /*observation*/ 4);
    input.source_frontier = d("new-frontier");
    hcsn_commit(&mut owner, &definition, &encoder, &mut model, input);
    let next = checked(owner.snapshot(&scope("run1")))
        .checkpoint
        .unwrap_or_else(|| panic!("missing reset state"));
    assert_eq!(next.states_q56(), initial.states_q56());
    assert_eq!(
        (next.sequence(), next.model_time_q24()),
        (1, u64::from(definition.native.model_step_q24))
    );
    assert_eq!((model.calls, model.reads), (2, 0));
}

#[test]
fn hcsn_reopen_rejects_changed_duration_initial_state_and_model_without_writes() {
    let fixture = Fixture::new();
    let definition = hcsn_definition();
    let encoder = HcsnEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut journal = checked(hcsn_open(&fixture, definition.clone()));
    hcsn_commit(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        request("first", 10, 1),
    );
    let saved = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let bytes = checked(std::fs::read(fixture.0.join(FILE)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    let mut duration = definition.clone();
    duration.native.model_step_q24 += 1;
    let mut initial = definition.clone();
    initial.native.initial_ready_q24 += 1;
    let mut model_binding = definition.clone();
    model_binding.native.model_digest = d("new-head");
    model_binding.runtime.head_digest = model_binding.native.model_digest;
    for mut changed in [duration, initial, model_binding] {
        changed.runtime.native_config_digest = checked(changed.native.digest());
        assert!(matches!(
            hcsn_open(&fixture, changed),
            Err(CellExecutionError::JournalCorrupt)
        ));
        assert_eq!(checked(std::fs::read(fixture.0.join(FILE))), bytes);
        assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    }
    assert_eq!(
        checked(checked(hcsn_open(&fixture, definition)).snapshot(&scope("run1"))),
        saved
    );
    assert_eq!((model.calls, model.reads), (1, 0));
}
