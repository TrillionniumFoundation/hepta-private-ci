//! Native dense candidate training and advisory consumption under shared Replay.
//! The source projection preserves its source-asserted input origin. This host
//! neither selects a live release nor translates action logits into Neuron drive.
//! Deadlines are checked at stage boundaries; external execution owners retain
//! hard cancellation and process memory/CPU enforcement.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadFitSampleV1;
use codex_hepta_neuron::CellHeadRetentionAnchorV1;
use codex_hepta_neuron::CellHeadRetentionSampleV1;
use codex_hepta_neuron::CellHeadUpdateDatasetV1;
use codex_hepta_neuron::CellHeadUpdateLearnerV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellOwnerSnapshotV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateCandidateV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::propose_cell_update;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::FrozenSharedDenseSourceV1;
use crate::SharedDenseRowRoleV1;
use crate::SharedDenseSourceError;
use crate::freeze_shared_dense_source_v1;

#[path = "shared_dense_cell_training.rs"]
mod training;
pub use training::SharedDenseTrainingSessionV1;

#[derive(Clone, Debug, thiserror::Error)]
pub enum SharedDenseCellError {
    #[error("source projection: {0}")]
    Source(Arc<SharedDenseSourceError>),
    #[error("native Cell: {0}")]
    Cell(#[from] CellExecutionError),
    #[error("shared dense consumer binding: {0}")]
    Binding(&'static str),
}
impl From<SharedDenseSourceError> for SharedDenseCellError {
    fn from(value: SharedDenseSourceError) -> Self {
        Self::Source(Arc::new(value))
    }
}

#[derive(Clone, Debug)]
pub struct SharedDenseUpdateAdmissionV1 {
    pub proposal_id: StableId,
    pub candidate_id: StableId,
    pub parent_artifact_id: StableId,
    pub scope: CellScopeV1,
    pub definition: CellDefinitionV1,
    pub parent: CellHeadArtifactV1,
    pub optimizer: CellHeadUpdatePlanV1,
    pub update_budget: CellUpdateBudgetV1,
    pub maximum_encoder_forwards: u64,
    /// Includes source validation, encoding, construction and fitting. The
    /// elapsed refusal gate does not interrupt a running driver or solver.
    pub maximum_host_elapsed_micros: u64,
}

#[derive(Clone, Debug)]
pub struct SharedDenseCandidateV1 {
    source: FrozenSharedDenseSourceV1,
    artifact: CellHeadArtifactV1,
    manifest: ArtifactManifest,
    proposal: CellUpdateCandidateV1,
    encoder_forwards: u64,
    host_elapsed_micros: u64,
}
impl SharedDenseCandidateV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        &self.artifact
    }
    pub fn manifest(&self) -> &ArtifactManifest {
        &self.manifest
    }
    pub fn proposal(&self) -> &CellUpdateCandidateV1 {
        &self.proposal
    }
    pub fn encoder_forwards(&self) -> u64 {
        self.encoder_forwards
    }
    pub fn host_elapsed_micros(&self) -> u64 {
        self.host_elapsed_micros
    }
    pub fn input_origin(&self) -> crate::SharedDenseInputOriginV1 {
        self.source.input_origin()
    }
}

#[derive(Clone)]
pub struct AgentdSharedDenseReplayHostV1 {
    source: Arc<CognitiveStore>,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    cell_id: StableId,
}

impl AgentdSharedDenseReplayHostV1 {
    pub fn new(
        source: Arc<CognitiveStore>,
        consumer: FederationConsumerAccess,
        cell_id: StableId,
    ) -> Self {
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: shared_dense_parameter_scope_v1(&cell_id),
            artifact_consumer: consumer.agent_id().clone(),
        };
        Self {
            source,
            consumer,
            purpose,
            cell_id,
        }
    }
}

/// Exact parameter target for this native family and Cell identity. It cannot
/// authorize a different Cell, the encoder, or a global/base-model update.
pub fn shared_dense_parameter_scope_v1(cell_id: &StableId) -> String {
    let target = Digest32::of_parts(&[
        b"hepta.shared-dense.parameter-scope.v1",
        codex_hepta_neuron::CELL_HEAD_ARTIFACT_PROFILE_V1.as_bytes(),
        cell_id.as_str().as_bytes(),
    ]);
    format!("dense-cell:{target}")
}

fn check_elapsed(started: Instant, maximum: u64) -> Result<(), SharedDenseCellError> {
    if started.elapsed().as_micros() > u128::from(maximum) {
        Err(CellExecutionError::DeadlineExceeded.into())
    } else {
        Ok(())
    }
}
