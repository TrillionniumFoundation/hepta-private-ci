use super::*;
use pretty_assertions::assert_eq;

fn commit<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros + 3;
    let proposed = proposal(journal, input);
    checked(commit_cell_step(journal, proposed, now))
}

fn capture<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    receipt: &CellDecisionReceiptV1,
) -> (CellHistoricalCheckpointQueryV1, CellHistoricalCheckpointV1) {
    let current = checked(journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    (
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: current.shared_frame_anchor,
            scope: receipt.scope.clone(),
            operation_id: receipt.operation_id.clone(),
            semantic_request_digest: receipt.semantic_request_digest,
        },
        CellHistoricalCheckpointV1 {
            commit_frame_anchor: current.shared_frame_anchor,
            partition_snapshot: current.partition_snapshot,
            receipt: current.receipt,
        },
    )
}

#[test]
fn historical_batch_preserves_exact_states_across_partitions_reset_pending_and_reopen() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = commit(&mut journal, input("run1"));
    let (first_query, first_state) = capture(&journal, &first);
    let other = commit(&mut journal, input("run2"));
    let (other_query, other_state) = capture(&journal, &other);
    let mut next = input("run1");
    next.operation_id = id("next");
    next.monotonic_micros = 20;
    let next = commit(&mut journal, next);
    let (next_query, next_state) = capture(&journal, &next);
    checked(journal.reset_at_frontier(
        &scope("run1"),
        d("replacement-source"),
        /*writer_epoch*/ 2,
    ));
    let mut pending_input = input("run1");
    pending_input.operation_id = id("after-reset");
    pending_input.source_frontier = d("replacement-source");
    pending_input.monotonic_micros = 30;
    let pending = proposal(&mut journal, pending_input);
    assert_eq!(
        journal.witnessed_checkpoint(
            &first.scope,
            &first.operation_id,
            first.semantic_request_digest
        ),
        Err(CellExecutionError::InferencePending)
    );
    let queries = [other_query, first_query, next_query];
    let expected = CellWitnessedHistoryV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        observed_current_head: checked(journal.head.ok_or("current head")),
        checkpoints: vec![other_state, first_state.clone(), next_state],
    };
    checked(journal.file.seek(SeekFrom::Start(7)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
        checked(journal.pending_inference(&scope("run1"))),
        checked(journal.file.stream_position()),
    );
    let actual = checked(journal.witnessed_history(&queries));
    assert_eq!(actual, expected);
    assert_eq!(
        actual.checkpoints[1].activation_q24(),
        first_state.activation_q24()
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.snapshot(&scope("run1"))),
            checked(journal.pending_inference(&scope("run1"))),
            checked(journal.file.stream_position()),
        ),
        before
    );
    drop(journal);
    let mut reopened = fixture.open();
    assert_eq!(checked(reopened.witnessed_history(&queries)), expected);
    let committed = checked(commit_cell_step(
        &mut reopened,
        pending,
        /*now_micros*/ 101,
    ));
    assert!(committed.deadline_exceeded);
    assert_eq!(committed.selected_candidate, id("abstain"));
    let (query, state) = capture(&reopened, &committed);
    assert_eq!(
        checked(reopened.witnessed_history(&[query])).checkpoints,
        vec![state]
    );
}

#[test]
fn invalid_history_queries_do_not_poison_or_replace_exact_commit_identity() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = commit(&mut journal, input("run1"));
    let (query, _) = capture(&journal, &first);
    let other = commit(&mut journal, input("run2"));
    let (other_query, _) = capture(&journal, &other);
    checked(journal.reset_at_frontier(&scope("run1"), d("frontier"), /*writer_epoch*/ 2));
    let reset_anchor = checked(journal.head.ok_or("reset head"));
    let mut pending_input = input("run1");
    pending_input.operation_id = id("new-operation");
    pending_input.monotonic_micros = 20;
    let pending = proposal(&mut journal, pending_input);
    let pending_anchor = checked(journal.head.ok_or("pending head"));
    let mut cases = Vec::new();
    let mut changed = query.clone();
    changed.commit_frame_anchor.checkpoint_digest = d("wrong-anchor");
    cases.push((changed, CellExecutionError::OperationConflict));
    let mut changed = query.clone();
    changed.semantic_request_digest = d("wrong-request");
    cases.push((changed, CellExecutionError::OperationConflict));
    let mut changed = query.clone();
    changed.operation_id = id("absent-operation");
    cases.push((changed, CellExecutionError::OperationConflict));
    let mut changed = query.clone();
    changed.scope = scope("run2");
    cases.push((changed, CellExecutionError::CommitConflict));
    let mut changed = query.clone();
    changed.scope = scope("unknown-run");
    cases.push((changed, CellExecutionError::ScopeMismatch));
    let mut changed = query.clone();
    changed.commit_frame_anchor = other_query.commit_frame_anchor;
    cases.push((changed, CellExecutionError::OperationConflict));
    let mut changed = query.clone();
    changed.commit_frame_anchor = reset_anchor;
    cases.push((changed, CellExecutionError::OperationConflict));
    cases.push((
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: pending_anchor,
            scope: pending.receipt().scope.clone(),
            operation_id: pending.receipt().operation_id.clone(),
            semantic_request_digest: pending.receipt().semantic_request_digest,
        },
        CellExecutionError::CommitConflict,
    ));
    checked(journal.file.seek(SeekFrom::Start(9)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    for (changed, expected) in cases {
        assert_eq!(journal.witnessed_history(&[changed]), Err(expected));
        assert!(journal.healthy);
        assert_eq!(checked(journal.file.stream_position()), 9);
    }
    assert_eq!(
        journal.witnessed_history(&[query.clone(), query.clone()]),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.witnessed_history(&[]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(
        journal.witnessed_history(&vec![query.clone(); 65]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
    checked(journal.witnessed_history(&[query]));
    checked(commit_cell_step(
        &mut journal,
        pending,
        /*now_micros*/ 23,
    ));
}

#[test]
fn corrupt_or_incomplete_suffix_is_never_repaired_and_fences_later_append() {
    for corrupt_complete_frame in [true, false] {
        let fixture = Fixture::new();
        let mut journal = fixture.open();
        let first = commit(&mut journal, input("run1"));
        let (query, _) = capture(&journal, &first);
        let mut next = input("run1");
        next.operation_id = id("pending-after-target");
        next.monotonic_micros = 20;
        let pending = proposal(&mut journal, next);
        let mut bytes = journal_bytes(&mut journal);
        let expected_error = if corrupt_complete_frame {
            let mut offset = HEADER_BYTES;
            let mut head = None;
            while offset < bytes.len() {
                let size =
                    u32::from_be_bytes(checked(bytes[offset..offset + 4].try_into())) as usize;
                let end = offset + 4 + size + 32;
                if end == bytes.len() {
                    // A complete, correctly hash-chained suffix still has to pass
                    // the original semantic codec, even after the target was found.
                    bytes[offset + 4] = u8::MAX;
                }
                let anchor = checked(next_anchor(
                    &journal.header,
                    head,
                    &bytes[offset + 4..end - 32],
                ));
                bytes[end - 32..end].copy_from_slice(anchor.checkpoint_digest.as_array());
                head = Some(anchor);
                offset = end;
            }
            CellExecutionError::JournalCorrupt
        } else {
            bytes.push(0);
            CellExecutionError::CommitUncertain
        };
        checked(journal.file.rewind());
        checked(journal.file.write_all(&bytes));
        checked(journal.file.seek(SeekFrom::Start(11)));
        let witness = checked(journal.witness.current());
        assert_eq!(journal.witnessed_history(&[query]), Err(expected_error));
        assert!(!journal.healthy);
        assert_eq!(checked(journal.file.stream_position()), 11);
        assert_eq!(
            commit_cell_step(&mut journal, pending, /*now_micros*/ 23),
            Err(CellExecutionError::CommitUncertain)
        );
        assert_eq!(
            (
                journal_bytes(&mut journal),
                checked(journal.witness.current())
            ),
            (bytes, witness)
        );
    }
}

#[test]
fn changed_independent_witness_rejects_history_without_advancing_or_repairing_it() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let first = commit(&mut journal, input("run1"));
    let (query, _) = capture(&journal, &first);
    let actual = checked(journal.witness.current());
    let advanced = JournalAnchor {
        sequence: query.commit_frame_anchor.sequence + 1,
        checkpoint_digest: d("independent-owner-advanced"),
    };
    // The independent store actually persists the other observed head before
    // this query. The history API must neither overwrite it nor treat it as ours.
    checked(journal.witness.compare_and_swap(actual, advanced));
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.witnessed_history(&[query]),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(!journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        (bytes, Some(advanced))
    );
}

struct ReadUnavailable<W> {
    inner: W,
    fail_read: bool,
    compare_and_swaps: usize,
}

impl<W: AnchorWitnessStore> AnchorWitnessStore for ReadUnavailable<W> {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        if self.fail_read {
            Err(WitnessStoreError::Unavailable)
        } else {
            self.inner.current()
        }
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.compare_and_swaps += 1;
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn unavailable_final_witness_fences_without_a_recovery_cas() {
    let fixture = Fixture::new();
    let witness = ReadUnavailable {
        inner: fixture.witness(),
        fail_read: false,
        compare_and_swaps: 0,
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        specs(),
        /*max_records*/ 64,
    ));
    let first = commit(&mut journal, input("run1"));
    let (query, _) = capture(&journal, &first);
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.inner.current()),
        journal.witness.compare_and_swaps,
    );
    journal.witness.fail_read = true;
    assert_eq!(
        journal.witnessed_history(&[query]),
        Err(CellExecutionError::OwnerUnavailable)
    );
    assert!(!journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.inner.current()),
            journal.witness.compare_and_swaps,
        ),
        before
    );
}

#[path = "cell_journal_history_capacity_tests.rs"]
mod capacity;

#[path = "cell_journal_eligibility_tests.rs"]
mod eligibility;

#[path = "cell_journal_operation_history_tests.rs"]
mod operation_history;
