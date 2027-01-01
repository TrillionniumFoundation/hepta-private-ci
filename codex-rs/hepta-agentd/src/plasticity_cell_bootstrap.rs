//! Reconstruct the dynamic resolver from an original Cell action and its owners.
//!
//! This is the Cell branch called by the process bootstrap. The independent
//! NDU projection and artifact registry are supplied by their existing loaders.

use std::sync::Arc;
use std::sync::RwLock;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_ndu::NduProjectionJournalV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::cell_descriptor::CellSparseHistoryDescriptorV1;
use crate::plasticity_owner_evidence::PlasticityDynamicOwnerEvidenceResolverV1;
use crate::plasticity_owner_evidence::PlasticityDynamicSignalBindingV1;

pub(super) struct CellDynamicOwnerInputsV1<'a> {
    pub agent_id: &'a AgentId,
    pub objective: Digest32,
    pub subject: Digest32,
    pub ndu_owner: StableId,
    pub ndu: Arc<RwLock<NduProjectionJournalV1>>,
    pub modulators: Vec<FixedQ32>,
    pub artifacts: ArtifactRegistry,
    pub broadcast: StableId,
    pub bindings: Vec<PlasticityDynamicSignalBindingV1>,
    pub observed_at: u64,
    pub expires_at: u64,
}

pub(super) fn open_cell_history(
    descriptor: &CellSparseHistoryDescriptorV1,
    inputs: CellDynamicOwnerInputsV1<'_>,
) -> Result<PlasticityDynamicOwnerEvidenceResolverV1, String> {
    let agent_id = StableId::new(inputs.agent_id.as_str().to_string())
        .map_err(|error| format!("invalid Cell source agent: {error}"))?;
    let source = descriptor.recover(&agent_id)?;
    if source.observation.objective_digest() != inputs.objective
        || source.observation.action_subject_digest() != inputs.subject
    {
        return Err(
            "Cell action objective or NDU subject does not match the original owner".into(),
        );
    }
    PlasticityDynamicOwnerEvidenceResolverV1::new_with_cell_history(
        inputs.ndu_owner,
        descriptor.owner_id().clone(),
        inputs.ndu,
        inputs.modulators,
        source.owner,
        source.query,
        inputs.artifacts,
        inputs.broadcast,
        inputs.bindings,
        inputs.observed_at,
        inputs.expires_at,
    )
    .map_err(|error| format!("invalid Cell dynamic owner evidence: {error}"))
}
