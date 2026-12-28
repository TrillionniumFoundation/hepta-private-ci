//! Explicit producer fixtures for two current states in one original CJ04 owner.
use pretty_assertions::assert_eq;

use super::*;
use std::fs::OpenOptions;

pub(super) const READ_DEADLINE: u64 = 9_000_000;

pub(super) struct Source {
    pub sparse: CellJournalPartitionV1,
    pub mem: CellMemJournalPartitionV1,
    pub objective: Digest32,
}

pub(super) fn source(value: &Fixture, library: Digest32) -> Source {
    let definition = cell::support::definition(value);
    let sparse_scope = CellScopeV1 {
        agent_id: id("agent.product"),
        cell_id: definition.cell_id.clone(),
        run_id: value.request.run_id.clone(),
        principal_digest: value.inputs.objective_profile.principal_scope_digest,
    };
    let mem_definition = CellMemDefinitionV1 {
        cell_id: id("cell.composite.mem"),
        library_digest: library,
        generations: [7, 9],
    };
    let mem_scope = CellScopeV1 {
        cell_id: mem_definition.cell_id.clone(),
        ..sparse_scope.clone()
    };
    Source {
        sparse: CellJournalPartitionV1 {
            scope: sparse_scope,
            definition,
            source_frontier: digest("composite-sparse-source"),
            writer_epoch: 1,
        },
        mem: CellMemJournalPartitionV1 {
            scope: mem_scope,
            definition: mem_definition,
            source_frontier: digest("composite-mem-source"),
            writer_epoch: 1,
        },
        objective: value.request.snapshot.objective_digest(),
    }
}

pub(super) fn open_owner(
    path: &Path,
    source: &Source,
) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    open_with_witness(path, source, |witness| witness)
}

pub(super) fn open_with_witness<W: AnchorWitnessStore>(
    path: &Path,
    source: &Source,
    wrap: impl FnOnce(FileAnchorWitnessStore) -> W,
) -> CellOwnerJournalV1<W> {
    let open = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path.join(name))
            .expect("original mixed-owner file")
    };
    let witness = FileAnchorWitnessStore::open(
        open("shared.witness"),
        JournalScope {
            scope_digest: digest("composite-fixture-owner"),
            objective_digest: source.objective,
        },
        generation(/*value*/ 1),
        /*max_records*/ 64,
    )
    .expect("original independent witness");
    CellOwnerJournalV1::open_heterogeneous(
        open("shared.journal"),
        wrap(witness),
        vec![
            CellJournalPartitionV2::Sparse(source.sparse.clone()),
            CellJournalPartitionV2::MemPair(source.mem.clone()),
        ],
        /*max_records*/ 64,
    )
    .expect("original mixed owner")
}

pub(super) fn canonical_input(value: &Fixture) -> CanonicalPortInputV1 {
    let mut input = cell::support::neural_input(value);
    input.budget_micros = value.request.budget.neural_micros;
    input
}

pub(super) fn read_use(
    value: &Fixture,
    query: CellSparseMemReadSetQueryV1,
) -> crate::AgentdSparseMemReadUseV1 {
    crate::AgentdSparseMemReadUseV1::new(
        &canonical_input(value),
        &value.inputs.intuition_request,
        query,
        digest("composite-read-clock"),
        READ_DEADLINE,
    )
    .expect("original read-use formed before consumption")
}

pub(super) fn fixed_clock() -> crate::AgentdSparseMemClockSampleV1 {
    crate::AgentdSparseMemClockSampleV1 {
        epoch: digest("composite-read-clock"),
        micros: 100,
    }
}

pub(super) fn query(
    sparse: &CellWitnessedCheckpointV1,
    mem: &CellMemWitnessedCheckpointV1,
) -> CellSparseMemReadSetQueryV1 {
    assert_eq!(sparse.journal_header_digest, mem.journal_header_digest);
    assert_eq!(sparse.shared_frame_anchor, mem.shared_frame_anchor);
    let s = &sparse.partition_snapshot;
    let m = &mem.partition_snapshot;
    CellSparseMemReadSetQueryV1 {
        journal_header_digest: sparse.journal_header_digest,
        shared_frame_anchor: sparse.shared_frame_anchor,
        sparse: CellSparseCurrentCommitKeyV1 {
            scope: s.scope.clone(),
            definition_digest: s.definition_digest,
            source_frontier: s.source_frontier,
            writer_epoch: s.writer_epoch,
            revision: s.revision,
            checkpoint_digest: s.checkpoint.as_ref().expect("committed Sparse").digest(),
            operation_id: sparse.receipt.operation_id.clone(),
            semantic_request_digest: sparse.receipt.semantic_request_digest,
        },
        mem: CellMemCurrentCommitKeyV1 {
            scope: m.scope.clone(),
            definition_digest: m.definition_digest,
            source_frontier: m.source_frontier,
            writer_epoch: m.writer_epoch,
            revision: m.revision,
            checkpoint_digest: m.checkpoint.digest(),
            operation_id: mem.receipt.operation_id.clone(),
            request_digest: mem.receipt.operation_digest,
        },
    }
}

/// One Sparse fixture dispatch and one real-or-literal MEM empty WRITE (5 micro
/// calls). Original Sparse observation differs across the Sparse causal pair.
pub(super) fn produce(
    path: &Path,
    value: &Fixture,
    observation: u8,
    mem_value: i32,
    native: &mut impl CellMemNativePortV1,
) -> (Source, CellSparseMemReadSetQueryV1) {
    let source = source(value, native.library_digest());
    let mut journal = open_owner(path, &source);
    let input = CellStepInputV1 {
        operation_id: id("composite-sparse-production"),
        scope: source.sparse.scope.clone(),
        source_frontier: source.sparse.source_frontier,
        objective_digest: source.objective,
        ndu_snapshot_digest: value.inputs.neural_tick.ndu_digest,
        monotonic_micros: 10,
        deadline_micros: 1000,
        observation: vec![observation],
        candidates: source
            .sparse
            .definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let control = Arc::new(Mutex::new(ControlState::default()));
    let sparse = cell::support::produce_in_owner(
        &mut journal,
        &source.sparse.definition,
        input,
        Arc::clone(&control),
    );
    let state = control.lock().expect("Sparse fixture control");
    assert_eq!((state.executions, state.reads), (1, 0));
    drop(state);
    let input = CellMemStepInputV1 {
        operation_id: id("composite-mem-production"),
        snapshot: journal
            .mem_snapshot(&source.mem.scope)
            .expect("empty MEM predecessor"),
        macro_sequence: 1,
        action: CellMemActionV1::Write(mem_value),
    };
    let CellMemStepEntryV1::Ready(prepared) = journal.prepare_mem(input).expect("MEM prepare")
    else {
        panic!("new macro")
    };
    let admitted = journal.admit_mem(*prepared).expect("durable MEM admission");
    let proposal = run_cell_mem(admitted, native).expect("original MEM result");
    let mem = journal.commit_mem(proposal).expect("complete MEM commit");
    assert_eq!(mem.native_calls, 5);
    // These producer-side single exports form the original plan. They are not
    // consumer captures and are outside the consumer's one-capture accounting.
    let sparse = journal
        .witnessed_checkpoint(
            &sparse.scope,
            &sparse.operation_id,
            sparse.semantic_request_digest,
        )
        .expect("producer Sparse key");
    let mem = journal
        .witnessed_mem_checkpoint(&mem.after.scope, &mem.operation_id, mem.operation_digest)
        .expect("producer MEM key");
    let query = query(&sparse, &mem);
    drop(journal);
    (source, query)
}

pub(super) fn owner_bytes(path: &Path) -> (Vec<u8>, Vec<u8>) {
    (
        std::fs::read(path.join("shared.journal")).expect("journal bytes"),
        std::fs::read(path.join("shared.witness")).expect("witness bytes"),
    )
}

pub(super) async fn complete(
    mut stage: Box<dyn crate::AgentdSparseMemCellStageV1>,
    input: CanonicalPortInputV1,
    template: CalibratedDecisionRequestV1,
) -> Result<crate::AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
    let runtime = tokio::runtime::Handle::current();
    tokio::task::spawn_blocking(move || {
        let deadline = Instant::now()
            .checked_add(Duration::from_micros(input.budget_micros))
            .expect("deadline");
        let execution = crate::AgentdCellStageExecutionV1::new(runtime, deadline, &input)?;
        stage.complete_in_worker(&input, template, execution)
    })
    .await
    .expect("managed fixture worker")
}
