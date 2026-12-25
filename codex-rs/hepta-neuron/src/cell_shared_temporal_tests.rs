//! CJ06 end-to-end journal tests. The model and MEM native returns are fixtures.
use super::*;
use crate::cell_mem_tests::LiteralPort;
use crate::cell_mem_tests::mem_definition;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn trace_spec() -> CellJournalPartitionV1<TemporalTraceConfigV1> {
    CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: temporal_definition(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn mem_spec() -> CellMemJournalPartitionV1 {
    let mut definition = mem_definition();
    definition.cell_id = id("memory");
    let mut scope = scope("run1");
    scope.cell_id = definition.cell_id.clone();
    CellMemJournalPartitionV1 {
        scope,
        definition,
        source_frontier: d("mem-frontier"),
        writer_epoch: 1,
    }
}

fn reopen(fixture: &Fixture, capacity: usize) -> Result<Journal, CellExecutionError> {
    Journal::open_temporal_memory(
        fixture.file("pair"),
        fixture.witness(),
        trace_spec(),
        mem_spec(),
        capacity,
    )
}

fn trace_step(
    owner: &mut Journal,
    encoder: &TraceEncoder,
    model: &mut RecordedModel,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let time = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        owner,
        encoder,
        input,
        time,
    ));
    let inferred = checked(infer_cell(prepared, owner, model, time + 1));
    let proposal = checked(decide_cell(inferred, time + 2));
    checked(commit_cell_step(owner, proposal, time + 3))
}

fn mem_step(
    owner: &mut Journal,
    port: &mut LiteralPort,
) -> (CellMemStepInputV1, CellMemResultMaterialV1) {
    let input = CellMemStepInputV1 {
        operation_id: id("store-first"),
        snapshot: checked(owner.mem_snapshot(&mem_spec().scope)),
        macro_sequence: 1,
        action: CellMemActionV1::Write(6 << 24),
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(owner.prepare_mem(input.clone())) else {
        panic!("new MEM step unexpectedly replayed");
    };
    let token = checked(owner.admit_mem(*prepared));
    let proposal = checked(run_cell_mem(token, port));
    (input, checked(owner.seal_mem_result(&proposal)))
}

fn pair(
    owner: &Journal,
    trace: &CellDecisionReceiptV1,
    mem: &CellMemStepInputV1,
) -> Result<CellTemporalMemObservationV1, CellExecutionError> {
    owner.witnessed_temporal_mem_pair(
        checked(owner.head.ok_or("missing head")),
        &trace.operation_id,
        trace.semantic_request_digest,
        &mem.operation_id,
        mem.digest(),
    )
}

#[test]
fn cold_pair_reuses_retained_material_and_drives_the_next_trace_once() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    let mut native = LiteralPort::default();
    let mut model = RecordedModel::default();
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let first = trace_step(
        &mut owner,
        &encoder,
        &mut model,
        request("first", /*time*/ 10, /*observation*/ 4),
    );
    let (input, material) = mem_step(&mut owner, &mut native);
    assert_eq!(&material.as_bytes()[..16], b"HPTAMR02HPTACJ06");
    let bytes = material.as_bytes().to_vec();
    drop(material);
    drop(owner);

    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    assert_eq!(
        checked(owner.pending_mem(&input.snapshot.scope)),
        Some(input.clone())
    );
    assert_eq!(
        pair(&owner, &first, &input),
        Err(CellExecutionError::InferencePending)
    );
    let retained = checked(CellMemResultMaterialV1::decode(&bytes));
    assert_eq!(checked(owner.checked_mem_result_input(&retained)), input);
    let receipt = checked(owner.commit_mem_readback(&retained));
    let seen = checked(pair(&owner, &first, &input));
    assert_eq!(
        seen.trace.shared_frame_anchor,
        seen.memory.shared_frame_anchor
    );
    let anchor = owner.head;
    drop(owner);

    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    assert_eq!(checked(owner.commit_mem_readback(&retained)), receipt);
    assert_eq!(owner.head, anchor);
    checked(owner.require_temporal_mem_current(&seen));
    let mut changed = seen.clone();
    changed.memory.partition_snapshot.revision += 1;
    assert_eq!(
        owner.require_temporal_mem_current(&changed),
        Err(CellExecutionError::CommitConflict)
    );
    let mut wrong = input.clone();
    wrong.action = CellMemActionV1::Hold;
    assert_eq!(
        pair(&owner, &first, &wrong),
        Err(CellExecutionError::OperationConflict)
    );
    let value = checked(seen.memory.partition_snapshot.checkpoint.registers())[1];
    assert!(value.present);
    let sample = checked(u8::try_from(value.value_q24 >> 24));
    let next = request("from-memory", /*time*/ 20, sample);
    let second = trace_step(&mut owner, &encoder, &mut model, next.clone());
    assert_eq!(
        owner.require_temporal_mem_current(&seen),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(
        pair(&owner, &first, &input),
        Err(CellExecutionError::CommitConflict)
    );
    drop(owner);
    let owner = checked(reopen(&fixture, /*capacity*/ 64));
    let final_pair = checked(pair(&owner, &second, &input));
    let state = checked(
        final_pair
            .trace
            .partition_snapshot
            .checkpoint
            .ok_or("missing trace"),
    );
    assert_eq!(state.trace_q24(), &[5 * Q, 2 * Q]);
    let CellStepEntryV1::Replayed(confirmed) = checked(enter_cell_step(
        &temporal_definition(),
        &owner,
        &encoder,
        next,
        /*now_micros*/ 24,
    )) else {
        panic!("completed trace dispatched twice");
    };
    assert_eq!(*confirmed, second);
    assert_eq!(second.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((model.calls, encoder.0.get(), native.calls), (2, 2, 5));
}

#[test]
fn cross_scope_and_invalid_capacity_refuse_before_initializing_the_file() {
    let fixture = Fixture::new();
    for change in 0..6 {
        let mut trace = trace_spec();
        let mut mem = mem_spec();
        match change {
            0 => mem.scope.agent_id = id("another"),
            1 => mem.scope.run_id = id("another"),
            2 => mem.scope.principal_digest = d("another"),
            3 => {
                mem.scope.principal_digest = Digest32::ZERO;
                trace.scope.principal_digest = Digest32::ZERO;
            }
            4 => {
                mem.scope.cell_id = trace.scope.cell_id.clone();
                mem.definition.cell_id = trace.scope.cell_id.clone();
            }
            _ => mem.writer_epoch = 0,
        }
        assert!(matches!(
            Journal::open_temporal_memory(
                fixture.file("pair"),
                fixture.witness(),
                trace,
                mem,
                /*max_records*/ 64
            ),
            Err(CellExecutionError::ScopeMismatch)
        ));
    }
    for limit in [0, 65_537] {
        assert!(matches!(
            reopen(&fixture, limit),
            Err(CellExecutionError::CapacityExceeded)
        ));
    }
    assert_eq!(checked(fixture.file("pair").metadata()).len(), 0);
}

#[test]
fn shared_pending_reservation_survives_cold_recovery_and_blocks_a_new_step() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 2));
    let (_, retained) = mem_step(&mut owner, &mut LiteralPort::default());
    let head = owner.head;
    drop(owner);
    assert!(matches!(
        reopen(&fixture, /*capacity*/ 1),
        Err(CellExecutionError::CapacityExceeded)
    ));
    let mut owner = checked(reopen(&fixture, /*capacity*/ 2));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let prepared = checked(prepare_cell_step(
        &temporal_definition(),
        &owner,
        &encoder,
        request("blocked", /*time*/ 10, /*observation*/ 4),
        /*now_micros*/ 10,
    ));
    assert!(matches!(
        infer_cell(prepared, &mut owner, &mut model, /*now_micros*/ 11),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(model.calls, 0);
    assert_eq!(owner.head, head);
    checked(owner.commit_mem_readback(&retained));
    drop(owner);
    let owner = checked(reopen(&fixture, /*capacity*/ 2));
    assert_eq!(checked(owner.pending_mem(&mem_spec().scope)), None);
}

#[test]
fn profile_and_table_changes_never_reinterpret_old_bytes() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    let (_, retained) = mem_step(&mut owner, &mut LiteralPort::default());
    let head = owner.head;
    drop(owner);
    let bytes = checked(std::fs::read(fixture.0.join("pair")));
    assert_eq!(&bytes[..8], b"HPTACJ06");
    assert!(matches!(
        Journal::open(
            fixture.file("pair"),
            fixture.witness(),
            vec![trace_spec()],
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("pair"),
            fixture.witness(),
            vec![CellJournalPartitionV2::MemPair(mem_spec())],
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    for change in 0..6 {
        let mut trace = trace_spec();
        let mut mem = mem_spec();
        match change {
            0 => trace.definition.bundle_digest = d("new-bundle"),
            1 => trace.source_frontier = d("new-source"),
            2 => trace.writer_epoch += 1,
            3 => mem.definition.library_digest = d("new-lib"),
            4 => mem.source_frontier = d("new-source"),
            _ => mem.writer_epoch += 1,
        }
        assert!(matches!(
            Journal::open_temporal_memory(
                fixture.file("pair"),
                fixture.witness(),
                trace,
                mem,
                /*max_records*/ 64
            ),
            Err(CellExecutionError::JournalCorrupt)
        ));
    }
    assert_eq!(checked(std::fs::read(fixture.0.join("pair"))), bytes);
    assert_eq!(checked(fixture.witness().current()), head);
    let alternate = Fixture::new();
    let mut other = checked(CellOwnerJournalV1::open_heterogeneous(
        alternate.file("pair"),
        alternate.witness(),
        vec![CellJournalPartitionV2::MemPair(mem_spec())],
        /*max_records*/ 64,
    ));
    assert_eq!(
        other.commit_mem_readback(&retained),
        Err(CellExecutionError::JournalCorrupt)
    );
    drop(other);
    assert!(matches!(
        reopen(&alternate, /*capacity*/ 64),
        Err(CellExecutionError::JournalCorrupt)
    ));
    let mut wrong = retained.as_bytes().to_vec();
    wrong[..8].copy_from_slice(b"HPTAMR01");
    let n = wrong.len() - 32;
    let checksum = Digest32::of_bytes(&wrong[..n]);
    wrong[n..].copy_from_slice(checksum.as_array());
    assert_eq!(
        CellMemResultMaterialV1::decode(&wrong),
        Err(CellExecutionError::JournalCorrupt)
    );
}

#[test]
fn both_pending_survive_and_can_complete_in_either_order_without_dispatch() {
    for mem_first in [true, false] {
        let fixture = Fixture::new();
        let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
        let encoder = TraceEncoder(Cell::new(/*value*/ 0));
        let mut model = RecordedModel::default();
        let mut native = LiteralPort::default();
        let request = request("pending-trace", /*time*/ 10, /*observation*/ 4);
        let prepared = checked(prepare_cell_step(
            &temporal_definition(),
            &owner,
            &encoder,
            request.clone(),
            /*now_micros*/ 10,
        ));
        drop(checked(infer_cell(
            prepared, &mut owner, &mut model, /*now_micros*/ 11,
        )));
        let (mem, result) = mem_step(&mut owner, &mut native);
        drop(owner);

        let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
        assert!(checked(owner.pending_inference(&request.scope)).is_some());
        assert_eq!(
            checked(owner.pending_mem(&mem.snapshot.scope)),
            Some(mem.clone())
        );
        if mem_first {
            checked(owner.commit_mem_readback(&result));
            drop(owner);
            owner = checked(reopen(&fixture, /*capacity*/ 64));
        }
        let inferred = checked(recover_cell_inference(
            &temporal_definition(),
            &owner,
            &encoder,
            request,
            &mut model,
            /*now_micros*/ 12,
        ));
        let proposal = checked(decide_cell(inferred, /*now_micros*/ 13));
        let receipt = checked(commit_cell_step(
            &mut owner, proposal, /*now_micros*/ 14,
        ));
        if !mem_first {
            assert_eq!(
                pair(&owner, &receipt, &mem),
                Err(CellExecutionError::InferencePending)
            );
            drop(owner);
            owner = checked(reopen(&fixture, /*capacity*/ 64));
            checked(owner.commit_mem_readback(&result));
        }
        let current = checked(pair(&owner, &receipt, &mem));
        drop(owner);
        let owner = checked(reopen(&fixture, /*capacity*/ 64));
        checked(owner.require_temporal_mem_current(&current));
        assert_eq!((model.calls, model.reads, native.calls), (1, 1, 5));
    }
}

#[test]
fn each_mem_commit_prefix_recovers_only_at_a_witnessed_boundary() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    let encoder = TraceEncoder(Cell::new(/*value*/ 0));
    let first = trace_step(
        &mut owner,
        &encoder,
        &mut RecordedModel::default(),
        request("first", /*time*/ 10, /*observation*/ 4),
    );
    let (input, retained) = mem_step(&mut owner, &mut LiteralPort::default());
    let prior = owner.head;
    let start = checked(usize::try_from(owner.length));
    let witness = checked(std::fs::read(fixture.0.join("witness")));
    checked(owner.commit_mem_readback(&retained));
    let committed = checked(pair(&owner, &first, &input));
    drop(owner);
    let complete = checked(std::fs::read(fixture.0.join("pair")));
    let final_witness = checked(std::fs::read(fixture.0.join("witness")));
    assert!(start < complete.len());
    for end in start..complete.len() {
        let trial = Fixture::new();
        let path = trial.0.join("pair");
        checked(std::fs::write(&path, &complete[..end]));
        checked(std::fs::write(trial.0.join("witness"), &final_witness));
        assert!(matches!(
            reopen(&trial, /*capacity*/ 64),
            Err(CellExecutionError::AcknowledgedHistoryMissing)
        ));
        assert_eq!(checked(std::fs::read(&path)), &complete[..end]);
        checked(std::fs::write(trial.0.join("witness"), &witness));
        let mut owner = checked(reopen(&trial, /*capacity*/ 64));
        assert_eq!(owner.head, prior);
        assert_eq!(checked(std::fs::read(&path)), &complete[..start]);
        assert_eq!(
            checked(owner.pending_mem(&input.snapshot.scope)),
            Some(input.clone())
        );
        checked(owner.commit_mem_readback(&retained));
        checked(owner.require_temporal_mem_current(&committed));
        assert_eq!(checked(std::fs::read(&path)), complete);
    }
    // The complete original frame with a lost acknowledgment must be retained.
    checked(std::fs::write(fixture.0.join("witness"), &witness));
    let owner = checked(reopen(&fixture, /*capacity*/ 64));
    checked(owner.require_temporal_mem_current(&committed));
}

#[cfg(unix)]
#[path = "cell_paired_native_tests.rs"]
mod native;

#[path = "cell_mem_trace_link_tests.rs"]
mod binding;
