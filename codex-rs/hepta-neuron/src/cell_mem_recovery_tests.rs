use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;

#[test]
fn both_pending_kinds_share_reserved_records_and_can_finish_at_exact_capacity() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 4);
    let sparse = proposal(&mut journal, input("run1"));
    let mem = prepared(
        &journal,
        request(&journal, "memory", CellMemActionV1::Write(3)),
    );
    let token = checked(journal.admit_mem(mem));
    assert_eq!(journal.pending_record_reservations(), 2);
    let before = journal_bytes(&mut journal);
    assert_eq!(
        journal.reset_at_frontier(&scope("run2"), d("new-source"), 2),
        Err(CellExecutionError::CapacityExceeded)
    );
    let ready = checked(prepare_cell_step(
        &definition(),
        &journal,
        &Encoder,
        input("run2"),
        10,
    ));
    let admission = checked(crate::cell_inference::admission_for_step(&ready, 11));
    assert_eq!(
        journal.admit_inference(admission),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(journal_bytes(&mut journal), before);
    let mem = checked(run_cell_mem(token, &mut LiteralPort::default()));
    let mem = checked(journal.commit_mem(mem));
    let sparse = checked(commit_cell_step(&mut journal, sparse, 13));
    assert_eq!(
        (
            checked(journal.head.ok_or("head")).sequence,
            journal.pending_record_reservations()
        ),
        (4, 0)
    );
    drop(journal);
    let reopened = mixed(&fixture, 4);
    assert_eq!(checked(reopened.mem_snapshot(&scope("mem"))), mem.after);
    assert_eq!(
        checked(reopened.lookup(
            &sparse.scope,
            &sparse.operation_id,
            sparse.semantic_request_digest
        )),
        Some(sparse)
    );
}

#[test]
fn unknown_sparse_queue_cost_and_mem_commit_share_reservations_after_reopen() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 5);
    let ready = checked(prepare_cell_step(
        &definition(),
        &journal,
        &Encoder,
        input("run1"),
        10,
    ));
    let mut admission = checked(crate::cell_inference::admission_for_step(&ready, 11));
    admission.host_queue_age_micros = None;
    checked(journal.admit_inference(admission));
    let input = request(&journal, "memory", CellMemActionV1::Hold);
    let ready = prepared(&journal, input.clone());
    let _token = checked(journal.admit_mem(ready));
    assert_eq!(
        (
            checked(journal.head.ok_or("head")).sequence,
            journal.pending_record_reservations()
        ),
        (2, 3)
    );
    let bytes = journal_bytes(&mut journal);
    drop(journal);
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            mixed_specs(),
            4
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    let mut reopened = mixed(&fixture, 5);
    assert_eq!(
        (
            journal_bytes(&mut reopened),
            reopened.pending_record_reservations(),
            checked(reopened.pending_mem(&scope("mem")))
        ),
        (bytes, 3, Some(input))
    );
}

#[test]
fn sparse_history_enforces_the_same_exact_mixed_pending_capacity_as_cold_replay() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 7);
    let sparse = proposal(&mut journal, input("run1"));
    let receipt = checked(commit_cell_step(&mut journal, sparse, 13));
    let checkpoint = checked(journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: checkpoint.shared_frame_anchor,
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    let ready = checked(prepare_cell_step(
        &definition(),
        &journal,
        &Encoder,
        input("run2"),
        10,
    ));
    let mut admission = checked(crate::cell_inference::admission_for_step(&ready, 11));
    admission.host_queue_age_micros = None;
    checked(journal.admit_inference(admission));
    let mem = prepared(
        &journal,
        request(&journal, "pending", CellMemActionV1::Hold),
    );
    let _token = checked(journal.admit_mem(mem));
    assert_eq!(
        (
            checked(journal.head.ok_or("head")).sequence,
            journal.pending_record_reservations()
        ),
        (4, 3)
    );
    let history = checked(journal.witnessed_history(std::slice::from_ref(&query)));
    assert_eq!(history.checkpoints[0].receipt, receipt);
    drop(journal);
    let mut reopened = mixed(&fixture, 7);
    assert_eq!(
        checked(reopened.witnessed_history(std::slice::from_ref(&query))),
        history
    );
    let original = journal_bytes(&mut reopened);
    reopened.max_records = 6;
    assert_eq!(
        reopened.witnessed_history(&[query]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(journal_bytes(&mut reopened), original);
}

#[test]
fn complete_mem_commit_with_lost_ack_recovers_original_receipt_without_native_calls() {
    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let witness = FailOnce {
        inner: fixture.witness(),
        fail: Arc::clone(&fail),
    };
    let mut journal = checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        witness,
        mixed_specs(),
        64,
    ));
    let input = request(&journal, "write", CellMemActionV1::Write(17));
    let ready = prepared(&journal, input.clone());
    let token = checked(journal.admit_mem(ready));
    let mut native = LiteralPort::default();
    let proposed = checked(run_cell_mem(token, &mut native));
    let mut after = input.snapshot.clone();
    after.revision += 1;
    after.checkpoint = proposed.checkpoint.clone();
    let expected = CellMemReceiptV1 {
        operation_id: input.operation_id.clone(),
        operation_digest: input.digest(),
        before: input.snapshot.clone(),
        after,
        native_calls: 5,
        dispatch_wall_nanos: proposed.dispatch_wall_nanos,
    };
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.commit_mem(proposed),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.mem_snapshot(&scope("mem")),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    assert_eq!(
        checked(journal.lookup_mem(&scope("mem"), &input.operation_id, input.digest())),
        Some(expected.clone())
    );
    assert_eq!(native.calls, 5);
    drop(journal);
    let reopened = mixed(&fixture, 64);
    assert_eq!(
        (
            checked(reopened.lookup_mem(&scope("mem"), &input.operation_id, input.digest())),
            native.calls
        ),
        (Some(expected), 5)
    );
}

#[test]
fn mem_tail_repair_requires_the_entire_witnessed_history() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, 64);
    let receipt = execute(
        &mut journal,
        "write",
        CellMemActionV1::Write(4),
        &mut LiteralPort::default(),
    );
    let original = journal_bytes(&mut journal);
    drop(journal);
    let mut file = fixture.file("journal");
    checked(file.seek(SeekFrom::End(0)));
    checked(file.write_all(&[0, 0, 0]));
    checked(file.sync_all());
    drop(file);
    let mut reopened = mixed(&fixture, 64);
    assert_eq!(
        (
            journal_bytes(&mut reopened),
            checked(reopened.mem_snapshot(&scope("mem")))
        ),
        (original.clone(), receipt.after)
    );
    drop(reopened);
    let file = fixture.file("journal");
    checked(file.set_len(original.len() as u64 - 1));
    checked(file.sync_all());
    drop(file);
    let truncated = checked(fs::read(fixture.0.join("journal")));
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            mixed_specs(),
            64
        ),
        Err(CellExecutionError::AcknowledgedHistoryMissing)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), truncated);
}

#[test]
fn unknown_record_and_mem_schema_tags_cannot_be_replayed_or_repaired() {
    for payload in [vec![254], b"\x05{\"kind\":\"commit_v2\"}".to_vec()] {
        let fixture = Fixture::new();
        let mut journal = mixed(&fixture, 64);
        checked(journal.persist(payload));
        let original = journal_bytes(&mut journal);
        drop(journal);
        assert!(matches!(
            CellOwnerJournalV1::open_heterogeneous(
                fixture.file("journal"),
                fixture.witness(),
                mixed_specs(),
                64
            ),
            Err(CellExecutionError::JournalCorrupt)
        ));
        assert_eq!(checked(fs::read(fixture.0.join("journal"))), original);
    }
    let fixture = Fixture::new();
    drop(mixed(&fixture, 64));
    let mut unknown = checked(fs::read(fixture.0.join("journal")));
    unknown[7] = b'5';
    checked(fs::write(fixture.0.join("journal"), &unknown));
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            mixed_specs(),
            64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), unknown);
}

#[test]
fn sparse_history_and_reopen_reject_a_witnessed_but_semantically_false_mem_suffix() {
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
        scope: sparse.scope,
        operation_id: sparse.operation_id,
        semantic_request_digest: sparse.semantic_request_digest,
    };
    let input = request(&journal, "write", CellMemActionV1::Write(2));
    let ready = prepared(&journal, input);
    let token = checked(journal.admit_mem(ready));
    let mut mem = checked(run_cell_mem(token, &mut LiteralPort::default()));
    mem.returns[4].output[87] ^= 1;
    let forged = checked(crate::cell_mem_codec::commit(0, &mem));
    checked(journal.persist(forged));
    let original = journal_bytes(&mut journal);
    assert_eq!(
        journal.witnessed_history(&[query]),
        Err(CellExecutionError::StateTransitionRejected)
    );
    drop(journal);
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            mixed_specs(),
            64
        ),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), original);
}
