//! Checked post-commit scoring under the unchanged canonical policy contract.

use super::AgentdCommittedMemFeaturesV1;
use super::AgentdMemCellScoringPortV1;
use super::AgentdMemCellStageCompletionV1;
use super::AgentdMemClockSampleV1;
use super::failure;
use super::feature_digest;
use super::operation::OriginalWindow;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_neuron::CellMemWitnessedCheckpointV1;

pub(super) fn score(
    input: &CanonicalPortInputV1,
    template: CalibratedDecisionRequestV1,
    checkpoint: CellMemWitnessedCheckpointV1,
    mut window: OriginalWindow,
    clock: &mut impl FnMut() -> AgentdMemClockSampleV1,
    scorer: &mut impl AgentdMemCellScoringPortV1,
    policy_state: crate::AgentdCellPolicyStateBindingV2,
) -> Result<AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
    window.observe(clock())?;
    let template_digest = canonical_calibrated_request_digest_v1(&template)
        .map_err(|_| failure("MEM template", CanonicalPortFailureClassV1::Rejected))?;
    let features = AgentdCommittedMemFeaturesV1 {
        feature_snapshot_digest: feature_digest(input, &checkpoint),
        checkpoint,
    };
    let original = template.clone();
    let required_state = policy_state.required_state(
        features.checkpoint.partition_snapshot.checkpoint.digest(),
        features.feature_snapshot_digest,
    )?;
    let policy = scorer.score_committed_v2(&features, template, policy_state)?;
    window.observe(clock())?;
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
            "post-commit MEM scoring binding",
            CanonicalPortFailureClassV1::Rejected,
        ));
    }
    Ok(AgentdMemCellStageCompletionV1 {
        features,
        policy,
        template_digest,
        expires_at: window.expires_at,
        policy_state,
    })
}
