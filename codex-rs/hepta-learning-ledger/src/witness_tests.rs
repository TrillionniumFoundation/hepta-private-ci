use super::*;
use std::cell::Cell;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

static NEXT: AtomicU64 = AtomicU64::new(0);

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn binding() -> Digest32 {
    digest("production-ledger-witness-binding")
}

struct Fixture {
    root: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-learning-witness-{}-{serial}",
            std::process::id()
        ));
        must(fs::create_dir(&root));
        must(File::create(root.join("witness")));
        Self { root }
    }

    fn file(&self) -> File {
        must(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.root.join("witness")),
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

#[test]
fn witness_advances_monotonically_and_recovers_exact_frontier() {
    let fixture = Fixture::new();
    let mut store = must(LedgerWitnessStore::create(fixture.file(), binding()));
    let empty = LedgerWitnessFrontier::empty();
    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("chain-1"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(must(store.advance(empty, one)), one);
    assert_eq!(must(store.frontier()), one);
    drop(store);

    let mut recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), one);
    let two = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 2,
            chain_digest: digest("chain-2"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(must(recovered.advance(one, two)), two);
}

#[test]
fn witness_rejects_skips_and_binding_mismatch() {
    let fixture = Fixture::new();
    let mut store = must(LedgerWitnessStore::create(fixture.file(), binding()));
    let skipped = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 2,
            chain_digest: digest("chain-2"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(
        store.advance(LedgerWitnessFrontier::empty(), skipped),
        Err(DurableLedgerError::InvalidAnchor)
    );
    drop(store);
    assert!(matches!(
        LedgerWitnessStore::recover(fixture.file(), digest("other-binding")),
        Err(DurableLedgerError::BindingMismatch)
    ));
}

#[test]
fn witness_creation_rewinds_an_empty_file_before_initializing() {
    let fixture = Fixture::new();
    let mut file = fixture.file();
    must(file.seek(SeekFrom::Start(4096)));
    assert_eq!(must(file.metadata()).len(), 0);
    let mut store = must(LedgerWitnessStore::create(file, binding()));
    let mut expected_header = MAGIC.to_vec();
    expected_header.extend_from_slice(binding().as_array());
    let checksum = Digest32::of_bytes(&expected_header);
    expected_header.extend_from_slice(checksum.as_array());
    assert_eq!(must(store.file.metadata()).len(), HEADER as u64);
    assert_eq!(must(store.bytes_for_test()), expected_header);

    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("cursor-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(
        must(store.advance(LedgerWitnessFrontier::empty(), one)),
        one
    );
    drop(store);
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), one);
    assert_eq!(
        must(recovered.file.metadata()).len(),
        (HEADER + FRAME) as u64
    );
}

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
    let sync_calls = Cell::new(0);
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
fn readonly_witness_recovery_rejects_unavailable_file_sync() {
    let fixture = Fixture::new();
    drop(must(LedgerWitnessStore::create(fixture.file(), binding())));
    let file = must(File::open(fixture.root.join("witness")));
    assert_eq!(
        LedgerWitnessStore::recover(file, binding()).err(),
        Some(DurableLedgerError::Indeterminate)
    );
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), LedgerWitnessFrontier::empty());
}

#[cfg(feature = "qualification-legacy-write")]
#[test]
fn readonly_append_after_normal_recovery_preserves_header_and_owner_lock() {
    let fixture = Fixture::new();
    drop(must(LedgerWitnessStore::create(fixture.file(), binding())));
    let header = must(fs::read(fixture.root.join("witness")));
    let readonly = must(File::open(fixture.root.join("witness")));
    let mut recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()))
        .with_append_file_for_qualification(readonly);
    assert_eq!(must(recovered.frontier()), LedgerWitnessFrontier::empty());
    assert!(matches!(
        fixture.file().try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("readonly-append-chain-1"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(
        recovered.advance(LedgerWitnessFrontier::empty(), one),
        Err(DurableLedgerError::Indeterminate)
    );
    assert_eq!(recovered.frontier(), Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        fixture.file().try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    drop(recovered);
    assert_eq!(must(fs::read(fixture.root.join("witness"))), header);
    let contender = fixture.file();
    must(contender.try_lock());
    must(contender.unlock());
    drop(contender);
    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), LedgerWitnessFrontier::empty());
}
