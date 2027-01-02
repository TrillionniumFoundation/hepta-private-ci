use super::*;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

impl LedgerWitnessStore {
    pub(crate) fn use_append_file_for_test(&mut self, file: File) {
        self.qualification_append_file = Some(file);
    }
}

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
fn positioned_empty_file_initializes_a_recoverable_witness() {
    let fixture = Fixture::new();
    let mut file = fixture.file();
    must(file.seek(SeekFrom::Start(4_096)));
    let mut store = must(LedgerWitnessStore::create(file, binding()));
    let next = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("chain-1"),
        },
        segment: None,
        sealed: false,
    };
    assert_eq!(
        must(store.advance(LedgerWitnessFrontier::empty(), next)),
        next
    );
    drop(store);

    let recovered = must(LedgerWitnessStore::recover(fixture.file(), binding()));
    assert_eq!(must(recovered.frontier()), next);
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

#[path = "witness_recovery_tests.rs"]
mod recovery;

#[cfg(feature = "qualification-legacy-write")]
#[path = "witness_qualification_tests.rs"]
mod qualification;

#[path = "witness_history_tests.rs"]
mod historical;

#[test]
fn complete_unconfirmed_witness_frame_requires_successful_recovery_sync() {
    let fixture = Fixture::new();
    let mut store = LedgerWitnessStore::create(fixture.file(), binding()).unwrap();
    let one = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 1,
            chain_digest: digest("unconfirmed-chain"),
        },
        segment: None,
        sealed: false,
    };
    // Model the distinct window where a complete valid frame was written but
    // its sync never completed. No advance acknowledgement has been returned.
    store
        .file
        .write_all(&encode_frontier(one).unwrap())
        .unwrap();
    drop(store);

    let sync_attempted = std::cell::Cell::new(/*value*/ false);
    let recovered = LedgerWitnessStore::recover_with_sync(fixture.file(), binding(), |file| {
        sync_attempted.set(/*val*/ true);
        assert_eq!(file.metadata().unwrap().len(), (HEADER + FRAME) as u64);
        Err(std::io::Error::other("injected recovery sync failure"))
    });
    assert!(sync_attempted.get());
    assert!(matches!(recovered, Err(DurableLedgerError::Indeterminate)));

    // Failed synchronization exposes no owner and releases only its acquired
    // lock. A later real sync recovers the same frame without appending another.
    let recovered = LedgerWitnessStore::recover(fixture.file(), binding()).unwrap();
    assert_eq!(recovered.frontier(), Ok(one));
    assert_eq!(
        recovered.file.metadata().unwrap().len(),
        (HEADER + FRAME) as u64
    );
}

impl LedgerWitnessStore {
    // This method exists only in the cfg(test) module. It changes no File or
    // lock and cannot replace the real ledger append/sync being exercised.
    pub(crate) fn fail_next_advance_write_for_test(&mut self) {
        self.fail_next_advance_write = true;
    }
}
