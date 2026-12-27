use super::*;
use pretty_assertions::assert_eq;

#[test]
fn current_public_reader_preserves_acknowledged_bytes_before_and_after_recovery() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let empty = must(writer.snapshot());
    assert_eq!(must(writer.read_current_durable_snapshot()), empty);

    let request = decision();
    let payload = must(decision_signing_payload_v2(&request));
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &payload,
    );
    must(writer.append_decision(Digest32::ZERO, request, &evidence, /*now*/ 50));
    let snapshot = must(writer.snapshot());
    let frontier = must(writer.witness_frontier());
    let bytes = must(writer.durable_bytes_for_test());
    assert_eq!(must(writer.read_current_durable_snapshot()), snapshot);
    assert_eq!(must(writer.witness_frontier()), frontier);
    assert_eq!(must(writer.durable_bytes_for_test()), bytes);
    drop(writer);

    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    ));
    let witness = must(LedgerWitnessStore::recover(
        fixture.file("witness"),
        binding(),
    ));
    let ledger_directory = fixture.directory();
    let witness_directory = fixture.directory();
    let mut recovered = must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &ledger_directory,
        &witness_directory,
    ));
    assert_eq!(must(recovered.read_current_durable_snapshot()), snapshot);
    assert_eq!(must(recovered.durable_bytes_for_test()), bytes);
}

#[test]
fn current_public_reader_refuses_valid_owners_with_different_frontiers() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let retained = must(writer.snapshot());
    let frontier = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("independent-witness-ahead"),
        },
        segment: None,
        sealed: false,
    };
    must(
        writer
            .witness
            .advance(LedgerWitnessFrontier::empty(), frontier),
    );
    let bytes = must(writer.durable_bytes_for_test());
    assert!(matches!(
        writer.read_current_durable_snapshot(),
        Err(ProductionLedgerError::Binding(
            "original dataset ledger/witness CURRENT differs"
        ))
    ));
    assert_eq!(must(writer.snapshot()), retained);
    assert_eq!(must(writer.witness_frontier()), frontier);
    assert_eq!(must(writer.durable_bytes_for_test()), bytes);
}
