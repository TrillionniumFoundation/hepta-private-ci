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
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellDeferredPreparationV1;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::Digest32;

/// Original canonical context/template and original Cell step. This is not an
/// execution grant. Completion still reads the same population's durable state.
pub struct AgentdCellStepBindingV1<'a, W: AnchorWitnessStore> {
    run: &'a mut CellPopulationRunV1<W>,
    input: CanonicalPortInputV1,
    step: CellStepInputV1,
    template: CalibratedDecisionRequestV1,
    template_digest: Digest32,
}

impl<'a, W: AnchorWitnessStore> AgentdCellStepBindingV1<'a, W> {
    pub fn new(
        run: &'a mut CellPopulationRunV1<W>,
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
        Ok(Self {
            run,
            input: input.clone(),
            step: step.clone(),
            template,
            template_digest,
        })
    }

    /// Borrow the same original population for deferred dispatch/readback.
    /// Its original files, definition table and witness must remain installed.
    pub fn population(&mut self) -> &mut CellPopulationRunV1<W> {
        self.run
    }

    /// Accept only an exact committed replay from the original population,
    /// followed by its current independently witnessed checkpoint. No arbitrary
    /// caller checkpoint or proposed output can construct a completion token.
    pub fn finish(
        self,
        receipt: CellDecisionReceiptV1,
        now_micros: u64,
        scorer: &mut impl AgentdCellScoringPortV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        self.finish_v2(
            receipt,
            now_micros,
            scorer,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    /// Complete against an explicit scorer state contract, without altering its
    /// returned policy or evidence. All original witnessed checks still apply.
    pub fn finish_v2(
        self,
        receipt: CellDecisionReceiptV1,
        now_micros: u64,
        scorer: &mut impl AgentdCellScoringPortV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let replayed = match self
            .run
            .prepare_deferred_step(&CommittedOnlyEncoder, self.step, now_micros)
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
        let checkpoint = self
            .run
            .witnessed_checkpoint(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )
            .map_err(cell_failure)?;
        if checkpoint.receipt != receipt {
            return Err(failure(
                "Cell current receipt",
                CanonicalPortFailureClassV1::Indeterminate,
            ));
        }
        let features = AgentdCommittedCellFeaturesV1 {
            feature_snapshot_digest: feature_digest(&self.input, &checkpoint),
            checkpoint,
        };
        let original = self.template.clone();
        let required_state = policy_state.required_state(
            features.checkpoint.receipt.checkpoint_after,
            features.feature_snapshot_digest,
        )?;
        let policy = scorer.score_committed_v2(&features, self.template, policy_state)?;
        let mut identity = policy.request.clone();
        identity.candidates = original.candidates.clone();
        identity.completeness = original.completeness.clone();
        identity.state_digest = original.state_digest;
        if identity != original
            || policy.request.state_digest != required_state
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
            policy_state,
        })
    }
}

/// A completion check cannot encode a new input, admit work or dispatch.
struct CommittedOnlyEncoder;
impl CellInputEncoderV1 for CommittedOnlyEncoder {
    fn encode(
        &self,
        _: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Err(CellExecutionError::InferenceNotAdmitted)
    }
}
