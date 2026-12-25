use super::*;
use pretty_assertions::assert_eq;

pub(super) fn bound_spec() -> CellJournalPartitionV1<TemporalTraceConfigV1> {
    let mut trace = trace_spec();
    trace.definition.runtime.encoder_digest = CellTemporalMemEncoderV1::identity();
    trace
}

fn bound_owner(fixture: &Fixture) -> Journal {
    checked(Journal::open_temporal_memory(
        fixture.file("bound"),
        fixture.witness(),
        bound_spec(),
        mem_spec(),
        /*max_records*/ 64,
    ))
}

pub(super) fn initialize(owner: &mut Journal, model: &mut RecordedModel) -> CellDecisionReceiptV1 {
    let mut first = request("first-trace", /*time*/ 10, /*observation*/ 0);
    first.observation = (4_i32 << 24).to_le_bytes().to_vec();
    let prepared = checked(prepare_cell_step(
        &bound_spec().definition,
        owner,
        &CellTemporalMemEncoderV1,
        first,
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(prepared, owner, model, /*now_micros*/ 11));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
    checked(commit_cell_step(owner, proposed, /*now_micros*/ 13))
}

fn write(owner: &mut Journal, name: &str, action: CellMemActionV1) -> CellMemStepInputV1 {
    let snapshot = checked(owner.mem_snapshot(&mem_spec().scope));
    let input = CellMemStepInputV1 {
        operation_id: id(name),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action,
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(owner.prepare_mem(input.clone())) else {
        panic!("unexpected duplicate");
    };
    let token = checked(owner.admit_mem(*prepared));
    let returned = checked(run_cell_mem(token, &mut LiteralPort::default()));
    checked(owner.commit_mem(returned));
    input
}

fn observation(owner: &Journal, current: &CellTemporalMemObservationV1) -> CellStepInputV1 {
    let mut next = request("from-latest", /*time*/ 20, /*observation*/ 0);
    next.observation =
        checked(owner.temporal_mem_observation(current, CellTemporalMemSlotV1::Latest));
    next
}

#[test]
fn equal_values_from_distinct_slots_and_writes_never_alias() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let trace = initialize(&mut owner, &mut model);
    let zero = write(&mut owner, "zero", CellMemActionV1::Write(0));
    let before = checked(pair(&owner, &trace, &zero));
    let input = observation(&owner, &before);
    let first = checked(owner.temporal_mem_observation(&before, CellTemporalMemSlotV1::First));
    assert_ne!(input.observation, first);
    let second = write(&mut owner, "replace", CellMemActionV1::Write(0));
    let after = checked(pair(&owner, &trace, &second));
    let current = observation(&owner, &after);
    assert_ne!(input.observation, current.observation);
    let slot = CellTemporalMemSlotV1::Latest;
    assert!(matches!(
        owner.infer_temporal_mem_with_clock(&before, slot, input.clone(), &mut model, || 20),
        Err(CellExecutionError::CommitConflict)
    ));
    assert!(matches!(
        owner.infer_temporal_mem_with_clock(&after, slot, input, &mut model, || 20),
        Err(CellExecutionError::OperationConflict)
    ));
    let head = owner.head;
    for i in 0..current.observation.len() {
        let mut changed = current.clone();
        changed.observation[i] ^= 1;
        assert!(matches!(
            owner.infer_temporal_mem_with_clock(&after, slot, changed, &mut model, || 20),
            Err(CellExecutionError::OperationConflict)
        ));
    }
    let mut samples = [21, 20].into_iter();
    assert!(matches!(
        owner.infer_temporal_mem_with_clock(&after, slot, current.clone(), &mut model, || checked(
            samples.next().ok_or("clock")
        )),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(head, owner.head);
    assert_eq!(model.calls, 1);
    let inferred =
        checked(owner.infer_temporal_mem_with_clock(&after, slot, current, &mut model, || 20));
    assert_eq!(model.features[1], vec![0, 4 * Q]);
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 21));
    let next = checked(commit_cell_step(
        &mut owner, proposal, /*now_micros*/ 22,
    ));
    let cleared = write(&mut owner, "empty", CellMemActionV1::Reset);
    let none = checked(pair(&owner, &next, &cleared));
    assert_eq!(
        owner.temporal_mem_observation(&none, slot),
        Err(CellExecutionError::InvalidInput)
    );
}

#[test]
fn pending_trace_reads_original_fraction_even_after_newer_mem_commit() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let trace = initialize(&mut owner, &mut model);
    let fraction = -(1_i32 << 23);
    let mem = write(&mut owner, "negative", CellMemActionV1::Write(fraction));
    let seen = checked(pair(&owner, &trace, &mem));
    let input = observation(&owner, &seen);
    let slot = CellTemporalMemSlotV1::Latest;
    let mut clock = 19;
    let inferred = checked(owner.infer_temporal_mem_with_clock(
        &seen,
        slot,
        input.clone(),
        &mut model,
        || {
            clock += 1;
            clock
        },
    ));
    drop(inferred);
    let later = write(&mut owner, "positive", CellMemActionV1::Write(1 << 24));
    drop(owner);

    let mut owner = bound_owner(&fixture);
    let mut wrong = input.clone();
    wrong.observation[9] ^= 1;
    assert!(matches!(
        recover_cell_inference(
            &bound_spec().definition,
            &owner,
            &CellTemporalMemEncoderV1,
            wrong,
            &mut model,
            /*now_micros*/ 23
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(model.reads, 0);
    let recovered = checked(recover_cell_inference(
        &bound_spec().definition,
        &owner,
        &CellTemporalMemEncoderV1,
        input.clone(),
        &mut model,
        /*now_micros*/ 23,
    ));
    let proposed = checked(decide_cell(recovered, /*now_micros*/ 24));
    let receipt = checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 25,
    ));
    assert_eq!(model.features, vec![vec![4 * Q, 0], vec![-Q / 2, 4 * Q]]);
    assert_eq!((model.calls, model.reads), (2, 1));
    drop(owner);
    let owner = bound_owner(&fixture);
    let final_pair = checked(pair(&owner, &receipt, &later));
    let state = checked(
        final_pair
            .trace
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or("state"),
    );
    assert_eq!(state.trace_q24(), &[7 * Q / 4, 2 * Q]);
    let mut changed = input.clone();
    changed.observation = observation(&owner, &final_pair).observation;
    assert!(matches!(
        enter_cell_step(
            &bound_spec().definition,
            &owner,
            &CellTemporalMemEncoderV1,
            changed,
            /*now_micros*/ 26
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    let CellStepEntryV1::Replayed(prior) = checked(enter_cell_step(
        &bound_spec().definition,
        &owner,
        &CellTemporalMemEncoderV1,
        input,
        /*now_micros*/ 26,
    )) else {
        panic!("already consumed")
    };
    assert_eq!(*prior, receipt);
}

#[test]
fn a_different_encoder_cannot_be_silently_replaced() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let trace = trace_step(
        &mut owner,
        &encoder,
        &mut RecordedModel::default(),
        request("first", /*time*/ 10, /*observation*/ 4),
    );
    let mem = write(&mut owner, "zero", CellMemActionV1::Write(0));
    let seen = checked(pair(&owner, &trace, &mem));
    assert_eq!(
        owner.temporal_mem_observation(&seen, CellTemporalMemSlotV1::First),
        Err(CellExecutionError::IncompatibleBundle)
    );
}

#[path = "cell_temporal_use_history_tests.rs"]
mod history;

#[path = "cell_temporal_write_history_tests.rs"]
mod origins;
