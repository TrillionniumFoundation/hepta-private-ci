use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU8;

fn observe<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    receipt: &CellDecisionReceiptV1,
) -> Result<CellWitnessedCheckpointV1, CellExecutionError> {
    journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    )
}

#[test]
fn current_export_keeps_shared_frame_and_partition_identities_across_cold_recovery() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    assert_eq!(
        journal.witnessed_checkpoint(&scope("run1"), &id("operation"), d("query")),
        Err(CellExecutionError::CommitConflict)
    );
    let proposed = proposal(&mut journal, input("run1"));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposed,
        /*now_micros*/ 13,
    ));
    let first = checked(observe(&journal, &receipt));
    let other = proposal(&mut journal, input("run2"));
    let bytes = journal_bytes(&mut journal);
    let witness = checked(journal.witness.current());
    let current = checked(observe(&journal, &receipt));
    assert_eq!(
        current,
        CellWitnessedCheckpointV1 {
            shared_frame_anchor: checked(witness.ok_or("shared frame anchor")),
            ..first.clone()
        }
    );
    assert!(current.shared_frame_anchor.sequence > first.shared_frame_anchor.sequence);
    let numeric = checked(
        current
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or("checkpoint"),
    );
    assert!(current.shared_frame_anchor.sequence > numeric.sequence());
    assert_ne!(
        current.shared_frame_anchor.checkpoint_digest,
        numeric.digest()
    );
    assert_eq!(current.receipt, receipt);
    assert_eq!(
        current.partition_snapshot,
        checked(journal.snapshot(&scope("run1")))
    );
    assert_eq!(
        observe(&journal, other.receipt()),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        (bytes.clone(), witness)
    );

    drop(journal);
    let mut reopened = fixture.open();
    assert_eq!(checked(observe(&reopened, &receipt)), current);
    assert_eq!(
        observe(&reopened, other.receipt()),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(journal_bytes(&mut reopened), bytes);
}

#[test]
fn historical_receipts_cannot_replace_current_state_before_or_after_a_frontier_reset() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = proposal(&mut journal, input("run1"));
    let first = checked(commit_cell_step(
        &mut journal,
        first,
        /*now_micros*/ 13,
    ));
    let initial_header = checked(observe(&journal, &first)).journal_header_digest;
    let mut next = input("run1");
    next.operation_id = id("next");
    next.monotonic_micros = 20;
    let next = proposal(&mut journal, next);
    let next = checked(commit_cell_step(&mut journal, next, /*now_micros*/ 23));
    assert_eq!(
        checked(journal.lookup(
            &first.scope,
            &first.operation_id,
            first.semantic_request_digest
        )),
        Some(first.clone())
    );
    assert_eq!(
        observe(&journal, &first),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(checked(observe(&journal, &next)).receipt, next);

    checked(journal.reset_at_frontier(
        &scope("run1"),
        d("replacement-source"),
        /*writer_epoch*/ 2,
    ));
    let reset = checked(journal.snapshot(&scope("run1")));
    assert_eq!(
        (
            reset.source_frontier,
            reset.writer_epoch,
            reset.revision,
            reset.checkpoint.clone()
        ),
        (d("replacement-source"), 2, 3, None)
    );
    assert_eq!(
        checked(journal.lookup(
            &next.scope,
            &next.operation_id,
            next.semantic_request_digest
        )),
        Some(next.clone())
    );
    assert_eq!(
        observe(&journal, &next),
        Err(CellExecutionError::CommitConflict)
    );
    drop(journal);
    let mut journal = fixture.open();
    assert_eq!(checked(journal.snapshot(&scope("run1"))), reset);
    assert_eq!(
        observe(&journal, &next),
        Err(CellExecutionError::CommitConflict)
    );

    let mut fresh = input("run1");
    fresh.operation_id = id("after-reset");
    fresh.source_frontier = reset.source_frontier;
    fresh.monotonic_micros = 30;
    let fresh = proposal(&mut journal, fresh);
    let fresh = checked(commit_cell_step(
        &mut journal,
        fresh,
        /*now_micros*/ 33,
    ));
    let current = checked(observe(&journal, &fresh));
    assert_eq!(current.journal_header_digest, initial_header);
    assert_eq!(
        current.partition_snapshot,
        checked(journal.snapshot(&scope("run1")))
    );
    assert_eq!(
        (
            current.partition_snapshot.source_frontier,
            current.partition_snapshot.writer_epoch,
            current.partition_snapshot.revision
        ),
        (reset.source_frontier, 2, 4)
    );
    assert_eq!(
        observe(&journal, &first),
        Err(CellExecutionError::CommitConflict)
    );
    drop(journal);
    assert_eq!(checked(observe(&fixture.open(), &fresh)), current);
}

struct ReadFault<W> {
    inner: W,
    mode: Arc<AtomicU8>,
}

impl<W: AnchorWitnessStore> AnchorWitnessStore for ReadFault<W> {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let actual = self.inner.current()?;
        match self.mode.load(Ordering::SeqCst) {
            1 => Err(WitnessStoreError::Unavailable),
            2 => Ok(None),
            3 => Ok(Some(JournalAnchor {
                sequence: actual.map_or(1, |a| a.sequence + 1),
                checkpoint_digest: d("another-writer"),
            })),
            4 => {
                // The observation succeeds, then an external change becomes
                // visible on the next read. No continuing freshness is promised.
                self.mode.store(3, Ordering::SeqCst);
                Ok(actual)
            }
            _ => Ok(actual),
        }
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn current_witness_is_observed_and_failures_never_repair_or_mutate_the_owner() {
    let fixture = Fixture::new();
    let mode = Arc::new(AtomicU8::new(0));
    let witness = ReadFault {
        inner: fixture.witness(),
        mode: Arc::clone(&mode),
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        specs(),
        /*max_records*/ 64,
    ));
    let proposed = proposal(&mut journal, input("run1"));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposed,
        /*now_micros*/ 13,
    ));
    let original = checked(observe(&journal, &receipt));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.inner.current()),
        checked(journal.snapshot(&receipt.scope)),
    );
    for (fault, expected) in [
        (1, CellExecutionError::OwnerUnavailable),
        (2, CellExecutionError::CommitUncertain),
        (3, CellExecutionError::CommitUncertain),
    ] {
        mode.store(fault, Ordering::SeqCst);
        assert_eq!(observe(&journal, &receipt), Err(expected));
    }
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.inner.current()),
            checked(journal.snapshot(&receipt.scope))
        ),
        before
    );
    mode.store(0, Ordering::SeqCst);
    assert_eq!(checked(observe(&journal, &receipt)), original);
    mode.store(4, Ordering::SeqCst);
    assert_eq!(checked(observe(&journal, &receipt)), original);
    assert_eq!(
        observe(&journal, &receipt),
        Err(CellExecutionError::CommitUncertain)
    );
}

#[test]
fn uncertain_commit_requires_explicit_recovery_before_exporting_the_original_receipt() {
    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let witness = FailOnce {
        inner: fixture.witness(),
        fail: Arc::clone(&fail),
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        specs(),
        /*max_records*/ 64,
    ));
    let proposed = proposal(&mut journal, input("run1"));
    let expected = proposed.receipt().clone();
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        commit_cell_step(&mut journal, proposed, /*now_micros*/ 13),
        Err(CellExecutionError::CommitUncertain)
    );
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        observe(&journal, &expected),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
    checked(journal.recover());
    let recovered = checked(observe(&journal, &expected));
    assert_eq!(recovered.receipt, expected);
    drop(journal);
    assert_eq!(checked(observe(&fixture.open(), &expected)), recovered);
}

#[test]
fn scope_and_operation_keys_cannot_substitute_evidence_or_mutate_retained_values() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let a = proposal(&mut journal, input("run1"));
    let a = checked(commit_cell_step(&mut journal, a, /*now_micros*/ 13));
    let b = proposal(&mut journal, input("run2"));
    let b = checked(commit_cell_step(&mut journal, b, /*now_micros*/ 14));
    let actual = checked(observe(&journal, &a));
    let mut wrong_scope = a.scope.clone();
    wrong_scope.principal_digest = d("other-principal");
    assert_eq!(
        journal.witnessed_checkpoint(&wrong_scope, &a.operation_id, a.semantic_request_digest),
        Err(CellExecutionError::ScopeMismatch)
    );
    assert_eq!(
        journal.witnessed_checkpoint(&a.scope, &id("absent-operation"), a.semantic_request_digest),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.witnessed_checkpoint(&a.scope, &a.operation_id, b.semantic_request_digest),
        Err(CellExecutionError::OperationConflict)
    );
    let other = checked(observe(&journal, &b));
    assert_eq!(other.shared_frame_anchor, actual.shared_frame_anchor);
    assert_ne!(
        other.receipt.checkpoint_after,
        actual.receipt.checkpoint_after
    );

    let mut untrusted_copy = actual.clone();
    untrusted_copy.shared_frame_anchor = other.shared_frame_anchor;
    untrusted_copy.partition_snapshot = other.partition_snapshot;
    untrusted_copy.receipt.source_frontier = d("caller-edited");
    Arc::make_mut(&mut untrusted_copy.receipt.representation).drive_q24[0] += 1;
    assert_ne!(untrusted_copy, actual);
    assert_eq!(checked(observe(&journal, &a)), actual);
    assert_eq!(
        checked(journal.lookup(&a.scope, &a.operation_id, a.semantic_request_digest)),
        Some(a)
    );
}
