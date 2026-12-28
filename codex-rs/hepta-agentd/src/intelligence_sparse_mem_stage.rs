//! One capture and borrowed pre/post scoring checks; no dispatch or recovery.

use super::AgentdCommittedSparseMemFeaturesV1;
use super::AgentdSparseMemCellStageV1;
use super::AgentdSparseMemClockSampleV1;
use super::AgentdSparseMemReadUseV1;
use super::AgentdSparseMemScoringPortV1;
use super::AgentdSparseMemStageCompletionV1;
use super::cell_failure;
use super::failure;
use super::feature_digest;
use super::read_use::ReadWindow;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellOwnerJournalV1;

/// Holds the original locked CJ04 owner throughout scoring. A host must resolve
/// incomplete production work before installing this read-only stage. Other
/// writers serialize on that lock; this is not a cross-cell commit transaction.
pub struct AgentdSparseMemReadStageV1<W: AnchorWitnessStore, K, S> {
    journal: CellOwnerJournalV1<W>,
    read_use: AgentdSparseMemReadUseV1,
    clock: K,
    scorer: S,
}

impl<W: AnchorWitnessStore, K, S> AgentdSparseMemReadStageV1<W, K, S> {
    /// Construct a stage without reading owner state, files, witness or clock.
    pub fn new(
        journal: CellOwnerJournalV1<W>,
        read_use: AgentdSparseMemReadUseV1,
        clock: K,
        scorer: S,
    ) -> Self {
        Self {
            journal,
            read_use,
            clock,
            scorer,
        }
    }
}

impl<W, K, S> AgentdSparseMemCellStageV1 for AgentdSparseMemReadStageV1<W, K, S>
where
    W: AnchorWitnessStore + Send,
    K: FnMut() -> AgentdSparseMemClockSampleV1 + Send,
    S: AgentdSparseMemScoringPortV1,
{
    fn read_use(&self) -> &AgentdSparseMemReadUseV1 {
        &self.read_use
    }

    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
    ) -> Result<AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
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
    ) -> Result<AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
        execution.drive(async {
            self.read_use.require_binding(input, &template)?;
            let mut window = ReadWindow::start(input, &self.read_use, &mut self.clock)?;
            let readset = self
                .journal
                .witnessed_sparse_mem_readset(&self.read_use.query)
                .map_err(cell_failure)?;
            let state_digest = readset.state_digest().map_err(cell_failure)?;
            let read_use_digest = self.read_use.identity_digest();
            let template_digest =
                canonical_calibrated_request_digest_v1(&template).map_err(|_| {
                    failure("Sparse/MEM template", CanonicalPortFailureClassV1::Rejected)
                })?;
            let features = AgentdCommittedSparseMemFeaturesV1 {
                feature_snapshot_digest: feature_digest(input, state_digest, read_use_digest),
                readset,
                state_digest,
                read_use_digest,
                template_digest,
            };
            let original = template.clone();
            window.observe((self.clock)())?;
            self.journal
                .require_sparse_mem_readset_current(&self.read_use.query, &features.readset)
                .map_err(cell_failure)?;
            window.observe((self.clock)())?;
            let required_state = policy_state
                .required_state(features.state_digest, features.feature_snapshot_digest)?;
            let policy = self
                .scorer
                .score_committed_v2(&features, template, policy_state)?;
            window.observe((self.clock)())?;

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
                || policy.product.scoring.feature_snapshot_digest
                    != features.feature_snapshot_digest
                || canonical_runtime_commitment_payload_v2(
                    &policy.request,
                    &policy.product.profile,
                    &policy.product.scoring,
                    &policy.product.assignment,
                )
                .is_err()
            {
                return Err(failure(
                    "Sparse/MEM scoring binding",
                    CanonicalPortFailureClassV1::Rejected,
                ));
            }
            self.journal
                .require_sparse_mem_readset_current(&self.read_use.query, &features.readset)
                .map_err(cell_failure)?;
            window.observe((self.clock)())?;
            Ok(AgentdSparseMemStageCompletionV1 {
                features,
                policy,
                template_digest,
                expires_at: window.expires_at,
                policy_state,
            })
        })
    }
}
