//! Concrete borrowed actual-owner context, also usable by Native without a new
//! Worker-to-Artifact crate dependency. No trait or substitute owner is added.
use codex_hepta_learning_artifacts::{ArtifactSelectionVerifierV1, CellParameterBundleOwnerV1,
    LearningArtifactOwnerService, SignedArtifactSelectionV1};
use codex_hepta_memory::{CognitiveStore, SharedExperienceUseV1};
use codex_hepta_neuron::{CellDefinitionAdoptionV1, CellPartitionOwnerV1, PreparedCellHeadUpdateV1};
use crate::{CellHeadPublicationSourceV1, LoadedPublishedCellHeadV1};
use super::{CellHeadAdoptionAdmissionV1, CellHeadAdoptionErrorV1, CellHeadAdoptionReceiptV1,
    PreparedPublishedCellHeadAdoptionV1};

/// The trusted host explicitly lends its existing mutable owners and actual
/// selected heads. These local borrows are not locks on Memory or artifact files.
pub struct PublishedCellHeadAdoptionOwnerV1<'a> {
    plan: &'a PreparedPublishedCellHeadAdoptionV1,
    artifacts: &'a LearningArtifactOwnerService,
    owners: (&'a mut CellParameterBundleOwnerV1, &'a mut CellPartitionOwnerV1),
    heads: (&'a mut LoadedPublishedCellHeadV1, &'a mut LoadedPublishedCellHeadV1),
    selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
    transition: &'a CellDefinitionAdoptionV1,
}
impl PreparedPublishedCellHeadAdoptionV1 {
    pub fn bind_owners<'a>(
        &'a self,
        artifacts: &'a LearningArtifactOwnerService,
        owners: (&'a mut CellParameterBundleOwnerV1, &'a mut CellPartitionOwnerV1),
        heads: (&'a mut LoadedPublishedCellHeadV1, &'a mut LoadedPublishedCellHeadV1),
        selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
        transition: &'a CellDefinitionAdoptionV1,
    ) -> PublishedCellHeadAdoptionOwnerV1<'a> {
        PublishedCellHeadAdoptionOwnerV1 {
            plan: self, artifacts, owners, heads, selection, transition,
        }
    }
}
impl PublishedCellHeadAdoptionOwnerV1<'_> {
    pub fn prepared_update(&self) -> &PreparedCellHeadUpdateV1 { &self.plan.update }

    /// Joins the actual publication lineage with a source adapter's original
    /// non-authorizing source binding. Live permission is checked separately.
    pub fn require_publication_source(
        &self,
        source: &CellHeadPublicationSourceV1,
    ) -> Result<(), CellHeadAdoptionErrorV1> {
        let manifest = &self.plan.binding.successor_manifest.manifest;
        if source.dataset_digest != self.plan.update.request().dataset_digest
            || !manifest.source_dataset_digests.contains(&source.dataset_digest)
            || !manifest.lineage_digests.contains(&source.binding_digest())
        {
            return Err(CellHeadAdoptionErrorV1::Binding("original source publication lineage"));
        }
        Ok(())
    }

    /// Native callers use their sealed proposal's original source capability.
    /// Other trusted hosts must separately admit the exact dataset/source join.
    pub async fn adopt(
        &mut self,
        source_owner: &CognitiveStore,
        source_use: &SharedExperienceUseV1,
    ) -> Result<CellHeadAdoptionReceiptV1, CellHeadAdoptionErrorV1> {
        self.plan.adopt(
            self.artifacts,
            (&mut *self.owners.0, &mut *self.owners.1),
            (&mut *self.heads.0, &mut *self.heads.1),
            self.selection,
            CellHeadAdoptionAdmissionV1 { transition: self.transition, source_owner, source_use },
        ).await
    }

    /// Rechecks the actual installed owners after a later source read. An error
    /// here does not undo the already acknowledged adoption.
    pub fn revalidate_current(
        &mut self,
        receipt: &CellHeadAdoptionReceiptV1,
    ) -> Result<(), CellHeadAdoptionErrorV1> {
        receipt.current_use(
            (self.artifacts, &*self.owners.0, &*self.owners.1),
            &mut *self.heads.1,
            self.selection,
        ).revalidate()
    }
}
