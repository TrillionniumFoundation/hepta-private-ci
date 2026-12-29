//! One run consumes one complete, host-selected Cell definition table.
//!
//! This owner retains the existing Cell journal, admission, inference.control,
//! decision and commit path. Opening an existing journal requires the original
//! complete table; host adoption is visible only to a newly opened run. Hosts
//! retain the original artifacts, independent witness and Cell clock epoch.
//! The host must map a recovered run to its original journal and witness;
//! opening unrelated fresh files is not recovery of an existing run.
//!
//! A version pin is not authority. The host still authenticates RunStart,
//! principal, source and artifact selection. The supplied inference.control
//! port must revalidate live Cell/Circuit leases and deadlines before dispatch.
//! This module neither constructs that port nor activates ordinary Agentd.

use std::collections::BTreeSet;
use std::fs::File;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInferenceReadbackPortV1;
use crate::CellInputEncoderV1;
use crate::CellJournalPartitionV1;
use crate::CellKernelV1;
use crate::CellOwnerJournalV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::CellStepEntryV1;
use crate::CellStepInputV1;
use crate::NeuronInferenceControlPort;
use crate::canonical_cell_step_request_digest_v1;
use crate::commit_cell_step;
use crate::decide_cell;
use crate::enter_cell_step;
use crate::infer_cell_with_clock;
use crate::recover_cell_inference;

/// Fixed definitions and one witnessed journal for a single Agent/principal/run.
/// Model parameters may differ between cells; no per-step definition is accepted.
/// This owner performs no selection, promotion, parameter adoption or effects.
pub struct CellPopulationRunV1<W: AnchorWitnessStore, K: CellKernelV1 = crate::SparseConfig> {
    specs: Vec<CellJournalPartitionV1<K>>,
    versions: Vec<(StableId, Digest32)>,
    journal: CellOwnerJournalV1<W, K>,
}

impl<W: AnchorWitnessStore> CellPopulationRunV1<W> {
    /// Use the complete table selected atomically by the host's artifacts owner.
    /// Its order is part of the existing journal binding and must survive reopen.
    /// A missing original table fails closed; no latest-tag fallback is performed.
    pub fn open(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        Self::open_with_kernel(file, witness, specs, max_records)
    }
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellPopulationRunV1<W, K> {
    /// Admit one typed cohort. Each partition has a frozen definition. The
    /// checkpoint type must be the same for the complete journal.
    pub fn open_with_kernel(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let first = specs.first().ok_or(CellExecutionError::CapacityExceeded)?;
        if specs.len() > 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut cells = BTreeSet::new();
        let mut versions = Vec::with_capacity(specs.len());
        for spec in &specs {
            if spec.scope.agent_id != first.scope.agent_id
                || spec.scope.run_id != first.scope.run_id
                || spec.scope.principal_digest != first.scope.principal_digest
                || spec.scope.cell_id != spec.definition.cell_id
                || !cells.insert(spec.scope.cell_id.clone())
            {
                return Err(CellExecutionError::ScopeMismatch);
            }
            versions.push((
                spec.scope.cell_id.clone(),
                spec.definition.semantic_digest()?,
            ));
        }
        let journal = CellOwnerJournalV1::open(file, witness, specs.clone(), max_records)?;
        Ok(Self {
            specs,
            versions,
            journal,
        })
    }

    /// Descriptive identities consumed by this run, in admission-table order.
    pub fn version_vector(&self) -> &[(StableId, Digest32)] {
        &self.versions
    }

    /// Query the kernel installed in this exact partition, including at
    /// revision zero when the checkpoint itself does not yet exist.
    pub fn uses_sparse_checkpoint(&self, scope: &CellScopeV1) -> Result<bool, CellExecutionError> {
        let native = &self.specs[self.partition_index(scope)?].definition.native;
        Ok(native.uses_sparse_checkpoint())
    }

    /// Read the frozen classification from the admitted table only.
    pub fn role_for(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<(crate::CellFamilyV1, codex_hepta_types::CellRoleV1)>, CellExecutionError>
    {
        let definition = &self.specs[self.partition_index(scope)?].definition;
        Ok(definition
            .native
            .role_seal()
            .map(crate::cell_role::RoleSeal::classification))
    }

    /// Execute through the existing control port, preserving durable admission
    /// and measured host queue cost. Exact completed retries return their stored
    /// receipt without encoding or dispatch; pending work requires readback.
    pub fn step(
        &mut self,
        encoder: &impl CellInputEncoderV1<K>,
        control: &mut impl NeuronInferenceControlPort,
        input: CellStepInputV1,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        let index = self.partition_index(&input.scope)?;
        let prepared = match enter_cell_step(
            &self.specs[index].definition,
            &self.journal,
            encoder,
            input,
            clock_micros(),
        )? {
            CellStepEntryV1::Ready(prepared) => *prepared,
            CellStepEntryV1::Replayed(receipt) => return Ok(*receipt),
        };
        let inferred =
            infer_cell_with_clock(prepared, &mut self.journal, control, &mut clock_micros)?;
        let proposal = decide_cell(inferred, clock_micros())?;
        commit_cell_step(&mut self.journal, proposal, clock_micros())
    }

    /// Resolve only the original admitted request through control readback.
    /// No code path in this method dispatches a model. Missing receipts or queue
    /// measurements remain pending; late resolution preserves cost and abstains.
    pub fn recover_step(
        &mut self,
        encoder: &impl CellInputEncoderV1<K>,
        readback: &mut impl CellInferenceReadbackPortV1,
        input: CellStepInputV1,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        let index = self.partition_index(&input.scope)?;
        let definition = &self.specs[index].definition;
        let digest = canonical_cell_step_request_digest_v1(definition, &input)?;
        match self
            .journal
            .lookup(&input.scope, &input.operation_id, digest)
        {
            Ok(Some(receipt)) => return Ok(receipt),
            Ok(None) | Err(CellExecutionError::InferencePending) => {}
            Err(error) => return Err(error),
        }
        let inferred = recover_cell_inference(
            definition,
            &self.journal,
            encoder,
            input,
            readback,
            clock_micros(),
        )?;
        let proposal = decide_cell(inferred, clock_micros())?;
        commit_cell_step(&mut self.journal, proposal, clock_micros())
    }

    /// Reconcile an uncertain journal write without repeating inference.
    pub fn recover_journal(&mut self) -> Result<(), CellExecutionError> {
        self.journal.recover()
    }

    pub fn snapshot(
        &self,
        scope: &CellScopeV1,
    ) -> Result<CellOwnerSnapshotV1<K>, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.snapshot(scope)
    }

    /// Observe this owner's current committed checkpoint and exact receipt after
    /// checking the independent witness. An old operation cannot select new state.
    pub fn witnessed_checkpoint(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<crate::CellWitnessedCheckpointV1<K>, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal
            .witnessed_checkpoint(scope, operation_id, semantic_request_digest)
    }

    /// Look up the exact current step using the definition in this run.
    /// The result describes a witnessed observation, never source-use authority.
    pub fn witnessed_step(
        &self,
        input: &CellStepInputV1,
    ) -> Result<crate::CellWitnessedCheckpointV1<K>, CellExecutionError> {
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let request = canonical_cell_step_request_digest_v1(definition, input)?;
        self.witnessed_checkpoint(&input.scope, &input.operation_id, request)
    }

    /// Replay original commit anchors under the existing bounded journal
    /// contract. This read neither restores currentness nor selects a version.
    pub fn witnessed_history(
        &mut self,
        queries: &[crate::CellHistoricalCheckpointQueryV1],
    ) -> Result<crate::CellWitnessedHistoryV1<K>, CellExecutionError> {
        self.journal.witnessed_history(queries)
    }

    /// Explicitly request a bounded proposal for one current committed step.
    /// The host supplies the authorized learner and independently admits
    /// dataset, peers, masks and budget. A step does not establish those facts.
    /// No new run, checkpoint, selection, publication or permission is created.
    /// On error after calling the learner, resolve its proposal by identity
    /// before any retry. A result carries no continuing freshness guarantee.
    pub fn propose_update_for_current(
        &self,
        input: &CellStepInputV1,
        learner: &mut impl crate::CellUpdatePortV1,
        request: &crate::CellUpdateRequestV1,
    ) -> Result<crate::CellUpdateOutcomeV1, CellExecutionError> {
        if request.scope != input.scope {
            return Err(CellExecutionError::ScopeMismatch);
        }
        self.witnessed_step(input)?;
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let outcome =
            crate::cell_update::propose_cell_update(definition, &self.journal, learner, request)?;
        self.journal.check_frontier_anchor()?;
        Ok(outcome)
    }

    /// Source invalidation retains the original definition table. This is the
    /// existing explicit writer-fenced reset, never a parameter adoption path.
    pub fn reset_at_frontier(
        &mut self,
        scope: &CellScopeV1,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        self.partition_index(scope)?;
        self.journal
            .reset_at_frontier(scope, source_frontier, writer_epoch)
    }

    fn partition_index(&self, scope: &CellScopeV1) -> Result<usize, CellExecutionError> {
        self.specs
            .iter()
            .position(|spec| &spec.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)
    }
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellPopulationRunV1<W, crate::CellRoleKernelV1<K>> {
    /// Roles in the original admitted order. No mutable configurations or
    /// checkpoints are exposed.
    pub fn bound_roles(
        &self,
    ) -> impl Iterator<Item = (&CellScopeV1, &codex_hepta_types::CellDefinitionV2)> {
        self.specs
            .iter()
            .map(|spec| (&spec.scope, spec.definition.native.role()))
    }

    /// Require both the exact committed decision and a current witness after
    /// lookup. Superseded or pending operations cannot supply current metrics.
    pub fn current_role_evidence_digest(
        &self,
        input: &CellStepInputV1,
        observation_artifact: Digest32,
    ) -> Result<Digest32, CellExecutionError> {
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let digest = definition.role_evidence_digest(&self.journal, input, observation_artifact)?;
        self.require_current(input)?;
        Ok(digest)
    }

    pub fn check_current_role_metrics(
        &self,
        input: &CellStepInputV1,
        observation_artifact: Digest32,
        metrics: &codex_hepta_types::CellRoleMetricReceiptV1,
    ) -> Result<Digest32, CellExecutionError> {
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let digest =
            definition.check_role_metrics(&self.journal, input, observation_artifact, metrics)?;
        self.require_current(input)?;
        Ok(digest)
    }

    fn require_current(&self, input: &CellStepInputV1) -> Result<(), CellExecutionError> {
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let request = canonical_cell_step_request_digest_v1(definition, input)?;
        self.witnessed_checkpoint(&input.scope, &input.operation_id, request)?;
        Ok(())
    }
}

#[path = "cell_population_coordination.rs"]
mod coordination;
pub use coordination::CellFrontierLinkV1;
pub use coordination::CellFrontierProgressV1;
pub use coordination::CellFrontierSlotV1;
pub use coordination::CellHostPlanV1;
pub use coordination::CellHostProgressV1;
pub use coordination::CellInitializationProgressV1;

#[path = "cell_population_staged.rs"]
mod staged;
pub use staged::CellDeferredPreparationV1;
pub use staged::CellDispatchTimingV1;
pub use staged::CellPendingDispatchV1;
pub use staged::CellPreparedDispatchV1;

#[cfg(test)]
#[path = "cell_population_tests.rs"]
mod tests;
