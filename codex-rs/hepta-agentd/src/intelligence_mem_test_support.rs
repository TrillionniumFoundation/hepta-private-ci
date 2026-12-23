//! Explicit ABI/scorer fixtures and retained-result files for MEM consumer tests.
use super::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;

pub(super) const MEM_Q24: i32 = 1 << 24;
pub(super) const ORIGINAL_DEADLINE: u64 = 9_000_000;

pub(super) struct Retained {
    pub operation: crate::AgentdMemOperationV1,
    pub input: CellMemStepInputV1,
    pub definition: CellMemDefinitionV1,
    pub objective: Digest32,
}

pub(super) fn canonical_input(value: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: value.request.snapshot.objective_digest(),
        candidate_set_digest: build_legal_candidates(value.request.legal_candidates.clone())
            .expect("legal candidates")
            .candidate_set_digest,
        predecessor_digest: value.inputs.neural_tick.ndu_digest,
        budget_micros: value.request.budget.neural_micros,
        stage: CanonicalStageV1::NeuralSignalCollected,
    }
}

pub(super) fn open_owner(
    path: &Path,
    retained: &Retained,
) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    let open = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path.join(name))
            .expect("original file")
    };
    let witness = FileAnchorWitnessStore::open(
        open("mem.witness"),
        JournalScope {
            scope_digest: retained.operation.scope.digest(),
            objective_digest: retained.objective,
        },
        generation(/*value*/ 1),
        /*max_records*/ 64,
    )
    .expect("original witness");
    CellOwnerJournalV1::open_heterogeneous(
        open("mem.journal"),
        witness,
        vec![CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
            scope: retained.operation.scope.clone(),
            definition: retained.definition.clone(),
            source_frontier: retained.operation.source_frontier,
            writer_epoch: 1,
        })],
        /*max_records*/ 64,
    )
    .expect("original CJ04 owner")
}

pub(super) fn admit(
    journal: &mut CellOwnerJournalV1<FileAnchorWitnessStore>,
    input: CellMemStepInputV1,
) -> CellMemAdmittedV1 {
    let CellMemStepEntryV1::Ready(prepared) = journal.prepare_mem(input).expect("prepare original")
    else {
        panic!("fresh original request");
    };
    journal
        .admit_mem(*prepared)
        .expect("durable original admission")
}

/// Two actual producer macros; only the first is committed here. The second
/// result is sealed and fsynced, then consumed through the cold readback stage.
pub(super) fn retain(
    path: &Path,
    value: &Fixture,
    values: [i32; 2],
    native: &mut impl CellMemNativePortV1,
) -> Retained {
    retain_with_deadline(path, value, values, native, ORIGINAL_DEADLINE)
}

pub(super) fn retain_with_deadline(
    path: &Path,
    value: &Fixture,
    values: [i32; 2],
    native: &mut impl CellMemNativePortV1,
    deadline_micros: u64,
) -> Retained {
    let definition = CellMemDefinitionV1 {
        cell_id: id("cell.mem.agentd"),
        library_digest: native.library_digest(),
        generations: [7, 9],
    };
    let operation = crate::AgentdMemOperationV1 {
        scope: CellScopeV1 {
            agent_id: id("agent.product"),
            cell_id: definition.cell_id.clone(),
            run_id: value.request.run_id.clone(),
            principal_digest: value.inputs.objective_profile.principal_scope_digest,
        },
        definition_digest: definition.semantic_digest().expect("definition"),
        source_frontier: digest("mem-source"),
        clock_epoch: digest("retained-mem-clock"),
        deadline_micros,
        macro_sequence: 2,
        action: CellMemActionV1::Write(values[1]),
    };
    let initial = CellMemSnapshotV1 {
        scope: operation.scope.clone(),
        definition_digest: operation.definition_digest,
        source_frontier: operation.source_frontier,
        writer_epoch: 1,
        revision: 0,
        checkpoint: CellMemPairStateV1::initial(&definition).expect("initial state"),
    };
    let mut retained = Retained {
        input: CellMemStepInputV1 {
            operation_id: id("fixture-prime"),
            snapshot: initial,
            macro_sequence: 1,
            action: CellMemActionV1::Write(values[0]),
        },
        operation,
        definition,
        objective: value.request.snapshot.objective_digest(),
    };
    let mut journal = open_owner(path, &retained);
    let admitted = admit(&mut journal, retained.input.clone());
    let proposed = run_cell_mem(admitted, native).expect("first producer result");
    journal.commit_mem(proposed).expect("prime first register");
    retained.input = CellMemStepInputV1 {
        operation_id: crate::canonical_agentd_mem_operation_id_v1(
            &canonical_input(value),
            &value.inputs.intuition_request,
            &retained.operation,
        )
        .expect("canonical operation formed before admission"),
        snapshot: journal
            .mem_snapshot(&retained.operation.scope)
            .expect("original predecessor"),
        macro_sequence: retained.operation.macro_sequence,
        action: retained.operation.action,
    };
    let admitted = admit(&mut journal, retained.input.clone());
    let proposed = run_cell_mem(admitted, native).expect("second producer result");
    let material = journal
        .seal_mem_result(&proposed)
        .expect("checked original material");
    let mut slot = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path.join("mem.result"))
        .expect("new result slot");
    slot.write_all(material.as_bytes())
        .expect("original result bytes");
    slot.sync_all().expect("result fsync");
    #[cfg(unix)]
    File::open(path)
        .expect("result directory")
        .sync_all()
        .expect("directory fsync");
    drop(journal);
    retained
}

pub(super) fn original_file(path: &Path) -> crate::AgentdMemFileResultV1 {
    crate::AgentdMemFileResultV1::new(
        File::open(path.join("mem.result")).expect("original result slot"),
    )
}

pub(super) fn owner_bytes(path: &Path) -> (Vec<u8>, Vec<u8>) {
    (
        std::fs::read(path.join("mem.journal")).expect("journal bytes"),
        std::fs::read(path.join("mem.witness")).expect("witness bytes"),
    )
}

pub(super) fn fixed_clock() -> crate::AgentdMemClockSampleV1 {
    crate::AgentdMemClockSampleV1 {
        epoch: digest("retained-mem-clock"),
        micros: 100,
    }
}

pub(super) async fn complete(
    mut stage: Box<dyn crate::AgentdMemCellStageV1>,
    input: CanonicalPortInputV1,
    template: CalibratedDecisionRequestV1,
) -> Result<crate::AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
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

/// Literal ABI model fixture only; this is not a call to a HIA shared library.
#[derive(Default)]
pub(in crate::intelligence_product::tests::selected_evaluation) struct LiteralMemPort {
    pub calls: usize,
}
impl CellMemNativePortV1 for LiteralMemPort {
    fn library_digest(&self) -> Digest32 {
        digest("literal-mem-test-library")
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        self.calls += 1;
        let get = |bytes: &[u8], offset: usize| {
            u64::from_le_bytes(bytes[offset..offset + 8].try_into().expect("word"))
        };
        let mut state = *source;
        let mut output = vec![0; 88];
        match get(command, /*offset*/ 8) {
            1 => {
                state[48..56].copy_from_slice(&1_u64.to_le_bytes());
                state[64..].copy_from_slice(&command[64..]);
            }
            2 => {}
            3 => {
                output[..8].copy_from_slice(&source[48..56]);
                output[8..16].copy_from_slice(&source[24..32]);
                output[84..].copy_from_slice(&source[64..]);
            }
            4 => {
                state[24..32].copy_from_slice(&(get(source, /*offset*/ 24) + 1).to_le_bytes());
                state[48..56].fill(0);
                state[64..].fill(0);
            }
            _ => panic!("unknown fixture command"),
        }
        state[32..40].copy_from_slice(&(get(source, /*offset*/ 32) + 1).to_le_bytes());
        state[40..48].copy_from_slice(&command[40..48]);
        output[16..84].copy_from_slice(&state);
        Ok(CellMemNativeReturnV1 { status: 88, output })
    }
}
