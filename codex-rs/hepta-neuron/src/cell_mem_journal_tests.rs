use super::*;
use crate::cell_mem_tests::LiteralPort;
use crate::cell_mem_tests::mem_definition;
use pretty_assertions::assert_eq;

#[path = "cell_mem_recovery_tests.rs"]
mod recovery;

#[path = "cell_mem_result_tests.rs"]
mod results;

#[path = "cell_mem_export_tests.rs"]
mod exports;

#[path = "cell_sparse_mem_tests.rs"]
mod composite;

fn mixed_specs() -> Vec<CellJournalPartitionV2> {
    let mut partitions: Vec<_> = specs()
        .into_iter()
        .map(CellJournalPartitionV2::Sparse)
        .collect();
    partitions.push(CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
        scope: scope("mem"),
        definition: mem_definition(),
        source_frontier: d("mem-frontier"),
        writer_epoch: 1,
    }));
    partitions
}

fn mixed(fixture: &Fixture, capacity: usize) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        fixture.witness(),
        mixed_specs(),
        capacity,
    ))
}

fn request<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    operation: &str,
    action: CellMemActionV1,
) -> CellMemStepInputV1 {
    let snapshot = checked(journal.mem_snapshot(&scope("mem")));
    CellMemStepInputV1 {
        operation_id: id(operation),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action,
    }
}

fn prepared<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    input: CellMemStepInputV1,
) -> CellMemPreparedV1 {
    match checked(journal.prepare_mem(input)) {
        CellMemStepEntryV1::Ready(prepared) => *prepared,
        CellMemStepEntryV1::Replayed(_) => panic!("expected new MEM operation"),
    }
}

fn execute<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    operation: &str,
    action: CellMemActionV1,
    native: &mut LiteralPort,
) -> CellMemReceiptV1 {
    let input = request(journal, operation, action);
    let prepared = prepared(journal, input);
    let admitted = checked(journal.admit_mem(prepared));
    let proposal = checked(run_cell_mem(admitted, native));
    checked(journal.commit_mem(proposal))
}

#[test]
fn mixed_owner_reopens_both_states_and_validates_sparse_history_across_mem_records() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    let sparse = proposal(&mut journal, input("run1"));
    let sparse = checked(commit_cell_step(&mut journal, sparse, 13));
    let checkpoint = checked(journal.witnessed_checkpoint(
        &sparse.scope,
        &sparse.operation_id,
        sparse.semantic_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: checkpoint.shared_frame_anchor,
        scope: sparse.scope.clone(),
        operation_id: sparse.operation_id.clone(),
        semantic_request_digest: sparse.semantic_request_digest,
    };
    let mut native = LiteralPort::default();
    let mut receipts = Vec::new();
    for (op, action) in [
        ("operation", CellMemActionV1::Hold),
        ("write-zero", CellMemActionV1::Write(0)),
        ("write-negative", CellMemActionV1::Write(-(8 << 24))),
        ("hold", CellMemActionV1::Hold),
        ("reset", CellMemActionV1::Reset),
        ("write-positive", CellMemActionV1::Write(8 << 24)),
    ] {
        let before = checked(journal.head.ok_or("head")).sequence;
        receipts.push(execute(&mut journal, op, action, &mut native));
        assert_eq!(checked(journal.head.ok_or("head")).sequence, before + 2);
    }
    let last_sparse = proposal(&mut journal, input("run2"));
    checked(commit_cell_step(&mut journal, last_sparse, 13));
    let before = (
        checked(journal.snapshot(&scope("run1"))),
        checked(journal.snapshot(&scope("run2"))),
        checked(journal.mem_snapshot(&scope("mem"))),
        journal.head,
        native.calls,
    );
    let history = checked(journal.witnessed_history(std::slice::from_ref(&query)));
    assert_eq!(history.checkpoints[0].receipt, sparse);
    assert_eq!(
        history.observed_current_head,
        checked(journal.head.ok_or("head"))
    );
    drop(journal);
    let mut reopened = mixed(&fixture, 64);
    assert_eq!(
        (
            checked(reopened.snapshot(&scope("run1"))),
            checked(reopened.snapshot(&scope("run2"))),
            checked(reopened.mem_snapshot(&scope("mem"))),
            reopened.head,
            native.calls
        ),
        before
    );
    assert_eq!(checked(reopened.witnessed_history(&[query])), history);
    for receipt in receipts {
        assert_eq!(
            checked(reopened.lookup_mem(
                &scope("mem"),
                &receipt.operation_id,
                receipt.operation_digest
            )),
            Some(receipt)
        );
    }
}

#[test]
fn mixed_version_and_definition_changes_are_rejected_without_rewriting_the_file() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    execute(
        &mut journal,
        "witnessed-memory",
        CellMemActionV1::Hold,
        &mut LiteralPort::default(),
    );
    drop(journal);
    let original = checked(fs::read(fixture.0.join("journal")));
    assert!(matches!(
        CellOwnerJournalV1::open(fixture.file("journal"), fixture.witness(), specs(), 64),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        CellOwnerJournalReadbackV1::open(fixture.file("journal"), fixture.witness(), specs(), 64),
        Err(CellExecutionError::JournalCorrupt)
    ));
    for changed in 0..6 {
        let mut table = mixed_specs();
        match changed {
            0 => table.swap(0, 2),
            1..=5 => {
                let CellJournalPartitionV2::MemPair(p) = &mut table[2] else {
                    panic!("MEM fixture");
                };
                match changed {
                    1 => p.definition.library_digest = d("different-library"),
                    2 => p.definition.generations[0] += 1,
                    3 => p.source_frontier = d("different-frontier"),
                    4 => p.writer_epoch += 1,
                    5 => p.scope.run_id = id("different-run"),
                    _ => unreachable!(),
                }
            }
            _ => unreachable!(),
        }
        assert!(
            matches!(
                CellOwnerJournalV1::open_heterogeneous(
                    fixture.file("journal"),
                    fixture.witness(),
                    table,
                    64
                ),
                Err(CellExecutionError::JournalCorrupt)
            ),
            "case {changed}"
        );
    }
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), original);
    let legacy = Fixture::new();
    drop(legacy.open());
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            legacy.file("journal"),
            legacy.witness(),
            mixed_specs(),
            64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
}

#[test]
fn mixed_table_rejects_cross_kind_duplicate_scope_before_creating_a_header() {
    let fixture = Fixture::new();
    let mut table = mixed_specs();
    let CellJournalPartitionV2::MemPair(mem) = &mut table[2] else {
        panic!("MEM fixture");
    };
    mem.scope = scope("run1");
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            table,
            64
        ),
        Err(CellExecutionError::ScopeMismatch)
    ));
    assert_eq!(
        checked(fs::read(fixture.0.join("journal"))),
        Vec::<u8>::new()
    );
}

#[test]
fn invalid_native_result_keeps_one_durable_pending_intent_and_zero_commits() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    let input = request(&journal, "bad-return", CellMemActionV1::Write(7));
    let before = input.snapshot.clone();
    let ready = prepared(&journal, input.clone());
    let token = checked(journal.admit_mem(ready));
    let admitted_bytes = journal_bytes(&mut journal);
    let admitted_head = journal.head;
    let mut native = LiteralPort {
        corrupt_byte: Some(87),
        ..LiteralPort::default()
    };
    assert!(matches!(
        run_cell_mem(token, &mut native),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert_eq!(
        (
            journal_bytes(&mut journal),
            journal.head,
            checked(journal.mem_snapshot(&scope("mem"))),
            checked(journal.pending_mem(&scope("mem")))
        ),
        (
            admitted_bytes.clone(),
            admitted_head,
            before.clone(),
            Some(input.clone())
        )
    );
    assert!(matches!(
        journal.prepare_mem(input.clone()),
        Err(CellExecutionError::InferencePending)
    ));
    let mut conflict = input.clone();
    conflict.action = CellMemActionV1::Hold;
    assert!(matches!(
        journal.prepare_mem(conflict),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(
        journal.reset_mem_at_frontier(&scope("mem"), d("replacement"), 2),
        Err(CellExecutionError::InferencePending)
    );
    drop(journal);
    let mut reopened = mixed(&fixture, 64);
    assert_eq!(
        (
            journal_bytes(&mut reopened),
            reopened.head,
            checked(reopened.mem_snapshot(&scope("mem"))),
            checked(reopened.pending_mem(&scope("mem"))),
            native.calls
        ),
        (admitted_bytes, admitted_head, before, Some(input), 1)
    );
}

#[test]
fn altered_successor_cannot_commit_and_original_native_proposal_can_still_commit() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    let input = request(&journal, "write", CellMemActionV1::Write(9));
    let ready = prepared(&journal, input.clone());
    let token = checked(journal.admit_mem(ready));
    let good = checked(run_cell_mem(token, &mut LiteralPort::default()));
    let bad = CellMemProposalV1 {
        prepared: CellMemPreparedV1 {
            definition: good.prepared.definition.clone(),
            input: good.prepared.input.clone(),
        },
        returns: good.returns.clone(),
        checkpoint: input.snapshot.checkpoint.clone(),
        dispatch_wall_nanos: good.dispatch_wall_nanos,
    };
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.commit_mem(bad),
        Err(CellExecutionError::StateTransitionRejected)
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
    let expected = checked(journal.commit_mem(good));
    match checked(journal.prepare_mem(input.clone())) {
        CellMemStepEntryV1::Replayed(receipt) => assert_eq!(*receipt, expected),
        CellMemStepEntryV1::Ready(_) => panic!("committed MEM was prepared again"),
    }
    let mut conflicting = input;
    conflicting.action = CellMemActionV1::Write(10);
    assert!(matches!(
        journal.prepare_mem(conflicting),
        Err(CellExecutionError::OperationConflict)
    ));
}

#[test]
fn source_frontier_reset_fences_prepared_work_and_cold_restores_fresh_registers() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    let original = execute(
        &mut journal,
        "write",
        CellMemActionV1::Write(3),
        &mut LiteralPort::default(),
    );
    let input = request(&journal, "stale", CellMemActionV1::Hold);
    let ready = prepared(&journal, input);
    checked(journal.reset_mem_at_frontier(&scope("mem"), d("replacement"), 2));
    let snapshot = checked(journal.mem_snapshot(&scope("mem")));
    assert_eq!(
        snapshot,
        CellMemSnapshotV1 {
            scope: scope("mem"),
            definition_digest: checked(mem_definition().semantic_digest()),
            source_frontier: d("replacement"),
            writer_epoch: 2,
            revision: 2,
            checkpoint: checked(CellMemPairStateV1::initial(&mem_definition())),
        }
    );
    assert!(matches!(
        journal.admit_mem(ready),
        Err(CellExecutionError::CommitConflict)
    ));
    drop(journal);
    let reopened = mixed(&fixture, 64);
    assert_eq!(checked(reopened.mem_snapshot(&scope("mem"))), snapshot);
    assert_eq!(
        checked(reopened.lookup_mem(
            &scope("mem"),
            &original.operation_id,
            original.operation_digest
        )),
        Some(original)
    );
}

#[test]
fn a_later_native_transport_failure_cannot_publish_partial_first_latest_state() {
    for failure_step in [2, 3, 4] {
        let fixture = Fixture::new();
        let mut journal = mixed(&fixture, 64);
        let input = request(&journal, "partial-native", CellMemActionV1::Write(19));
        let before = input.snapshot.clone();
        let ready = prepared(&journal, input.clone());
        let token = checked(journal.admit_mem(ready));
        let bytes = journal_bytes(&mut journal);
        let mut native = LiteralPort {
            fail_at: Some(failure_step),
            ..LiteralPort::default()
        };
        assert!(matches!(
            run_cell_mem(token, &mut native),
            Err(CellExecutionError::OwnerUnavailable)
        ));
        assert_eq!(
            (
                journal_bytes(&mut journal),
                checked(journal.mem_snapshot(&scope("mem"))),
                native.calls
            ),
            (bytes, before.clone(), failure_step)
        );
        drop(journal);
        let reopened = mixed(&fixture, 64);
        assert_eq!(
            (
                checked(reopened.mem_snapshot(&scope("mem"))),
                checked(reopened.pending_mem(&scope("mem")))
            ),
            (before, Some(input))
        );
    }
}
