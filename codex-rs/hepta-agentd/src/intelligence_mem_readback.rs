//! Original-result-only MEM completion; this stage owns no native port.

use super::AgentdMemCellScoringPortV1;
use super::AgentdMemCellStageCompletionV1;
use super::AgentdMemCellStageV1;
use super::AgentdMemClockSampleV1;
use super::AgentdMemOperationV1;
use super::canonical_agentd_mem_operation_id_v1;
use super::cell_failure;
use super::completion;
use super::failure;
use super::operation::OriginalWindow;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemResultMaterialV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::MAX_CELL_MEM_RESULT_BYTES_V1;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

/// Host-owned source of the original retained result. Implementations must bound
/// reads and must not admit or dispatch replacement work. Missing material is
/// `None`; it leaves the original pending intent unresolved.
pub trait AgentdMemResultReadbackPortV1: Send {
    fn read_original(&mut self) -> Result<Option<CellMemResultMaterialV1>, CellExecutionError>;
}

/// One host-opened regular file, read only inside the managed worker. There is
/// no directory search, caller path, implicit file creation or native fallback.
pub struct AgentdMemFileResultV1 {
    file: File,
}

impl AgentdMemFileResultV1 {
    pub fn new(file: File) -> Self {
        Self { file }
    }
}

impl AgentdMemResultReadbackPortV1 for AgentdMemFileResultV1 {
    fn read_original(&mut self) -> Result<Option<CellMemResultMaterialV1>, CellExecutionError> {
        let metadata = self
            .file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if !metadata.is_file() || metadata.len() > MAX_CELL_MEM_RESULT_BYTES_V1 as u64 {
            return Err(CellExecutionError::InvalidInput);
        }
        if metadata.len() == 0 {
            return Ok(None);
        }
        self.file
            .seek(SeekFrom::Start(0))
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        Read::by_ref(&mut self.file)
            .take(MAX_CELL_MEM_RESULT_BYTES_V1 as u64 + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let after = self
            .file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if bytes.len() as u64 != metadata.len() || after.len() != metadata.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        CellMemResultMaterialV1::decode(&bytes).map(Some)
    }
}

/// Consumer of an already retained result under the same CJ04 owner, table and
/// witness. The producer remains responsible for durable result storage. The
/// native-completion-to-material-fsync loss window is not repaired by this API.
pub struct AgentdMemReadbackStageV1<W: AnchorWitnessStore, R, K, S> {
    journal: CellOwnerJournalV1<W>,
    operation: AgentdMemOperationV1,
    results: R,
    clock: K,
    scorer: S,
}

impl<W: AnchorWitnessStore, R, K, S> AgentdMemReadbackStageV1<W, R, K, S> {
    pub fn new(
        journal: CellOwnerJournalV1<W>,
        operation: AgentdMemOperationV1,
        results: R,
        clock: K,
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        let snapshot = journal.mem_snapshot(&operation.scope)?;
        if snapshot.definition_digest != operation.definition_digest
            || snapshot.source_frontier != operation.source_frontier
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(Self {
            journal,
            operation,
            results,
            clock,
            scorer,
        })
    }
}

impl<W, R, K, S> AgentdMemCellStageV1 for AgentdMemReadbackStageV1<W, R, K, S>
where
    W: AnchorWitnessStore + Send,
    R: AgentdMemResultReadbackPortV1,
    K: FnMut() -> AgentdMemClockSampleV1 + Send,
    S: AgentdMemCellScoringPortV1,
{
    fn scope(&self) -> &CellScopeV1 {
        &self.operation.scope
    }

    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
    ) -> Result<AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
        self.complete_in_worker_v2(
            input,
            template,
            execution,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
        // The future is lazy: even file/clock reads occur only after the managed
        // token validates its thread, runtime and original execution deadline.
        let (checkpoint, window) = execution.drive(async {
            let operation_id =
                canonical_agentd_mem_operation_id_v1(input, &template, &self.operation).map_err(
                    |_| {
                        failure(
                            "MEM canonical operation",
                            CanonicalPortFailureClassV1::Rejected,
                        )
                    },
                )?;
            let mut window = OriginalWindow::start(input, &self.operation, &mut self.clock)?;
            let material = self
                .results
                .read_original()
                .map_err(cell_failure)?
                .ok_or_else(|| {
                    failure(
                        "MEM original result missing",
                        CanonicalPortFailureClassV1::Indeterminate,
                    )
                })?;
            // Initial check failures never recover: wrong-context material must
            // not cause even a witness repair before canonical input rejection.
            let original = self
                .journal
                .checked_mem_result_input(&material)
                .map_err(cell_failure)?;
            if original.operation_id != operation_id
                || original.snapshot.scope != self.operation.scope
                || original.snapshot.definition_digest != self.operation.definition_digest
                || original.snapshot.source_frontier != self.operation.source_frontier
                || original.macro_sequence != self.operation.macro_sequence
                || original.action != self.operation.action
            {
                return Err(failure(
                    "MEM original input binding",
                    CanonicalPortFailureClassV1::Rejected,
                ));
            }
            let receipt = match self.journal.commit_mem_readback(&material) {
                Ok(receipt) => receipt,
                Err(CellExecutionError::CommitUncertain) => {
                    self.journal.recover().map_err(cell_failure)?;
                    self.journal
                        .commit_mem_readback(&material)
                        .map_err(cell_failure)?
                }
                Err(error) => return Err(cell_failure(error)),
            };
            let checkpoint = self
                .journal
                .witnessed_mem_checkpoint(
                    &self.operation.scope,
                    &original.operation_id,
                    original.digest(),
                )
                .map_err(cell_failure)?;
            if checkpoint.receipt != receipt {
                return Err(failure(
                    "MEM current exact receipt",
                    CanonicalPortFailureClassV1::Indeterminate,
                ));
            }
            window.observe((self.clock)())?;
            Ok((checkpoint, window))
        })?;
        // drive has checked the enclosing worker deadline after physical owner
        // work returned. Late readback can commit, but cannot reach the scorer.
        completion::score(
            input,
            template,
            checkpoint,
            window,
            &mut self.clock,
            &mut self.scorer,
            policy_state,
        )
    }
}
