//! Authenticated replay of retained parameter proposal records.

use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_plasticity::DurableProposalRegistryError;

use super::AnchoredPlasticityWriterV1;
use super::ParameterPlasticityProductErrorV1;
use super::ParameterPlasticityProductReceiptV1;
use super::ParameterPlasticityProductRequestV1;
use super::PlasticityAnchorCommitterV1;
use super::PlasticityWriterStateV1;
use super::propose_authenticated_parameter_plasticity_v1;

/// Revalidate an existing proposal through the complete current product boundary.
///
/// This requires the proposal identity to remain in the healthy, host-owned
/// registry. The original signed request must still pass current trust, validity,
/// coverage, independent evaluation and admission checks. Missing history is
/// rejected instead of being recreated through the normal append path.
///
/// A successful replay recommits the current registry anchor through the existing
/// anchor sink. The returned registry receipt identifies the original frame;
/// `committed_registry_anchor` may describe later retained records. This does not
/// replace a caller's separately retained terminal-identity or rollback proof.
pub fn replay_authenticated_parameter_plasticity_v1(
    request: ParameterPlasticityProductRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AnchoredPlasticityWriterV1,
    anchor_committer: &mut impl PlasticityAnchorCommitterV1,
    now: u64,
) -> Result<ParameterPlasticityProductReceiptV1, ParameterPlasticityProductErrorV1> {
    if writer.state() != PlasticityWriterStateV1::Healthy {
        return Err(DurableProposalRegistryError::Poisoned.into());
    }
    if writer
        .registry
        .get_v2_by_proposal_id(&request.proposal_id)?
        .is_none()
    {
        return Err(ParameterPlasticityProductErrorV1::Binding(
            "retained proposal missing",
        ));
    }

    // The same exclusive writer borrow spans admission and native append.
    // An existing proposal identity can only match or conflict; it cannot insert.
    propose_authenticated_parameter_plasticity_v1(request, verifier, writer, anchor_committer, now)
}
