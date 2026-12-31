//! The same external row enters the actual dual-gated, writable Cell owner.
//! No publication, adoption or effect permission is manufactured here.
use codex_hepta_agentd::{CellHeadObservationHostV1, CellHeadObservedProposalV1,
    CellHeadObservedTrainingV1, CellHeadPublicationSourceV1, ExternalReplayMcpTurnV1,
    native_cell_request_bytes_profile_v1};
use codex_hepta_memory::{CognitiveStore, SharedExperiencePurposeV1};
use codex_hepta_neuron::{CellDefinitionV1, CellHeadUpdateAttemptCostV1, CellKernelV1,
    CellStateOwnerV1, CellUpdateOutcomeV1, CellUpdateRequestV1, ExternalMcpParseAttemptV1,
    PreparedCellHeadUpdateV1, TrajectoryHeadBatchV1};
use codex_hepta_types::{AuthorityPosture, Digest32};
use crate::native_app_server::NativeCellEncoderAttemptV1;
use super::{E, ExternalMcpCellObservationV1, unix_seconds};

#[path = "external_mcp_cell_adoption.rs"]
mod adoption;
pub use adoption::{ExternalMcpAdoptedCellHeadV1, ExternalMcpCellAdoptionErrorV1};

pub struct ExternalMcpCellProposalV1 {
    replay: ExternalReplayMcpTurnV1,
    proposal: CellHeadObservedProposalV1,
    trajectories: TrajectoryHeadBatchV1,
    parse_attempt: ExternalMcpParseAttemptV1,
    encoder_attempt: NativeCellEncoderAttemptV1,
}
impl ExternalMcpCellObservationV1 {
    pub async fn propose<K: CellKernelV1, O: CellStateOwnerV1<K>>(&self,
        source_owner: &CognitiveStore, host: &mut CellHeadObservationHostV1<'_>,
        definition: &CellDefinitionV1<K>, state_owner: &O, request: &CellUpdateRequestV1)
        -> Result<ExternalMcpCellProposalV1, E>
    {
        let config = host.config();
        if !host.requires_dual_q24()
            || config.encoder_input_profile_digest != native_cell_request_bytes_profile_v1()
            || config.consumer != *self.source_use().consumer() || request.scope != config.scope
            || request.dataset_digest != self.batch.digest() || request.dataset_bytes != self.source_bytes
            || !matches!(self.source_use().purpose(), SharedExperiencePurposeV1::Replay {
                parameter_scope, artifact_consumer,
            } if parameter_scope == &config.replay_parameter_scope
                && artifact_consumer == config.consumer.agent_id())
        {
            return Err(E::AfterEncoder { cost: self.encoder_attempt.clone(),
                source: Box::new(E::Binding("external original row, dual gates and configured learning scope"))
            }.with_parse(&self.parse_attempt));
        }
        let proposal = host.propose(source_owner, self.source_use(), CellHeadObservedTrainingV1 {
            definition, state_owner, request, features: &self.features, trajectories: &self.batch,
        }).await.map_err(|source| E::AfterEncoder { cost: self.encoder_attempt.clone(),
            source: Box::new(E::Proposal(source)) }.with_parse(&self.parse_attempt))?;
        Ok(ExternalMcpCellProposalV1 { replay: self.replay.clone(), proposal,
            trajectories: self.batch.clone(), parse_attempt: self.parse_attempt.clone(),
            encoder_attempt: self.encoder_attempt.clone() })
    }
}
impl ExternalMcpCellProposalV1 {
    pub fn outcome(&self) -> &CellUpdateOutcomeV1 { self.proposal.outcome() }
    pub fn prepared(&self) -> Option<&PreparedCellHeadUpdateV1> { self.proposal.prepared() }
    pub fn trajectories(&self) -> &TrajectoryHeadBatchV1 { &self.trajectories }
    /// Original historical work, never credited again for a proposal retry.
    pub fn parse_attempt(&self) -> &ExternalMcpParseAttemptV1 { &self.parse_attempt }
    pub fn encoder_attempt(&self) -> &NativeCellEncoderAttemptV1 { &self.encoder_attempt }
    pub fn update_cost(&self) -> Option<&CellHeadUpdateAttemptCostV1> { self.proposal.update_cost() }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
    pub fn publication_source(&self) -> CellHeadPublicationSourceV1 {
        CellHeadPublicationSourceV1 {
            dataset_digest: self.trajectories.digest(), source_use_digest: Digest32::of_parts(&[
                b"hepta.external-mcp.original-replay-use.v1\0", self.replay.binding_digest().as_array(),
                self.trajectories.digest().as_array(),
            ]),
        }
    }
    pub async fn revalidate_source(&self, owner: &CognitiveStore) -> Result<(), E> {
        self.replay.read_observation(owner).await?;
        self.replay.source_use().revalidate_time_window(unix_seconds()?)?;
        Ok(())
    }
}
