use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_program_journal_cannot_supply_sparse_eligibility() {
    let fixture = Fixture::new();
    let definition = program_definition(&numeric());
    let encoder = EventEncoder(Cell::new(/*value*/ 0));
    let mut transport = NumericTransport::default();
    let mut journal = checked(open(&fixture, definition.clone()));
    let receipt = commit(
        &mut journal,
        &definition,
        &encoder,
        &mut transport,
        request("program-action", /*time*/ 10, /*event*/ 0),
    );
    let observed = checked(journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: observed.shared_frame_anchor,
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    let bytes = checked(std::fs::read(fixture.0.join(JOURNAL)));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    assert_eq!(
        journal.witnessed_sparse_eligibility_history(&[query]),
        Err(CellExecutionError::IncompatibleBundle)
    );
    assert_eq!(
        checked(journal.snapshot(&receipt.scope)),
        observed.partition_snapshot
    );
    assert_eq!(checked(std::fs::read(fixture.0.join(JOURNAL))), bytes);
    assert_eq!(checked(std::fs::read(fixture.0.join("witness"))), witness);
    assert_eq!(
        (transport.calls, transport.reads, encoder.0.get()),
        (1, 0, 1)
    );
}
