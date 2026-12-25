//! Two independently owned journals. The fixture provider exercises the MEM
//! wire contract. No production model, HIA loader or external effect is used.

use super::*;
use crate::cell_mem_tests::LiteralPort;
use crate::cell_mem_tests::mem_definition;
use pretty_assertions::assert_eq;

fn memory(fixture: &Fixture) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("mixed"),
        fixture.witness(),
        vec![CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
            scope: scope("mem"),
            definition: mem_definition(),
            source_frontier: d("mem-frontier"),
            writer_epoch: 1,
        })],
        /*max_records*/ 64,
    ))
}

#[test]
fn retained_mem_result_drives_a_cold_temporal_step_once() {
    let mem_dir = Fixture::new();
    let trace_dir = Fixture::new();
    let mut mem = memory(&mem_dir);
    let mut native = LiteralPort::default();
    let operation = CellMemStepInputV1 {
        operation_id: id("measured-input"),
        snapshot: checked(mem.mem_snapshot(&scope("mem"))),
        macro_sequence: 1,
        action: CellMemActionV1::Write(6 << 24),
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(mem.prepare_mem(operation.clone())) else {
        panic!("new MEM operation was replayed");
    };
    let token = checked(mem.admit_mem(*prepared));
    let proposal = checked(run_cell_mem(token, &mut native));
    let material = checked(mem.seal_mem_result(&proposal));
    drop(mem);

    let mut mem = memory(&mem_dir);
    assert_eq!(
        checked(mem.pending_mem(&operation.snapshot.scope)),
        Some(operation.clone())
    );
    let receipt = checked(mem.commit_mem_readback(&material));
    let anchor = mem.head;
    drop(mem);
    let mut mem = memory(&mem_dir);
    assert_eq!(checked(mem.commit_mem_readback(&material)), receipt);
    assert_eq!(mem.head, anchor);
    let read = checked(mem.witnessed_mem_checkpoint(
        &operation.snapshot.scope,
        &operation.operation_id,
        receipt.operation_digest,
    ));
    let latest = checked(read.partition_snapshot.checkpoint.registers())[1];
    assert!(latest.present);
    assert_eq!(latest.value_q24, 6 << 24);
    let code = checked(u8::try_from(latest.value_q24 >> 24));

    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    drop(committed_trace(&trace_dir, &encoder, &mut model));
    let mut journal = open(&trace_dir);
    let next = request("read-mem", /*time*/ 20, code);
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        &journal,
        &encoder,
        next.clone(),
        /*now_micros*/ 20,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut model,
        /*now_micros*/ 21,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 22));
    let ack = checked(commit_cell_step(
        &mut journal,
        proposed,
        /*now_micros*/ 23,
    ));
    drop(journal);
    let cold = open(&trace_dir);
    let state = checked(
        checked(cold.snapshot(&next.scope))
            .checkpoint
            .ok_or("missing trace"),
    );
    assert_eq!(state.trace_q24(), &[5 * Q, 2 * Q]);
    let CellStepEntryV1::Replayed(confirmed) = checked(enter_cell_step(
        &temporal_definition(),
        &cold,
        &encoder,
        next,
        /*now_micros*/ 24,
    )) else {
        panic!("committed transfer requested another dispatch");
    };
    assert_eq!(*confirmed, ack);
    assert_eq!(ack.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((model.calls, encoder.0.get(), native.calls), (2, 2, 5));
}

#[test]
fn temporal_append_rechecks_the_checkpoint_before_advancing_the_witness() {
    let fixture = Fixture::new();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut journal = committed_trace(&fixture, &encoder, &mut model);
    let next = request("recheck-trace", /*time*/ 20, /*observation*/ 3);
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        &journal,
        &encoder,
        next.clone(),
        /*now_micros*/ 20,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut model,
        /*now_micros*/ 21,
    ));
    let mut proposal = checked(decide_cell(inferred, /*now_micros*/ 22));
    let before = checked(journal.snapshot(&next.scope));
    let witness = checked(journal.witness.current());
    let bytes = checked(std::fs::read(fixture.0.join("temporal-journal")));
    // The original tick still agrees with the receipt. The state must be
    // recomputed and compared even when that cheaper consistency check passes.
    proposal.checkpoint = checked(before.checkpoint.clone().ok_or("previous state"));
    assert_eq!(
        commit_cell_step(&mut journal, proposal, /*now_micros*/ 23),
        Err(CellExecutionError::InvalidInput),
    );
    assert_eq!(checked(journal.witness.current()), witness);
    assert_eq!(
        checked(std::fs::read(fixture.0.join("temporal-journal"))),
        bytes
    );
    drop(journal);
    let recovered = open(&fixture);
    assert_eq!(checked(recovered.snapshot(&next.scope)), before);
    assert!(checked(recovered.pending_inference(&next.scope)).is_some());
}
