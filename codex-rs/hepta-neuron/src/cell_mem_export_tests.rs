//! Pure observation tests use the literal ABI fixture, not actual native HIA.
use super::*;
use pretty_assertions::assert_eq;

fn current<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    receipt: &CellMemReceiptV1,
) -> Result<CellMemWitnessedCheckpointV1, CellExecutionError> {
    journal.witnessed_mem_checkpoint(
        &receipt.after.scope,
        &receipt.operation_id,
        receipt.operation_digest,
    )
}

#[derive(Debug, Eq, PartialEq)]
struct OwnerBytes {
    journal: Vec<u8>,
    witness: Vec<u8>,
    memory: CellMemSnapshotV1,
    pending: Option<CellMemStepInputV1>,
    head: Option<JournalAnchor>,
    reservations: usize,
}

fn owner_bytes<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    fixture: &Fixture,
) -> OwnerBytes {
    OwnerBytes {
        journal: journal_bytes(journal),
        witness: checked(fs::read(fixture.0.join("witness"))),
        memory: checked(journal.mem_snapshot(&scope("mem"))),
        pending: checked(journal.pending_mem(&scope("mem"))),
        head: journal.head,
        reservations: journal.pending_record_reservations(),
    }
}

#[test]
fn current_mem_export_is_read_only_and_survives_other_partition_work_and_reopen() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let receipt = execute(
        &mut journal,
        "mem-current",
        CellMemActionV1::Write(0),
        &mut LiteralPort::default(),
    );
    let first = checked(current(&journal, &receipt));
    let sparse = proposal(&mut journal, input("run1"));
    let before = owner_bytes(&mut journal, &fixture);
    let expected = CellMemWitnessedCheckpointV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        shared_frame_anchor: checked(journal.head.ok_or("shared head")),
        partition_snapshot: receipt.after.clone(),
        receipt: receipt.clone(),
    };
    assert_eq!(checked(current(&journal, &receipt)), expected);
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    assert!(expected.shared_frame_anchor.sequence > first.shared_frame_anchor.sequence);
    checked(commit_cell_step(
        &mut journal,
        sparse,
        /*now_micros*/ 13,
    ));
    let expected = checked(current(&journal, &receipt));
    let before = owner_bytes(&mut journal, &fixture);
    drop(journal);
    let mut cold = mixed(&fixture, /*capacity*/ 64);
    assert_eq!(checked(current(&cold, &receipt)), expected);
    assert_eq!(owner_bytes(&mut cold, &fixture), before);
}

#[test]
fn mem_export_rejects_initial_old_pending_and_owner_reset_but_accepts_native_reset() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        journal.witnessed_mem_checkpoint(&scope("mem"), &id("absent"), d("absent")),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let mut native = LiteralPort::default();
    let first = execute(
        &mut journal,
        "first",
        CellMemActionV1::Write(17),
        &mut native,
    );
    let second = execute(
        &mut journal,
        "second",
        CellMemActionV1::Write(-23),
        &mut native,
    );
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        current(&journal, &first),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let ready = prepared(&journal, request(&journal, "reset", CellMemActionV1::Reset));
    let admitted = checked(journal.admit_mem(ready));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        current(&journal, &second),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let proposed = checked(run_cell_mem(admitted, &mut native));
    let reset = checked(journal.commit_mem(proposed));
    let observed = checked(current(&journal, &reset));
    assert_eq!(observed.partition_snapshot, reset.after);
    assert!(
        checked(observed.partition_snapshot.checkpoint.registers())
            .iter()
            .all(|r| !r.present && r.value_q24 == 0)
    );
    checked(journal.reset_mem_at_frontier(&scope("mem"), d("later-source"), /*epoch*/ 2));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        current(&journal, &reset),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
}

#[test]
fn checked_mem_input_is_pure_for_pending_committed_and_old_duplicate_with_new_pending() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let original = request(&journal, "retained", CellMemActionV1::Write(0));
    let ready = prepared(&journal, original.clone());
    let admitted = checked(journal.admit_mem(ready));
    let proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    let material = checked(journal.seal_mem_result(&proposed));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        checked(journal.checked_mem_result_input(&material)),
        original
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let receipt = checked(journal.commit_mem_readback(&material));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        checked(journal.checked_mem_result_input(&material)),
        original
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let ready = prepared(&journal, request(&journal, "next", CellMemActionV1::Hold));
    let _admitted = checked(journal.admit_mem(ready));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        checked(journal.checked_mem_result_input(&material)),
        original
    );
    assert_eq!(checked(journal.commit_mem_readback(&material)), receipt);
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    assert_eq!(
        current(&journal, &receipt),
        Err(CellExecutionError::InferencePending)
    );
}

#[test]
fn checked_mem_input_rejects_wrong_owner_wrong_pending_and_damage_without_writes() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let ready = prepared(
        &journal,
        request(&journal, "original", CellMemActionV1::Write(0)),
    );
    let admitted = checked(journal.admit_mem(ready));
    let mut proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    let material = checked(journal.seal_mem_result(&proposed));
    let before = owner_bytes(&mut journal, &fixture);
    proposed.prepared.input.operation_id = id("other-original");
    let wrong = checked(CellMemResultMaterialV1::seal(
        &journal.header,
        /*index*/ 0,
        &proposed,
    ));
    assert!(journal.checked_mem_result_input(&wrong).is_err());
    let mut damaged = material.as_bytes().to_vec();
    damaged[48] ^= 1;
    assert!(
        CellMemResultMaterialV1::decode(&damaged)
            .and_then(|value| journal.checked_mem_result_input(&value))
            .is_err()
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
    let other_fixture = Fixture::new();
    let mut table = mixed_specs();
    let CellJournalPartitionV2::MemPair(spec) = &mut table[2] else {
        panic!("MEM table");
    };
    spec.definition.library_digest = d("different-original-library");
    let mut other = checked(CellOwnerJournalV1::open_heterogeneous(
        other_fixture.file("journal"),
        other_fixture.witness(),
        table,
        /*max_records*/ 64,
    ));
    let before = owner_bytes(&mut other, &other_fixture);
    assert_eq!(
        other.checked_mem_result_input(&material),
        Err(CellExecutionError::JournalCorrupt)
    );
    assert_eq!(owner_bytes(&mut other, &other_fixture), before);
}

#[test]
fn both_mem_read_boundaries_reject_changed_witness_without_repair() {
    let fixture = Fixture::new();
    let mut journal = mixed(&fixture, /*capacity*/ 64);
    let ready = prepared(
        &journal,
        request(&journal, "original", CellMemActionV1::Write(0)),
    );
    let admitted = checked(journal.admit_mem(ready));
    let proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    let material = checked(journal.seal_mem_result(&proposed));
    let receipt = checked(journal.commit_mem(proposed));
    let head = checked(journal.head.ok_or("head"));
    checked(journal.witness.compare_and_swap(
        Some(head),
        JournalAnchor {
            sequence: head.sequence + 1,
            checkpoint_digest: d("external-witness"),
        },
    ));
    let before = owner_bytes(&mut journal, &fixture);
    assert_eq!(
        current(&journal, &receipt),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.checked_mem_result_input(&material),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(owner_bytes(&mut journal, &fixture), before);
}
