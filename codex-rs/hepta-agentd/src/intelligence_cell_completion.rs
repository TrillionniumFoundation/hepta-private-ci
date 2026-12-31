//! Canonical input binding and checked completion shared by real Cell owners.

use super::AgentdCellScoringPortV1;
use super::AgentdCellStageCompletionV1;
use super::AgentdCommittedCellFeaturesV1;
use super::canonical_agentd_cell_operation_id_v1;
use super::cell_failure;
use super::failure;
use super::feature_digest;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellDeferredPreparationV1;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellFamilyV1;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;

/// Only this product's existing decision slot can produce the final policy.
/// An untyped table continues to use the legacy admission contract.
pub(super) fn policy_role<W: AnchorWitnessStore, N: CellKernelV1>(
    run: &CellPopulationRunV1<W, N>,
    scope: &codex_hepta_neuron::CellScopeV1,
) -> Result<Option<(CellFamilyV1, CellRoleV1)>, CellExecutionError> {
    if !run.uses_sparse_checkpoint(scope)? {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    let role = run.role_for(scope)?;
    match role {
        None | Some((CellFamilyV1::Control, CellRoleV1::Decision)) => Ok(role),
        Some(_) => Err(CellExecutionError::InvalidDefinition),
    }
}

/// Only the numerical checkpoint type is projected to the scorer's existing
/// Sparse interface. Preserve the complete admitted definition identity.
fn sparse_view<N: CellKernelV1>(
    input: CellWitnessedCheckpointV1<N>,
) -> Result<CellWitnessedCheckpointV1, CellExecutionError> {
    let snapshot = input.partition_snapshot;
    let state = snapshot
        .checkpoint
        .ok_or(CellExecutionError::IncompatibleBundle)?;
    let digest = state.digest();
    let sparse = state.into_sparse_checkpoint()?;
    if digest != sparse.digest() || digest != input.receipt.checkpoint_after {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    Ok(CellWitnessedCheckpointV1 {
        journal_header_digest: input.journal_header_digest,
        shared_frame_anchor: input.shared_frame_anchor,
        partition_snapshot: codex_hepta_neuron::CellOwnerSnapshotV1 {
            scope: snapshot.scope,
            definition_digest: snapshot.definition_digest,
            source_frontier: snapshot.source_frontier,
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint: Some(sparse),
        },
        receipt: input.receipt,
    })
}

/// Original canonical context/template and original Cell step. This is not an
/// execution grant. Completion still reads the same population's durable state.
pub struct AgentdCellStepBindingV1<
    'a,
    W: AnchorWitnessStore,
    N: CellKernelV1 = codex_hepta_neuron::SparseConfig,
> {
    definition_digest: Digest32,
    run: &'a mut CellPopulationRunV1<W, N>,
    input: CanonicalPortInputV1,
    step: CellStepInputV1,
    template: CalibratedDecisionRequestV1,
    template_digest: Digest32,
}

impl<'a, W: AnchorWitnessStore, N: CellKernelV1> AgentdCellStepBindingV1<'a, W, N> {
    pub fn new(
        run: &'a mut CellPopulationRunV1<W, N>,
        input: &CanonicalPortInputV1,
        step: &CellStepInputV1,
        template: CalibratedDecisionRequestV1,
        now_micros: u64,
    ) -> Result<Self, CanonicalPortFailureV1> {
        let template_digest = canonical_calibrated_request_digest_v1(&template)
            .map_err(|_| failure("Cell template", CanonicalPortFailureClassV1::Rejected))?;
        if input.stage != CanonicalStageV1::NeuralSignalCollected
            || input.run_id != step.scope.run_id
            || input.objective_digest != step.objective_digest
            || template.objective_digest != input.objective_digest
            || input.predecessor_digest != step.ndu_snapshot_digest
            || canonical_agentd_cell_operation_id_v1(input, &step.scope, step.source_frontier)
                != Ok(step.operation_id.clone())
            || (step.deadline_micros > now_micros
                && step.deadline_micros - now_micros > input.budget_micros)
        {
            return Err(failure(
                "cell input/deadline binding",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        policy_role(run, &step.scope).map_err(cell_failure)?;
        let definition_digest = run
            .version_vector()
            .iter()
            .find(|(id, _)| id == &step.scope.cell_id)
            .map(|(_, digest)| *digest)
            .ok_or_else(|| cell_failure(CellExecutionError::ScopeMismatch))?;
        Ok(Self {
            definition_digest,
            run,
            input: input.clone(),
            step: step.clone(),
            template,
            template_digest,
        })
    }

    /// Borrow the same original population for deferred dispatch/readback.
    /// Its original files, definition table and witness must remain installed.
    pub fn population(&mut self) -> &mut CellPopulationRunV1<W, N> {
        self.run
    }

    /// Accept only an exact committed replay from the original population,
    /// followed by its original commit frame and current independently witnessed
    /// checkpoint. History never bypasses the existing current-state gate.
    /// No caller checkpoint or proposed output can construct a completion token.
    pub fn finish(
        self,
        receipt: CellDecisionReceiptV1,
        now_micros: u64,
        scorer: &mut impl AgentdCellScoringPortV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let replayed = match self
            .run
            .prepare_deferred_step(&CommittedOnlyEncoder, self.step.clone(), now_micros)
            .map_err(cell_failure)?
        {
            CellDeferredPreparationV1::Replayed(receipt) => *receipt,
            CellDeferredPreparationV1::Ready(_) => {
                return Err(failure(
                    "uncommitted Cell completion",
                    CanonicalPortFailureClassV1::Indeterminate,
                ));
            }
        };
        if replayed != receipt {
            return Err(failure(
                "Cell exact replay receipt",
                CanonicalPortFailureClassV1::Indeterminate,
            ));
        }
        if receipt.deadline_exceeded {
            return Err(failure(
                "late Cell commit",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        let mut history = self
            .run
            .witnessed_step_history(&self.step)
            .map_err(cell_failure)?;
        let original = history
            .checkpoints
            .pop()
            .ok_or_else(|| cell_failure(CellExecutionError::OperationConflict))?;
        let checkpoint = self
            .run
            .witnessed_checkpoint(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )
            .map_err(cell_failure)?;
        if checkpoint.receipt != receipt
            || original.receipt != receipt
            || original.partition_snapshot != checkpoint.partition_snapshot
            || history.journal_header_digest != checkpoint.journal_header_digest
            || history.observed_current_head != checkpoint.shared_frame_anchor
        {
            return Err(failure(
                "Cell current receipt",
                CanonicalPortFailureClassV1::Indeterminate,
            ));
        }
        if checkpoint.partition_snapshot.definition_digest != self.definition_digest {
            return Err(cell_failure(CellExecutionError::IncompatibleBundle));
        }
        let role = policy_role(self.run, &receipt.scope).map_err(cell_failure)?;
        let checkpoint = sparse_view(checkpoint).map_err(cell_failure)?;
        let features = AgentdCommittedCellFeaturesV1 {
            role,
            feature_snapshot_digest: feature_digest(
                &self.input,
                &checkpoint,
                original.commit_frame_anchor,
            ),
            checkpoint,
            commit_frame_anchor: original.commit_frame_anchor,
        };
        let original = self.template.clone();
        let policy = scorer.score_committed(&features, self.template)?;
        let mut identity = policy.request.clone();
        identity.candidates = original.candidates.clone();
        identity.completeness = original.completeness.clone();
        identity.state_digest = original.state_digest;
        if identity != original
            || policy.request.state_digest != features.checkpoint.receipt.checkpoint_after
            || canonical_candidate_identity_digest_v2(&policy.request.candidates)
                != canonical_candidate_identity_digest_v2(&original.candidates)
            || canonical_assignment_distribution_digest_v2(&policy.request)
                != canonical_assignment_distribution_digest_v2(&original)
            || policy.product.scoring.feature_snapshot_digest != features.feature_snapshot_digest
            || canonical_runtime_commitment_payload_v2(
                &policy.request,
                &policy.product.profile,
                &policy.product.scoring,
                &policy.product.assignment,
            )
            .is_err()
        {
            return Err(failure(
                "post-commit scoring binding",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        Ok(AgentdCellStageCompletionV1 {
            features,
            policy,
            template_digest: self.template_digest,
        })
    }
}

/// A completion check cannot encode a new input, admit work or dispatch.
struct CommittedOnlyEncoder;
impl<N: CellKernelV1> CellInputEncoderV1<N> for CommittedOnlyEncoder {
    fn encode(
        &self,
        _: &CellEncodingRequestV1<'_, N>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Err(CellExecutionError::InferenceNotAdmitted)
    }
}
