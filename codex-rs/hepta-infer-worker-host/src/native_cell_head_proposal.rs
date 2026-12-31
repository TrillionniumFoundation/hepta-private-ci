//! Native opaque observation enters the existing real Cell update owner path.
//! No candidate is installed, published, qualified, or granted effect authority.
use codex_hepta_agentd::CellHeadObservationHostV1;
use codex_hepta_agentd::CellHeadObservedProposalV1;
use codex_hepta_agentd::CellHeadObservedTrainingV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadUpdateAttemptCostV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::PreparedCellHeadUpdateV1;
use codex_hepta_neuron::NativeMcpProjectionAttemptV1;
use codex_hepta_neuron::TrajectoryHeadBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::E;
use super::NativeCellEncoderAttemptV1;
use super::NativeReplayCellObservationV1;
use super::native_cell_request_bytes_profile_v1;
use super::super::NativeReplayTurnV1;

#[path = "native_cell_head_adoption.rs"]
mod adoption;
pub use adoption::NativeAdoptedCellHeadV1;
pub use adoption::NativeCellHeadAdoptionErrorV1;

pub struct NativeReplayCellProposalV1 {
    replay: NativeReplayTurnV1,
    proposal: CellHeadObservedProposalV1,
    trajectories: TrajectoryHeadBatchV1,
    encoder_attempt: NativeCellEncoderAttemptV1,
    projection_attempt: Option<NativeMcpProjectionAttemptV1>,
}

impl NativeReplayCellObservationV1 {
    /// The exact original source remains independently granted. The host must
    /// hold the real current artifact/semantic/bundle and writable Cell owner.
    /// Unknown or denied updates return failures with work already incurred.
    pub async fn propose<K: CellKernelV1, O: CellStateOwnerV1<K>>(
        &self,
        source_owner: &CognitiveStore,
        host: &mut CellHeadObservationHostV1<'_>,
        definition: &CellDefinitionV1<K>,
        state_owner: &O,
        request: &CellUpdateRequestV1,
    ) -> Result<NativeReplayCellProposalV1, E> {
        let config = host.config();
        if config.encoder_input_profile_digest != native_cell_request_bytes_profile_v1()
            || config.consumer != *self.source_use().consumer()
            || request.scope != config.scope
            || request.dataset_digest != self.batch.digest()
            || request.dataset_bytes != self.source_bytes
            || !matches!(self.source_use().purpose(), SharedExperiencePurposeV1::Replay {
                parameter_scope, artifact_consumer,
            } if parameter_scope == &config.replay_parameter_scope
                && artifact_consumer == config.consumer.agent_id())
        {
            return Err(E::AfterEncoder {
                cost: self.encoder_attempt.clone(),
                source: Box::new(E::Binding("original observation and configured learning scope")),
            }.with_projection_attempt(self.projection_attempt.as_ref()));
        }
        // The source owner performs both real-time and actual policy/revision
        // revalidation. Its result does not replace the writable Cell owner.
        let proposal = host.propose(source_owner, self.source_use(), CellHeadObservedTrainingV1 {
            definition, state_owner, request, features: &self.features, trajectories: &self.batch,
        }).await.map_err(|source| E::AfterEncoder {
            cost: self.encoder_attempt.clone(), source: Box::new(E::Proposal(source)),
        }.with_projection_attempt(self.projection_attempt.as_ref()))?;
        Ok(NativeReplayCellProposalV1 {
            replay: self.replay.clone(),
            proposal,
            trajectories: self.batch.clone(),
            encoder_attempt: self.encoder_attempt.clone(),
            projection_attempt: self.projection_attempt.clone(),
        })
    }
}

impl NativeReplayCellProposalV1 {
    pub fn outcome(&self) -> &CellUpdateOutcomeV1 { self.proposal.outcome() }
    pub fn prepared(&self) -> Option<&PreparedCellHeadUpdateV1> { self.proposal.prepared() }
    pub fn trajectories(&self) -> &TrajectoryHeadBatchV1 { &self.trajectories }
    pub fn encoder_attempt(&self) -> &NativeCellEncoderAttemptV1 { &self.encoder_attempt }
    /// Original parsing attempt retained for lineage, not a new parse on retry.
    pub fn projection_attempt(&self) -> Option<&NativeMcpProjectionAttemptV1> {
        self.projection_attempt.as_ref()
    }
    pub fn update_cost(&self) -> Option<&CellHeadUpdateAttemptCostV1> {
        self.proposal.update_cost()
    }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    /// Exact non-authorizing lineage for the existing publication adapter.
    /// Neither this metadata nor the retained candidate grants publication or
    /// adoption. Revalidate the source immediately before every later use.
    pub fn publication_source(&self) -> CellHeadPublicationSourceV1 {
        CellHeadPublicationSourceV1 {
            dataset_digest: self.trajectories.digest(),
            source_use_digest: Digest32::of_parts(&[
                b"hepta.native-cell.original-replay-use.v1\0",
                self.replay.binding_digest().as_array(),
                self.trajectories.digest().as_array(),
            ]),
        }
    }

    pub async fn revalidate_source(&self, owner: &CognitiveStore) -> Result<(), E> {
        owner.revalidate_shared_experience(self.replay.source_use()).await?;
        self.replay.source_use().revalidate_time_window(super::binding::unix_seconds()?)?;
        Ok(())
    }
}
