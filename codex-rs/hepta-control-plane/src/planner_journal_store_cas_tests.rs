use std::fmt::Debug;

use codex_hepta_types::Digest32;
use tempfile::TempDir;

use super::*;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn stale_heads() -> [PlannerJournalHeadV1; 4] {
    [
        PlannerJournalHeadV1 {
            sequence: 1,
            entry_digest: Digest32::from_array([1; 32]),
        },
        PlannerJournalHeadV1 {
            sequence: 1_u64 << 63,
            entry_digest: Digest32::from_array([0; 32]),
        },
        PlannerJournalHeadV1 {
            sequence: u64::MAX,
            entry_digest: Digest32::from_array([255; 32]),
        },
        PlannerJournalHeadV1 {
            sequence: 0,
            entry_digest: Digest32::from_array([1; 32]),
        },
    ]
}

#[test]
fn in_memory_store_compares_the_complete_head_before_changing_bytes() {
    let journal = PlannerJournalV1::new();
    let original = journal.export_bytes();
    let mut store = InMemoryPlannerJournalStoreV1::from_bytes(original.clone());
    for expected in stale_heads() {
        assert_eq!(
            store.compare_and_commit(expected, &journal),
            Err(PlannerJournalStoreError::Conflict {
                expected,
                actual: PlannerJournalHeadV1::empty(),
            })
        );
        assert_eq!(store.bytes(), Some(original.as_slice()));
    }
    assert_eq!(
        must(store.compare_and_commit(PlannerJournalHeadV1::empty(), &journal)),
        journal.head()
    );
}

#[test]
fn file_store_rejects_stale_heads_before_replacing_journal_or_backup() {
    let directory = must(TempDir::new());
    let path = directory.path().join("planner.journal");
    let journal = PlannerJournalV1::new();
    let mut store = FilePlannerJournalStoreV1::new(&path);
    must(store.compare_and_commit(PlannerJournalHeadV1::empty(), &journal));
    let original = must(fs::read(&path));
    let backup = b"unchanged prior backup";
    must(fs::write(store.backup_path(), backup));
    for expected in stale_heads() {
        assert_eq!(
            store.compare_and_commit(expected, &journal),
            Err(PlannerJournalStoreError::Conflict {
                expected,
                actual: PlannerJournalHeadV1::empty(),
            })
        );
        assert_eq!(must(fs::read(&path)), original);
        assert_eq!(
            must(fs::read(store.backup_path())).as_slice(),
            backup.as_slice()
        );
        assert!(!path.with_extension("lock").exists());
        assert!(!path.with_extension("tmp").exists());
        assert!(!store.backup_path().with_extension("bak.tmp").exists());
    }
}

#[test]
fn file_anchor_preserves_conflict_priority_and_the_durable_head() {
    let directory = must(TempDir::new());
    let path = directory.path().join("planner.anchor");
    let mut anchor = FilePlannerJournalAnchorV1::new(&path);
    let current = PlannerJournalHeadV1 {
        sequence: 2,
        entry_digest: Digest32::from_array([7; 32]),
    };
    let proposed = PlannerJournalHeadV1 {
        sequence: 1,
        entry_digest: Digest32::from_array([8; 32]),
    };
    must(anchor.compare_and_advance(PlannerJournalHeadV1::empty(), current));
    let original = must(fs::read(&path));
    for expected in stale_heads() {
        assert_eq!(
            anchor.compare_and_advance(expected, proposed),
            Err(PlannerJournalStoreError::Conflict {
                expected,
                actual: current,
            })
        );
        assert_eq!(must(fs::read(&path)), original);
        assert_eq!(must(anchor.load_head()), current);
        assert!(!path.with_extension("lock").exists());
    }
    assert_eq!(
        anchor.compare_and_advance(current, proposed),
        Err(PlannerJournalStoreError::AnchorRegression { current, proposed })
    );
    assert_eq!(must(fs::read(&path)), original);
    assert_eq!(must(anchor.load_head()), current);
    assert!(!path.with_extension("lock").exists());
    assert!(!path.with_extension("tmp").exists());
}

#[test]
fn file_store_reports_busy_before_reading_an_invalid_journal() {
    let directory = must(TempDir::new());
    let path = directory.path().join("planner.journal");
    let lock = path.with_extension("lock");
    must(fs::write(&path, b"invalid journal bytes"));
    must(fs::write(&lock, b"existing lock"));
    let mut store = FilePlannerJournalStoreV1::new(&path);
    assert_eq!(
        store.compare_and_commit(stale_heads()[0], &PlannerJournalV1::new()),
        Err(PlannerJournalStoreError::Busy)
    );
    assert_eq!(must(fs::read(&path)).as_slice(), b"invalid journal bytes");
    assert_eq!(must(fs::read(&lock)).as_slice(), b"existing lock");
    assert!(!store.backup_path().exists());
    assert!(!path.with_extension("tmp").exists());
}
