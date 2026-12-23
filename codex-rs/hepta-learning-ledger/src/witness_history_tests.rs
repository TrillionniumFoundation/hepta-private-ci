use super::*;
use pretty_assertions::assert_eq;

#[test]
fn historical_membership_preserves_same_sequence_sealing_after_reopen() {
    let fixture = Fixture::new();
    let mut store = must(LedgerWitnessStore::create(fixture.file(), binding()));
    let first = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("historical-chain-1"),
        },
        segment: Some(0),
        sealed: false,
    };
    let sealed = LedgerWitnessFrontier {
        sealed: true,
        ..first
    };
    let next_segment = LedgerWitnessFrontier {
        segment: Some(1),
        ..first
    };
    must(store.advance(LedgerWitnessFrontier::empty(), first));
    must(store.advance(first, sealed));
    must(store.advance(sealed, next_segment));
    let bytes = must(store.bytes_for_test());
    for frontier in [first, sealed, next_segment] {
        assert!(must(store.has_acknowledged_frontier(frontier)));
    }
    assert!(!must(store.has_acknowledged_frontier(
        LedgerWitnessFrontier {
            segment: Some(19),
            ..first
        }
    )));
    drop(store);
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    for frontier in [first, sealed, next_segment] {
        assert!(must(recovered.has_acknowledged_frontier(frontier)));
    }
    assert_eq!(must(recovered.bytes_for_test()), bytes);
}

#[test]
fn failed_witness_append_is_not_historical_acknowledgment_after_reopen() {
    let fixture = Fixture::new();
    let mut store = must(LedgerWitnessStore::create(fixture.file(), binding()));
    let first = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("historical-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    must(store.advance(LedgerWitnessFrontier::empty(), first));
    drop(store);
    let mut readonly = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    // Keep recovery durable, then inject the original real read-only append failure.
    readonly.use_append_file_for_test(must(File::open(fixture.root.join("witness"))));
    let second = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 2,
            chain_digest: digest("historical-chain-2"),
        },
        ..first
    };
    let bytes = must(readonly.bytes_for_test());
    assert_eq!(
        readonly.advance(first, second),
        Err(DurableLedgerError::Indeterminate)
    );
    assert_eq!(
        readonly.has_acknowledged_frontier(first),
        Err(DurableLedgerError::Poisoned)
    );
    assert_eq!(
        readonly.has_acknowledged_frontier(second),
        Err(DurableLedgerError::Poisoned)
    );
    drop(readonly);
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert!(must(recovered.has_acknowledged_frontier(first)));
    assert!(!must(recovered.has_acknowledged_frontier(second)));
    assert_eq!(must(recovered.bytes_for_test()), bytes);
}

#[test]
fn historical_witness_is_not_published_when_recovery_sync_fails() {
    let fixture = Fixture::new();
    let mut store = must(LedgerWitnessStore::create(fixture.file(), binding()));
    let first = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("historical-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    must(store.advance(LedgerWitnessFrontier::empty(), first));
    drop(store);
    let bytes = must(fs::read(fixture.root.join("witness")));
    assert!(matches!(
        LedgerWitnessStore::recover_with_sync(fixture.file(), binding(), |_| {
            Err(std::io::Error::from(std::io::ErrorKind::Other))
        }),
        Err(DurableLedgerError::Indeterminate)
    ));
    assert_eq!(must(fs::read(fixture.root.join("witness"))), bytes);
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert!(must(recovered.has_acknowledged_frontier(first)));
}
