use super::*;
use std::fs::TryLockError;

use pretty_assertions::assert_eq;

#[test]
fn readonly_append_after_normal_recovery_retains_owner_lock_and_durable_frontier() {
    let fixture = Fixture::new();
    drop(must(LedgerWitnessStore::create(fixture.file(), binding())));
    let path = fixture.root.join("witness");
    let original = must(fs::read(&path));
    let readonly = must(File::open(&path));
    let mut recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()))
        .with_append_file_for_qualification(readonly);
    let empty = LedgerWitnessFrontier::empty();
    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("readonly-append-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(must(recovered.frontier()), empty);
    assert_eq!(
        recovered.advance(empty, one),
        Err(DurableLedgerError::Indeterminate)
    );
    assert_eq!(recovered.frontier(), Err(DurableLedgerError::Poisoned));
    assert_eq!(must(recovered.bytes_for_test()), original);
    assert!(matches!(
        fixture.file().try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    drop(recovered);
    assert_eq!(must(fs::read(&path)), original);
    let mut reopened = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(reopened.frontier()), empty);
    assert_eq!(must(reopened.advance(empty, one)), one);
}
