//! Post-commit Cell features and host-owned scoring for the ordinary runner.
//! This adapter grants no model, signer or effect authority. Hosts must supply
//! the original admitted control/readback, encoder, clock and evidence owners.

use codex_hepta_intelligence::CanonicalPortDecisionV1;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::decide_calibrated_v4;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIntuitionProductInvocationV1;

#[path = "intelligence_cell_completion.rs"]
mod completion;
pub use completion::AgentdCellStepBindingV1;
#[path = "intelligence_cell_execution.rs"]
mod execution;
pub use execution::AgentdCellStageExecutionV1;

/// Actual values from the current witnessed commit, not a proposed checkpoint.
/// Only the Cell population adapter can construct this token.
pub struct AgentdCommittedCellFeaturesV1 {
    role: Option<(
        codex_hepta_neuron::CellFamilyV1,
        codex_hepta_types::CellRoleV1,
    )>,
    checkpoint: CellWitnessedCheckpointV1,
    commit_frame_anchor: JournalAnchor,
    feature_snapshot_digest: Digest32,
}

impl AgentdCommittedCellFeaturesV1 {
    /// Legacy tables carry no role. Typed policy slots must be Control/Decision.
    pub fn role(
        &self,
    ) -> Option<(
        codex_hepta_neuron::CellFamilyV1,
        codex_hepta_types::CellRoleV1,
    )> {
        self.role
    }

    pub fn checkpoint(&self) -> &CellWitnessedCheckpointV1 {
        &self.checkpoint
    }

    /// Original execution frame, separate from the current shared-head observation.
    pub fn commit_frame_anchor(&self) -> JournalAnchor {
        self.commit_frame_anchor
    }

    /// V2 binds the original frame; scorers need evidence over this exact value.
    pub fn feature_snapshot_digest(&self) -> Digest32 {
        self.feature_snapshot_digest
    }

    pub(crate) fn binds(&self, input: &CanonicalPortInputV1) -> bool {
        input.stage == CanonicalStageV1::NeuralSignalCollected
            && self.feature_snapshot_digest
                == feature_digest(input, &self.checkpoint, self.commit_frame_anchor)
    }
}

/// Complete post-commit material. Generator completeness currently also binds
/// score fields: changed scores need new Generator AND Observer evidence. The
/// existing V3 host still authenticates every independent role before use.
pub struct AgentdCellScoredPolicyV1 {
    pub request: CalibratedDecisionRequestV1,
    pub product: AgentdIntuitionProductInvocationV1,
}

impl AgentdCellScoredPolicyV1 {
    pub(crate) fn decide(
        &self,
        request: CalibratedDecisionRequestV1,
    ) -> Result<(Digest32, CanonicalPortDecisionV1), CanonicalPortFailureV1> {
        let receipt = decide_calibrated_v4(request, &self.product.profile).map_err(|_| {
            failure(
                "Cell profile decision",
                CanonicalPortFailureClassV1::Rejected,
            )
        })?;
        if receipt.authority.grants_any() {
            return Err(failure(
                "Cell policy authority",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let decision = match &receipt.disposition {
            ProductionDispositionV1::Selected(candidate_id) => {
                let propensity = receipt
                    .propensities
                    .iter()
                    .find(|row| &row.candidate_id == candidate_id)
                    .map(|row| row.probability)
                    .filter(|value| value.raw() > 0)
                    .ok_or_else(|| {
                        failure("Cell propensity", CanonicalPortFailureClassV1::Rejected)
                    })?;
                CanonicalPortDecisionV1::Selected {
                    candidate_id: candidate_id.clone(),
                    propensity,
                }
            }
            ProductionDispositionV1::Abstained(_) => CanonicalPortDecisionV1::Abstained,
            ProductionDispositionV1::SlowPath(_) => CanonicalPortDecisionV1::SlowPath,
        };
        Ok((receipt.receipt_digest, decision))
    }
}

/// Host-owned scorer/evidence composition invoked after durable Cell commit.
/// Implementations score the actual features under their qualified contract and
/// obtain matching evidence. Old signatures over precomputed scores cannot be
/// reused. This port cannot be supplied by a wire request.
pub trait AgentdCellScoringPortV1: Send {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1>;
}

/// Opaque completion after a witnessed commit and bound scoring material.
pub struct AgentdCellStageCompletionV1 {
    pub(crate) features: AgentdCommittedCellFeaturesV1,
    pub(crate) policy: AgentdCellScoredPolicyV1,
    template_digest: Digest32,
}

impl AgentdCellStageCompletionV1 {
    pub(crate) fn binds(
        &self,
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
    ) -> bool {
        self.features.binds(input)
            && canonical_calibrated_request_digest_v1(template)
                .is_ok_and(|digest| digest == self.template_digest)
    }
}

/// Persist the canonical context in the existing V1 operation identity. Budget
/// decreases and clock samples are excluded so an exact retry keeps its ID.
/// A different snapshot/candidate set/NDU/source needs a new admitted operation;
/// an existing Cell commit cannot be relabelled with that context.
pub fn canonical_agentd_cell_operation_id_v1(
    input: &CanonicalPortInputV1,
    scope: &CellScopeV1,
    source_frontier: Digest32,
) -> Result<StableId, CellExecutionError> {
    let digests = [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        scope.digest(),
        source_frontier,
    ];
    if input.stage != CanonicalStageV1::NeuralSignalCollected
        || input.run_id != scope.run_id
        || digests.into_iter().any(Digest32::is_zero)
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut bytes = b"hepta.agentd.cell-operation.v1\0".to_vec();
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    StableId::new(format!("agentd-cell.{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| CellExecutionError::InvalidInput)
}

/// Host-selected session for the canonical neural stage; no effect authority.
pub trait AgentdCellStageV1: Send {
    fn scope(&self) -> &codex_hepta_neuron::CellScopeV1;

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1>;

    /// Called by the permit-holding canonical blocking worker. Existing sync
    /// stages retain their original behavior; async stages consume the token.
    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        _execution: AgentdCellStageExecutionV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        self.complete(input, template)
    }
}

/// One persistent slot with its original inference/readback port. Reopen must
/// preserve journal, witness, fixed table and Cell clock epoch. No caller drive
/// vectors, replacement cohort or caller checkpoint enter this adapter.
pub struct AgentdCellPopulationStageV1<
    W: AnchorWitnessStore,
    E,
    C,
    K,
    S,
    N: CellKernelV1 = codex_hepta_neuron::SparseConfig,
> {
    run: CellPopulationRunV1<W, N>,
    encoder: E,
    control: C,
    clock: K,
    step: CellStepInputV1,
    scorer: S,
}

impl<W: AnchorWitnessStore, E, C, K, S, N: CellKernelV1>
    AgentdCellPopulationStageV1<W, E, C, K, S, N>
{
    pub fn new(
        run: CellPopulationRunV1<W, N>,
        encoder: E,
        control: C,
        clock: K,
        step: CellStepInputV1,
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        if run.version_vector().len() != 1 {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Self::from_checked_table(run, encoder, control, clock, step, scorer)
    }

    fn from_checked_table(
        run: CellPopulationRunV1<W, N>,
        encoder: E,
        control: C,
        clock: K,
        step: CellStepInputV1,
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        completion::policy_role(&run, &step.scope)?;
        run.snapshot(&step.scope)?;
        Ok(Self {
            run,
            encoder,
            control,
            clock,
            step,
            scorer,
        })
    }
}

impl<W: AnchorWitnessStore, E, C, K, S, N: CellKernelV1>
    AgentdCellPopulationStageV1<W, E, C, K, S, codex_hepta_neuron::CellRoleKernelV1<N>>
{
    /// Use a single final Decision in an explicitly role-bound cohort. Other
    /// partitions retain their own kernels. This stage has no authority to
    /// schedule peers, derive new scopes or choose among multiple decision heads.
    pub fn from_bound_population(
        run: CellPopulationRunV1<W, codex_hepta_neuron::CellRoleKernelV1<N>>,
        encoder: E,
        control: C,
        clock: K,
        step: CellStepInputV1,
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        for (scope, definition) in run.bound_roles() {
            if definition.objective_digest != step.objective_digest
                || (definition.role == codex_hepta_types::CellRoleV1::Decision
                    && scope != &step.scope)
            {
                return Err(CellExecutionError::InvalidDefinition);
            }
        }
        Self::from_checked_table(run, encoder, control, clock, step, scorer)
    }
}

type LinkedKernel = codex_hepta_neuron::CellRoleKernelV1<codex_hepta_neuron::CellMixedKernelV1>;

impl<W: AnchorWitnessStore, E, C, K, S> AgentdCellPopulationStageV1<W, E, C, K, S, LinkedKernel> {
    /// Consume the same population immediately after resolving the three
    /// source keys. The caller cannot supply raw Decision bytes, name VERIFY as
    /// an upstream role or advance the sources after the read and before the step.
    /// Independent live admission and witness ownership remain host duties.
    pub fn from_witnessed_sources(
        run: CellPopulationRunV1<W, LinkedKernel>,
        encoder: E,
        control: C,
        clock: K,
        step: CellStepInputV1,
        sources: [&CellStepInputV1; 3],
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        let step = run.bind_decision_sources(step, sources)?;
        Self::from_bound_population(run, encoder, control, clock, step, scorer)
    }
}

impl<W, E, C, K, S, N> AgentdCellStageV1 for AgentdCellPopulationStageV1<W, E, C, K, S, N>
where
    W: AnchorWitnessStore + Send,
    N: CellKernelV1 + Send,
    N::Checkpoint: Send,
    E: CellInputEncoderV1<N> + Send,
    C: NeuronInferenceControlPort + CellInferenceReadbackPortV1 + Send,
    K: FnMut() -> u64 + Send,
    S: AgentdCellScoringPortV1,
{
    fn scope(&self) -> &codex_hepta_neuron::CellScopeV1 {
        &self.step.scope
    }

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let now = (self.clock)();
        let mut binding =
            AgentdCellStepBindingV1::new(&mut self.run, input, &self.step, template, now)?;
        let run = binding.population();
        // Expiry can only read/reconcile the original request. A fresh expired
        // step has no admission and cannot dispatch; an on-time completed retry
        // is readable only while the enclosing RunStart/auth window is live.
        let expired = now >= self.step.deadline_micros;
        let result = if expired {
            run.recover_step(
                &self.encoder,
                &mut self.control,
                self.step.clone(),
                &mut self.clock,
            )
        } else {
            run.step(
                &self.encoder,
                &mut self.control,
                self.step.clone(),
                &mut self.clock,
            )
        };
        let receipt = match result {
            Ok(receipt) => receipt,
            Err(CellExecutionError::InferenceNotAdmitted) if expired => {
                return Err(failure(
                    "expired unadmitted Cell",
                    CanonicalPortFailureClassV1::TimedOut,
                ));
            }
            Err(CellExecutionError::InferencePending) if !expired => run
                .recover_step(
                    &self.encoder,
                    &mut self.control,
                    self.step.clone(),
                    &mut self.clock,
                )
                .map_err(cell_failure)?,
            Err(CellExecutionError::CommitUncertain) => {
                run.recover_journal().map_err(cell_failure)?;
                run.recover_step(
                    &self.encoder,
                    &mut self.control,
                    self.step.clone(),
                    &mut self.clock,
                )
                .map_err(cell_failure)?
            }
            Err(error) => return Err(cell_failure(error)),
        };
        binding.finish(receipt, (self.clock)(), &mut self.scorer)
    }
}

fn feature_digest(
    input: &CanonicalPortInputV1,
    checkpoint: &CellWitnessedCheckpointV1,
    commit_frame_anchor: JournalAnchor,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.committed-cell-features.v2\0".to_vec();
    bytes.extend_from_slice(input.run_id.as_str().as_bytes());
    bytes.extend_from_slice(&commit_frame_anchor.sequence.to_be_bytes());
    let receipt = &checkpoint.receipt;
    for digest in [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        checkpoint.journal_header_digest,
        commit_frame_anchor.checkpoint_digest,
        checkpoint.partition_snapshot.definition_digest,
        receipt.scope.digest(),
        receipt.source_frontier,
        receipt.operation_digest,
        receipt.checkpoint_after,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn cell_failure(error: CellExecutionError) -> CanonicalPortFailureV1 {
    // Backend refusal can leave a durable admission; no fallback or new request.
    failure(
        &format!("Cell owner: {error}"),
        CanonicalPortFailureClassV1::Indeterminate,
    )
}

fn failure(label: &str, class: CanonicalPortFailureClassV1) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
