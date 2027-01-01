//! Recovery retains the original phase age, complete state and deadline.
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn pending_phase_readback_restores_original_age_and_full_state_without_fresh_deadline() {
    let fixture = Fixture::new();
    let reference_fixture = Fixture::new();
    let definition = phase().into_mixed();
    let typed_definition = phase();
    let encoder = MixedEncoder(Encoder(Cell::new(/*value*/ 0)));
    let reference_encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = MixedTransport::new();
    let mut reference_transport = Transport::default();
    let mut journal = checked(MixedJournal::open(
        fixture.file(MIXED),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ));
    let mut reference = checked(CellOwnerJournalV1::open(
        reference_fixture.file(MIXED),
        reference_fixture.witness(),
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: typed_definition.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    ));
    let first = request("first", /*time*/ 10, [2, 1]);
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        first.clone(),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut transport,
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    let first_receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    let prepared = checked(prepare_cell_step(
        &typed_definition,
        &reference,
        &reference_encoder,
        first,
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut reference,
        &mut reference_transport,
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    assert_eq!(
        checked(commit_cell_step(
            &mut reference,
            proposal,
            /*now_micros*/ 13
        )),
        first_receipt
    );
    let pending = request("pending", /*time*/ 400010, [1, 0]);
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        pending.clone(),
        /*now_micros*/ 400010,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut transport,
        /*now_micros*/ 400011,
    ));
    drop(inferred);
    let before = checked(journal.snapshot(&pending.scope));
    let Some(CellMixedCheckpointV1::PhaseBelief(prior)) = before.checkpoint.as_ref() else {
        panic!("pending admission lost original phase checkpoint")
    };
    assert_eq!(prior.monotonic_micros(), 10);
    drop(journal);
    let mut journal = checked(MixedJournal::open(
        fixture.file(MIXED),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ));
    assert_eq!(checked(journal.snapshot(&pending.scope)), before);
    let journal_bytes = checked(std::fs::read(fixture.0.join(MIXED)));
    let witness_bytes = checked(std::fs::read(fixture.0.join("witness")));
    let mut extended = pending.clone();
    extended.deadline_micros += 1;
    assert!(matches!(
        recover_cell_inference(
            &definition,
            &journal,
            &encoder,
            extended,
            &mut transport,
            /*now_micros*/ 400100,
        ),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!((transport.phase.inner.calls, transport.phase.reads), (2, 0));
    assert_eq!(checked(std::fs::read(fixture.0.join(MIXED))), journal_bytes);
    assert_eq!(
        checked(std::fs::read(fixture.0.join("witness"))),
        witness_bytes
    );
    let recovered = checked(recover_cell_inference(
        &definition,
        &journal,
        &encoder,
        pending.clone(),
        &mut transport,
        /*now_micros*/ 400100,
    ));
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 400101));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 400102,
    ));
    let prepared = checked(prepare_cell_step(
        &typed_definition,
        &reference,
        &reference_encoder,
        pending.clone(),
        /*now_micros*/ 400010,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut reference,
        &mut reference_transport,
        /*now_micros*/ 400011,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 400101));
    assert_eq!(
        receipt,
        checked(commit_cell_step(
            &mut reference,
            proposal,
            /*now_micros*/ 400102
        ))
    );
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((transport.phase.inner.calls, transport.phase.reads), (2, 1));
    assert_eq!(
        (transport.sparse.executions, transport.sparse.reads),
        (0, 0)
    );
    assert!(checked(journal.pending_inference(&pending.scope)).is_none());
    let saved = checked(journal.snapshot(&pending.scope));
    let Some(CellMixedCheckpointV1::PhaseBelief(checkpoint)) = saved.checkpoint.as_ref() else {
        panic!("pending recovery changed phase state kind")
    };
    assert_eq!(
        Some(checkpoint.as_ref()),
        checked(reference.snapshot(&pending.scope))
            .checkpoint
            .as_ref()
    );
    assert_eq!(checkpoint.sequence(), 2);
    assert_eq!(checkpoint.monotonic_micros(), 400010);
    assert_ne!(saved.checkpoint, before.checkpoint);
    drop(journal);
    assert_eq!(
        checked(checked(open_mixed(&fixture, table())).snapshot(&pending.scope)),
        saved
    );
}
