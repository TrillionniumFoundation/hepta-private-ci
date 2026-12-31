use super::*;
use pretty_assertions::assert_eq;

fn operation(receipt: &CellDecisionReceiptV1) -> CellHistoricalOperationQueryV1 {
    CellHistoricalOperationQueryV1 {
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    }
}

#[test]
fn operation_history_derives_original_frames_across_reset_pending_and_cold_reopen() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = commit(&mut journal, input("run1"));
    let (first_anchor, first_state) = capture(&journal, &first);
    let other = commit(&mut journal, input("run2"));
    let (_, other_state) = capture(&journal, &other);
    let mut next = input("run1");
    next.operation_id = id("next");
    next.monotonic_micros = 20;
    let next = commit(&mut journal, next);
    let (_, next_state) = capture(&journal, &next);
    checked(journal.reset_at_frontier(&scope("run1"), d("new-source"), /*writer_epoch*/ 2));
    let mut pending = input("run1");
    pending.operation_id = id("pending");
    pending.source_frontier = d("new-source");
    pending.monotonic_micros = 30;
    let _pending = proposal(&mut journal, pending);
    let queries = [operation(&other), operation(&first), operation(&next)];
    let expected = CellWitnessedHistoryV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        observed_current_head: checked(journal.head.ok_or("head")),
        checkpoints: vec![other_state, first_state, next_state],
    };
    assert_ne!(
        first_anchor.commit_frame_anchor,
        expected.observed_current_head
    );
    checked(journal.file.seek(SeekFrom::Start(9)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        checked(journal.witnessed_operation_history(&queries)),
        expected
    );
    assert_eq!(checked(journal.file.stream_position()), 9);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
    drop(journal);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.witnessed_operation_history(&queries)),
        expected
    );
}

#[test]
fn operation_queries_reject_wrong_scope_semantics_duplicates_and_bounds_without_poisoning() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = commit(&mut journal, input("run1"));
    let _other = commit(&mut journal, input("run2"));
    let query = operation(&first);
    let mut cases = Vec::new();
    let mut changed = query.clone();
    changed.semantic_request_digest = d("wrong-request");
    cases.push(changed);
    let mut changed = query.clone();
    changed.scope = scope("run2");
    cases.push(changed);
    let mut changed = query.clone();
    changed.operation_id = id("missing");
    cases.push(changed);
    for changed in cases {
        assert_eq!(
            journal.witnessed_operation_history(&[changed]),
            Err(CellExecutionError::OperationConflict)
        );
        assert!(journal.healthy);
    }
    let mut unknown = query.clone();
    unknown.scope = scope("unknown");
    assert_eq!(
        journal.witnessed_operation_history(&[unknown]),
        Err(CellExecutionError::ScopeMismatch)
    );
    assert_eq!(
        journal.witnessed_operation_history(&[query.clone(), query.clone()]),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.witnessed_operation_history(&[]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(
        journal.witnessed_operation_history(&vec![query.clone(); 65]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert!(journal.healthy);
    checked(journal.witnessed_operation_history(&[query]));
}

#[test]
fn operation_history_requires_full_suffix_and_independent_current_witness() {
    for corrupt_suffix in [true, false] {
        let fixture = Fixture::new();
        let mut journal = fixture.open();
        let first = commit(&mut journal, input("run1"));
        let _other = commit(&mut journal, input("run2"));
        if corrupt_suffix {
            let mut bytes = journal_bytes(&mut journal);
            let last = bytes.last_mut().expect("committed suffix");
            *last ^= 1;
            checked(journal.file.rewind());
            checked(journal.file.write_all(&bytes));
        } else {
            let current = checked(journal.witness.current());
            let head = current.expect("current anchor");
            checked(journal.witness.compare_and_swap(
                current,
                JournalAnchor {
                    sequence: head.sequence + 1,
                    checkpoint_digest: d("advanced-witness"),
                },
            ));
        }
        let before = (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
        );
        assert!(
            journal
                .witnessed_operation_history(&[operation(&first)])
                .is_err()
        );
        assert!(!journal.healthy);
        assert_eq!(
            (
                journal_bytes(&mut journal),
                checked(journal.witness.current())
            ),
            before
        );
    }
}

#[test]
fn operation_history_after_uncertain_commit_requires_original_recovery() {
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
    let query = operation(&expected);
    assert_eq!(
        journal.witnessed_operation_history(std::slice::from_ref(&query)),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    let recovered = checked(journal.witnessed_operation_history(&[query]));
    assert_eq!(recovered.checkpoints[0].receipt, expected);
    assert_eq!(
        recovered.checkpoints[0].commit_frame_anchor,
        recovered.observed_current_head
    );
}
