use std::cell::RefCell;
use std::fmt::Debug;
use std::rc::Rc;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use tempfile::TempDir;

use super::*;
use crate::OwnerReadinessV1;
use crate::OwnerSummaryV1;
use crate::SnapshotRequestV1;
use crate::collect_snapshot;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Event {
    StoreLoad,
    AnchorLoad,
    StoreCommit {
        expected: PlannerJournalHeadV1,
        proposed: PlannerJournalHeadV1,
    },
    AnchorAdvance {
        expected: PlannerJournalHeadV1,
        proposed: PlannerJournalHeadV1,
    },
}

type Events = Rc<RefCell<Vec<Event>>>;

#[derive(Debug)]
struct ObservedStore<S> {
    inner: S,
    events: Events,
    fail_commit: bool,
    returned_head: Option<PlannerJournalHeadV1>,
}

impl<S: PlannerJournalStoreV1> PlannerJournalStoreV1 for ObservedStore<S> {
    fn load(&mut self) -> Result<Option<Vec<u8>>, PlannerJournalStoreError> {
        self.events.borrow_mut().push(Event::StoreLoad);
        self.inner.load()
    }

    fn compare_and_commit(
        &mut self,
        expected: PlannerJournalHeadV1,
        journal: &PlannerJournalV1,
    ) -> Result<PlannerJournalHeadV1, PlannerJournalStoreError> {
        self.events.borrow_mut().push(Event::StoreCommit {
            expected,
            proposed: journal.head(),
        });
        if self.fail_commit {
            return Err(store_failure());
        }
        let actual = self.inner.compare_and_commit(expected, journal)?;
        Ok(self.returned_head.unwrap_or(actual))
    }
}

#[derive(Debug)]
struct ObservedAnchor<A> {
    inner: A,
    events: Events,
    fail_advance: bool,
}

impl<A: PlannerJournalAnchorV1> PlannerJournalAnchorV1 for ObservedAnchor<A> {
    fn load_head(&mut self) -> Result<PlannerJournalHeadV1, PlannerJournalStoreError> {
        self.events.borrow_mut().push(Event::AnchorLoad);
        self.inner.load_head()
    }

    fn compare_and_advance(
        &mut self,
        expected: PlannerJournalHeadV1,
        next: PlannerJournalHeadV1,
    ) -> Result<(), PlannerJournalStoreError> {
        self.events.borrow_mut().push(Event::AnchorAdvance {
            expected,
            proposed: next,
        });
        if self.fail_advance {
            return Err(anchor_failure());
        }
        self.inner.compare_and_advance(expected, next)
    }
}

fn store_failure() -> PlannerJournalStoreError {
    PlannerJournalStoreError::Io {
        operation: "injected store failure before commit",
        kind: ErrorKind::Other,
    }
}

fn anchor_failure() -> PlannerJournalStoreError {
    PlannerJournalStoreError::Io {
        operation: "injected anchor failure before advance",
        kind: ErrorKind::Other,
    }
}

fn staged_journal() -> PlannerJournalV1 {
    let digest = |value: &str| Digest32::of_bytes(value.as_bytes());
    let owner_id = must(StableId::new("durable-commit-owner"));
    let generation = must(Generation::new(1));
    let objective = digest("durable-commit-objective");
    let configuration = digest("durable-commit-configuration");
    let snapshot = must(collect_snapshot(
        SnapshotRequestV1 {
            objective_digest: objective,
            body_generation: generation,
            configuration_digest: configuration,
            revocation_frontier_digest: digest("durable-commit-revocations"),
            snapshot_policy_digest: digest("durable-commit-policy"),
            collected_at_micros: 100,
            maximum_owner_age_micros: 50,
            expires_at_micros: 500,
            required_owner_ids: vec![owner_id.clone()],
        },
        vec![OwnerSummaryV1 {
            owner_id,
            revision: must(Revision::new(1)),
            objective_digest: objective,
            body_generation: generation,
            configuration_digest: configuration,
            observed_at_micros: 90,
            expires_at_micros: 500,
            readiness: OwnerReadinessV1::Ready,
            source_frontier_digest: digest("durable-commit-frontier"),
            support_digest: digest("durable-commit-support"),
        }],
    ));
    let mut journal = PlannerJournalV1::new();
    must(journal.record_snapshot(&snapshot));
    journal
}

#[test]
fn durable_commit_keeps_local_state_and_anchor_when_store_fails() {
    let events = Events::default();
    let old = PlannerJournalV1::new().export_bytes();
    let staged = staged_journal();
    let next = staged.head();
    let mut durable = must(DurablePlannerJournalV1::open(
        ObservedStore {
            inner: InMemoryPlannerJournalStoreV1::from_bytes(old.clone()),
            events: Rc::clone(&events),
            fail_commit: true,
            returned_head: None,
        },
        ObservedAnchor {
            inner: InMemoryPlannerJournalAnchorV1::default(),
            events: Rc::clone(&events),
            fail_advance: false,
        },
    ));
    events.borrow_mut().clear();
    assert_eq!(
        durable.commit(staged),
        Err(DurablePlannerJournalError::Store(store_failure()))
    );
    assert_eq!(durable.head(), PlannerJournalHeadV1::empty());
    assert_eq!(durable.journal().export_bytes(), old);
    assert_eq!(
        events.borrow().as_slice(),
        &[Event::StoreCommit {
            expected: PlannerJournalHeadV1::empty(),
            proposed: next,
        }]
    );
    let (_, store, mut anchor) = durable.into_parts();
    assert_eq!(store.inner.bytes(), Some(old.as_slice()));
    assert_eq!(
        must(anchor.inner.load_head()),
        PlannerJournalHeadV1::empty()
    );
}

#[test]
fn durable_commit_checks_full_sequence_and_digest_before_local_publication() {
    let staged = staged_journal();
    let next = staged.head();
    let mut reported_heads = vec![PlannerJournalHeadV1::empty()];
    for sequence in [0, 1_u64 << 63, u64::MAX] {
        reported_heads.push(PlannerJournalHeadV1 {
            sequence,
            entry_digest: next.entry_digest,
        });
    }
    for byte in 0..32 {
        for bit in 0..8 {
            let mut digest = *next.entry_digest.as_array();
            digest[byte] ^= 1 << bit;
            reported_heads.push(PlannerJournalHeadV1 {
                sequence: next.sequence,
                entry_digest: Digest32::from_array(digest),
            });
        }
    }
    for committed in reported_heads {
        assert_ne!(committed, next);
        let events = Events::default();
        let old = PlannerJournalV1::new().export_bytes();
        let mut durable = must(DurablePlannerJournalV1::open(
            ObservedStore {
                inner: InMemoryPlannerJournalStoreV1::from_bytes(old.clone()),
                events: Rc::clone(&events),
                fail_commit: false,
                returned_head: Some(committed),
            },
            ObservedAnchor {
                inner: InMemoryPlannerJournalAnchorV1::default(),
                events: Rc::clone(&events),
                fail_advance: false,
            },
        ));
        events.borrow_mut().clear();
        assert_eq!(
            durable.commit(staged.clone()),
            Err(DurablePlannerJournalError::Store(
                PlannerJournalStoreError::ForkDetected {
                    anchor: next,
                    journal: committed
                }
            ))
        );
        assert_eq!(durable.head(), PlannerJournalHeadV1::empty());
        assert_eq!(durable.journal().export_bytes(), old);
        assert_eq!(
            events.borrow().as_slice(),
            &[Event::StoreCommit {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next,
            }]
        );
        let (_, store, mut anchor) = durable.into_parts();
        assert_eq!(store.inner.bytes(), Some(staged.export_bytes().as_slice()));
        assert_eq!(
            must(anchor.inner.load_head()),
            PlannerJournalHeadV1::empty()
        );
    }
}

#[test]
fn durable_commit_advances_the_anchor_after_accepting_the_exact_receipt() {
    let events = Events::default();
    let staged = staged_journal();
    let next = staged.head();
    let expected_bytes = staged.export_bytes();
    let mut durable = must(DurablePlannerJournalV1::open(
        ObservedStore {
            inner: InMemoryPlannerJournalStoreV1::default(),
            events: Rc::clone(&events),
            fail_commit: false,
            returned_head: None,
        },
        ObservedAnchor {
            inner: InMemoryPlannerJournalAnchorV1::default(),
            events: Rc::clone(&events),
            fail_advance: false,
        },
    ));
    events.borrow_mut().clear();
    must(durable.commit(staged));
    assert_eq!(durable.head(), next);
    assert_eq!(durable.journal().export_bytes(), expected_bytes);
    assert_eq!(
        events.borrow().as_slice(),
        &[
            Event::StoreCommit {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next
            },
            Event::AnchorAdvance {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next
            },
        ]
    );
    let (_, store, mut anchor) = durable.into_parts();
    assert_eq!(store.inner.bytes(), Some(expected_bytes.as_slice()));
    assert_eq!(must(anchor.inner.load_head()), next);
}

#[test]
fn durable_commit_retains_real_file_state_and_recovers_after_anchor_error() {
    let directory = must(TempDir::new());
    let journal_path = directory.path().join("planner.journal");
    let anchor_path = directory.path().join("planner.anchor");
    let mut store = FilePlannerJournalStoreV1::new(&journal_path);
    must(store.compare_and_commit(PlannerJournalHeadV1::empty(), &PlannerJournalV1::new()));
    let old_journal = must(fs::read(&journal_path));
    let backup_path = store.backup_path().to_owned();
    let mut anchor = FilePlannerJournalAnchorV1::new(&anchor_path);
    must(anchor.compare_and_advance(PlannerJournalHeadV1::empty(), PlannerJournalHeadV1::empty()));
    let old_anchor = must(fs::read(&anchor_path));
    let events = Events::default();
    let staged = staged_journal();
    let next = staged.head();
    let expected_bytes = staged.export_bytes();
    let mut durable = must(DurablePlannerJournalV1::open(
        ObservedStore {
            inner: store,
            events: Rc::clone(&events),
            fail_commit: false,
            returned_head: None,
        },
        ObservedAnchor {
            inner: anchor,
            events: Rc::clone(&events),
            fail_advance: true,
        },
    ));
    events.borrow_mut().clear();
    assert_eq!(
        durable.commit(staged),
        Err(DurablePlannerJournalError::Store(anchor_failure()))
    );
    assert_eq!(durable.head(), next);
    assert_eq!(durable.journal().export_bytes(), expected_bytes);
    assert_eq!(must(fs::read(&journal_path)), expected_bytes);
    assert_eq!(must(fs::read(&backup_path)), old_journal);
    assert_eq!(must(fs::read(&anchor_path)), old_anchor);
    assert_eq!(
        events.borrow().as_slice(),
        &[
            Event::StoreCommit {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next
            },
            Event::AnchorAdvance {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next
            },
        ]
    );
    let (_, store, mut anchor) = durable.into_parts();
    anchor.fail_advance = false;
    events.borrow_mut().clear();
    let reopened = must(DurablePlannerJournalV1::open(store, anchor));
    assert_eq!(reopened.head(), next);
    assert_eq!(reopened.journal().export_bytes(), expected_bytes);
    assert_eq!(
        events.borrow().as_slice(),
        &[
            Event::StoreLoad,
            Event::AnchorLoad,
            Event::AnchorAdvance {
                expected: PlannerJournalHeadV1::empty(),
                proposed: next
            },
        ]
    );
    let (_, _, mut anchor) = reopened.into_parts();
    assert_eq!(must(anchor.inner.load_head()), next);
    assert_eq!(must(fs::read(&journal_path)), expected_bytes);
    assert_eq!(must(fs::read(&backup_path)), old_journal);
    assert!(!journal_path.with_extension("lock").exists());
    assert!(!anchor_path.with_extension("lock").exists());
}
