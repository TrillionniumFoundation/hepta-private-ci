//! First-hop ridge fitting from actual Memory Replay and Ledger owners.
//! A candidate is advisory and DENY_ALL. Selection and FinalUse stay separate.
//!
//! Direct-owner library calls use the supplied fixed `now` for Ledger/artifact
//! checks; Memory reads current owner state. A native actor composition must
//! resample its clock around I/O and use short Ledger callbacks. These methods
//! do not prevent a caller from holding its own external mutex guard.

use codex_hepta_intelligence::CellRidgeArtifactPinV2;
use codex_hepta_intelligence::CellRidgeArtifactV2;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_neuron::propose_cell_update;

use crate::AgentdSharedReplayHostV1;
use crate::NumericObservationRidgeProfileV1;
use crate::PreparedSharedRidgeInputV1;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_source::SharedRidgeSourceV1;

/// Claims checked against the fixed producer, actual Cell state and artifact
/// owners. This is a fit plan, not an authorization or replacement owner.
pub struct SharedRidgeFitPlanV1 {
    pub definition: CellDefinitionV1,
    pub update: CellUpdateRequestV1,
    pub parent_manifest: ValidatedArtifactManifestV2,
}

/// The source and original signed relations remain private and immutable.
pub struct SharedRidgeCandidateV1 {
    pub(crate) source: SharedRidgeSourceV1,
    pub(crate) definition: CellDefinitionV1,
    pub(crate) artifact: CellRidgeArtifactV2,
}

impl SharedRidgeCandidateV1 {
    pub fn pin(&self) -> &CellRidgeArtifactPinV2 {
        self.artifact.pin()
    }

    pub fn payload(&self) -> &[u8] {
        self.artifact.payload()
    }
}

impl AgentdSharedReplayHostV1 {
    /// Revalidate both real owners around the native fitter and retain only a
    /// Candidate/DENY_ALL proposal from the existing Cell update path. This first
    /// version rejects trained parents instead of dropping inherited Replay uses.
    pub async fn fit_ridge(
        &self,
        prepared: PreparedSharedRidgeInputV1,
        ledger: &LedgerWriter,
        cell_owner: &impl CellStateOwnerV1,
        plan: SharedRidgeFitPlanV1,
        now: u64,
    ) -> Result<SharedRidgeCandidateV1, SharedRidgeCellErrorV1> {
        self.revalidate_ridge_source(&prepared.source, ledger, now)
            .await?;
        validate_initial_parent(
            &prepared.prior,
            &prepared.source.profile,
            &plan.parent_manifest,
            now,
        )?;
        if plan.update.scope.agent_id.as_str()
            != prepared.source.original.consumer().agent_id().as_str()
        {
            return Err(SharedRidgeCellErrorV1::Binding("Cell Replay consumer"));
        }
        if plan.update.source_frontier != prepared.source_frontier() {
            return Err(SharedRidgeCellErrorV1::Binding("Cell source frontier"));
        }
        let mut learner = CellHeadRidgeLearnerV1::new(
            &plan.definition,
            &prepared.prior,
            &prepared.statistics,
            prepared.source.profile.regularization_q24(),
        )?;
        let outcome =
            propose_cell_update(&plan.definition, cell_owner, &mut learner, &plan.update)?;
        self.revalidate_ridge_source(&prepared.source, ledger, now)
            .await?;
        if outcome == CellUpdateOutcomeV1::NoUpdate {
            return Err(SharedRidgeCellErrorV1::NoUpdate);
        }
        let artifact = CellRidgeArtifactV2::from_learner(
            &learner,
            &plan.update,
            plan.parent_manifest,
            prepared.source.row_sources.clone(),
        )?;
        Ok(SharedRidgeCandidateV1 {
            source: prepared.source,
            definition: plan.definition,
            artifact,
        })
    }
}

pub(crate) fn validate_initial_parent(
    prior: &CellHeadV1,
    profile: &NumericObservationRidgeProfileV1,
    parent: &ValidatedArtifactManifestV2,
    now: u64,
) -> Result<(), SharedRidgeCellErrorV1> {
    let manifest = &parent.manifest;
    if *prior != profile.prior_head()?
        || validate_artifact_manifest_v2(manifest.clone(), now)? != *parent
        || manifest.kind != ArtifactKind::Parameters
        || manifest.generation != prior.generation()
        || manifest.provenance_mode != ProvenanceModeV1::DatasetIndependent
        || !manifest.source_dataset_digests.is_empty()
        || !manifest.predecessor_ids.is_empty()
        || manifest.rollback_predecessor.is_some()
        || manifest.bytes_digest != prior.head_digest()
        || manifest.encoded_size_bytes != encode_cell_head_payload_v1(prior).len() as u64
        || manifest.schema_profile_digest
            != codex_hepta_types::Digest32::of_bytes(b"hepta.neuron.cell-head.v1")
        || manifest.normalization_digest != profile.normalization_digest()
    {
        return Err(SharedRidgeCellErrorV1::Binding("fixed initial parent"));
    }
    Ok(())
}
