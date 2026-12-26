//! Current-owner admission for replay of retained parameter proposals.

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::replay_authenticated_parameter_plasticity_v1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;

use super::AgentdPlasticityAnchorStoreV1;
use super::AgentdPlasticityHostErrorV1;
use super::AgentdPlasticityOwnersV1;
use super::resolve_current_parameter_admission;

/// Replay retained proposal history after resolving the current owner frontier.
///
/// Replays retain the same current artifact eligibility, durable ledger frontier,
/// owner-evidence policy and Observer binding required for a new proposal. This
/// entry point does not start a runtime or grant selection or activation authority.
pub fn replay_agentd_plasticity_v1(
    mut request: ParameterPlasticityProductRequestV1,
    owners: AgentdPlasticityOwnersV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AnchoredPlasticityWriterV1,
    anchor_store: &mut AgentdPlasticityAnchorStoreV1,
    now: u64,
) -> Result<ParameterPlasticityProductReceiptV1, AgentdPlasticityHostErrorV1> {
    request.admission = resolve_current_parameter_admission(&request, owners, now)?;
    replay_authenticated_parameter_plasticity_v1(request, verifier, writer, anchor_store, now)
        .map_err(Into::into)
}
