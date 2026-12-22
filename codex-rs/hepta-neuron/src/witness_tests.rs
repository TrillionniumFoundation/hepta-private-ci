use super::*;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

#[cfg(target_os = "linux")]
use crate::observe_original_file_anchor_v1;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-neuron-witness-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&root));
        checked(
            OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(root.join("witness")),
        );
        Self(root)
    }

    fn path(&self) -> PathBuf {
        self.0.join("witness")
    }

    fn file(&self) -> File {
        checked(OpenOptions::new().read(true).write(true).open(self.path()))
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn scope() -> JournalScope {
    JournalScope {
        scope_digest: Digest32::of_bytes(b"subject"),
        objective_digest: Digest32::of_bytes(b"objective"),
    }
}

fn generation() -> Generation {
    checked(Generation::new(/*value*/ 1))
}

fn anchor(sequence: u64) -> JournalAnchor {
    JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_bytes(format!("checkpoint-{sequence}").as_bytes()),
    }
}

#[test]
fn witness_history_survives_reopen_and_fences_stale_cas() {
    let fixture = Fixture::new();
    {
        let mut store = checked(FileAnchorWitnessStore::open(
            fixture.file(),
            scope(),
            generation(),
            /*max_records*/ 8,
        ));
        checked(store.compare_and_swap(/*expected*/ None, anchor(/*sequence*/ 1)));
        checked(store.compare_and_swap(Some(anchor(/*sequence*/ 1)), anchor(/*sequence*/ 2)));
        assert_eq!(checked(store.current()), Some(anchor(/*sequence*/ 2)));
    }
    let mut reopened = checked(FileAnchorWitnessStore::open(
        fixture.file(),
        scope(),
        generation(),
        /*max_records*/ 8,
    ));
    assert_eq!(checked(reopened.current()), Some(anchor(/*sequence*/ 2)));
    assert_eq!(
        reopened.compare_and_swap(Some(anchor(/*sequence*/ 1)), anchor(/*sequence*/ 2)),
        Err(WitnessStoreError::Conflict)
    );
    assert_eq!(checked(reopened.current()), Some(anchor(/*sequence*/ 2)));
}

#[test]
fn wrong_scope_generation_and_corruption_never_reinitialize_history() {
    let fixture = Fixture::new();
    {
        let mut store = checked(FileAnchorWitnessStore::open(
            fixture.file(),
            scope(),
            generation(),
            /*max_records*/ 8,
        ));
        checked(store.compare_and_swap(/*expected*/ None, anchor(/*sequence*/ 1)));
    }
    let original = checked(fs::read(fixture.path()));
    let mut changed_scope = scope();
    changed_scope.scope_digest = Digest32::of_bytes(b"other-subject");
    assert_eq!(
        FileAnchorWitnessStore::open(
            fixture.file(),
            changed_scope,
            generation(),
            /*max_records*/ 8,
        )
        .err(),
        Some(WitnessStoreError::ContextMismatch)
    );
    assert_eq!(checked(fs::read(fixture.path())), original);

    let generation_two = checked(Generation::new(/*value*/ 2));
    assert_eq!(
        FileAnchorWitnessStore::open(
            fixture.file(),
            scope(),
            generation_two,
            /*max_records*/ 8,
        )
        .err(),
        Some(WitnessStoreError::ContextMismatch)
    );
    let mut corrupt = original;
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    checked(fs::write(fixture.path(), &corrupt));
    assert_eq!(
        FileAnchorWitnessStore::open(
            fixture.file(),
            scope(),
            generation(),
            /*max_records*/ 8,
        )
        .err(),
        Some(WitnessStoreError::Corrupt)
    );
    assert_eq!(checked(fs::read(fixture.path())), corrupt);
}

#[test]
fn witness_capacity_and_independent_writer_are_bounded() {
    let fixture = Fixture::new();
    let mut store = checked(FileAnchorWitnessStore::open(
        fixture.file(),
        scope(),
        generation(),
        /*max_records*/ 1,
    ));
    assert_eq!(
        FileAnchorWitnessStore::open(
            fixture.file(),
            scope(),
            generation(),
            /*max_records*/ 1,
        )
        .err(),
        Some(WitnessStoreError::Busy)
    );
    checked(store.compare_and_swap(/*expected*/ None, anchor(/*sequence*/ 1)));
    assert_eq!(
        store.compare_and_swap(Some(anchor(/*sequence*/ 1)), anchor(/*sequence*/ 2)),
        Err(WitnessStoreError::Capacity)
    );
}

#[cfg(target_os = "linux")]
#[test]
fn original_readonly_witness_observer_does_not_take_the_live_writer_lock() {
    let fixture = Fixture::new();
    let mut writer = checked(FileAnchorWitnessStore::open(
        fixture.file(),
        scope(),
        generation(),
        /*max_records*/ 8,
    ));
    let readonly = checked(File::open(fixture.path()));
    let original = checked(fs::read(fixture.path()));
    assert!(matches!(
        readonly.try_lock_shared(),
        Err(TryLockError::WouldBlock)
    ));
    assert_eq!(
        checked(observe_original_file_anchor_v1(
            &readonly,
            scope(),
            generation(),
            /*max_records*/ 8
        )),
        None,
    );
    assert_eq!(checked(fs::read(fixture.path())), original);
    assert!(matches!(
        readonly.try_lock_shared(),
        Err(TryLockError::WouldBlock)
    ));

    checked(writer.compare_and_swap(/*expected*/ None, anchor(/*sequence*/ 1)));
    let committed = checked(fs::read(fixture.path()));
    assert_eq!(
        checked(observe_original_file_anchor_v1(
            &readonly,
            scope(),
            generation(),
            /*max_records*/ 8
        )),
        Some(anchor(/*sequence*/ 1)),
    );
    assert_eq!(checked(fs::read(fixture.path())), committed);
    assert!(matches!(
        readonly.try_lock_shared(),
        Err(TryLockError::WouldBlock)
    ));
    drop(writer);
    checked(readonly.try_lock_shared());
    checked(readonly.unlock());
}

#[cfg(target_os = "linux")]
#[test]
fn original_readonly_witness_observer_rejects_empty_and_partial_without_repair() {
    let fixture = Fixture::new();
    let readonly = checked(File::open(fixture.path()));
    assert_eq!(
        observe_original_file_anchor_v1(&readonly, scope(), generation(), /*max_records*/ 8),
        Err(WitnessStoreError::Corrupt),
    );
    assert!(checked(fs::read(fixture.path())).is_empty());
    let writer = checked(FileAnchorWitnessStore::open(
        fixture.file(),
        scope(),
        generation(),
        /*max_records*/ 8,
    ));
    let mut partial = checked(fs::read(fixture.path()));
    partial.push(/*value*/ 1);
    checked(fs::write(fixture.path(), &partial));
    assert_eq!(
        observe_original_file_anchor_v1(&readonly, scope(), generation(), /*max_records*/ 8),
        Err(WitnessStoreError::Corrupt),
    );
    assert_eq!(checked(fs::read(fixture.path())), partial);
    assert!(matches!(
        readonly.try_lock_shared(),
        Err(TryLockError::WouldBlock)
    ));
    drop(writer);
}

#[path = "witness_physical_current_tests.rs"]
mod physical_current;
