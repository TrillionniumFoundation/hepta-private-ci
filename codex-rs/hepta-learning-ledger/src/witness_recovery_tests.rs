use super::*;
use std::cell::Cell;
use std::fs::TryLockError;

use pretty_assertions::assert_eq;

#[test]
fn complete_witness_recovery_rejects_sync_failure_and_releases_lock() {
    let fixture = Fixture::new();
    drop(must(LedgerWitnessStore::create(fixture.file(), binding())));
    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("unconfirmed-sync-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    let mut file = fixture.file();
    must(file.seek(SeekFrom::End(0)));
    // Complete valid bytes are visible, but no file sync has been acknowledged.
    must(file.write_all(&must(encode_frontier(one))));
    drop(file);
    let original = must(fs::read(fixture.root.join("witness")));
    let sync_calls = Cell::new(/*value*/ 0);
    let failure = LedgerWitnessStore::recover_with_sync(fixture.file(), binding(), |file| {
        sync_calls.set(sync_calls.get() + 1);
        assert_eq!(must(file.metadata()).len(), original.len() as u64);
        assert!(matches!(
            fixture.file().try_lock(),
            Err(TryLockError::WouldBlock)
        ));
        Err(std::io::Error::other("injected recovery sync failure"))
    });
    assert_eq!(failure.err(), Some(DurableLedgerError::Indeterminate));
    assert_eq!(sync_calls.get(), 1);
    let contender = fixture.file();
    must(contender.try_lock());
    must(contender.unlock());
    drop(contender);
    assert_eq!(must(fs::read(fixture.root.join("witness"))), original);

    let mut recovered = must(LedgerWitnessStore::recover_with_sync(
        fixture.file(),
        binding(),
        |file| {
            sync_calls.set(sync_calls.get() + 1);
            file.sync_all()
        },
    ));
    assert_eq!(sync_calls.get(), 2);
    assert_eq!(must(recovered.frontier()), one);
    assert_eq!(must(recovered.advance(one, one)), one);
    assert_eq!(must(recovered.bytes_for_test()), original);
}

#[cfg(windows)]
#[test]
fn readonly_handle_cannot_publish_a_recovered_witness_frontier() {
    let fixture = Fixture::new();
    drop(must(LedgerWitnessStore::create(fixture.file(), binding())));
    let readonly = must(File::open(fixture.root.join("witness")));
    assert_eq!(
        LedgerWitnessStore::recover(readonly, binding()).err(),
        Some(DurableLedgerError::Indeterminate)
    );
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), LedgerWitnessFrontier::empty());
}
