//! Actual published heads, complete bundle readback and the existing selector.
use codex_hepta_learning_artifacts::{ArtifactSelectionVerifierV1, CasArtifactRefV1,
    CellParameterBundleOwnerV1, CellParameterBundleV1, LearningArtifactOwnerService,
    SignedArtifactSelectionV1, ValidatedArtifactManifestV2,
    VerifiedCurrentArtifactViewV2, VerifiedCurrentRegistryViewV1};
use codex_hepta_neuron::{CellDefinitionAdoptionV1, CellHeadV1, PreparedCellHeadUpdateV1};
use codex_hepta_types::Digest32;
use crate::LoadedPublishedCellHeadV1;
use super::CellHeadAdoptionErrorV1 as E;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Binding {
    pub bundle_head: Digest32,
    pub bundle: CellParameterBundleV1,
    pub source: CellHeadV1,
    pub successor: CellHeadV1,
    pub source_manifest: ValidatedArtifactManifestV2,
    pub successor_manifest: ValidatedArtifactManifestV2,
    pub owner_trust: Digest32,
    pub storage_binding: Digest32,
    pub selection_trust: Digest32,
    pub selection_digest: Digest32,
}

/// Real opaque owner views retained only for the final fresh-time check.
/// Revalidation here does not reread CURRENT; capture does the actual reads.
pub(super) struct Readback {
    pub(super) registry: VerifiedCurrentRegistryViewV1,
    views: Vec<VerifiedCurrentArtifactViewV2>,
}
impl Readback {
    pub fn revalidate(
        &self,
        artifacts: &LearningArtifactOwnerService,
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        now: u64,
    ) -> Result<(), E> {
        artifacts.revalidate_current_registry_view(&self.registry, now)?;
        selection.0.verify(selection.1, &self.registry, now)?;
        for view in &self.views {
            artifacts.revalidate_current_artifact_view_v2(view, now)?;
        }
        Ok(())
    }
}

impl Binding {
    pub fn capture(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        heads: (&mut LoadedPublishedCellHeadV1, &mut LoadedPublishedCellHeadV1),
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        update: &PreparedCellHeadUpdateV1,
        now: u64,
    ) -> Result<(Self, Readback), E> {
        let bundle = bundles.current().ok_or(E::Binding("empty current bundle"))?;
        bundle.validate()?;
        let (source, source_manifest) = heads.0.with_current_head(artifacts, now,
            |head, _, manifest| (head.clone(), manifest.clone()))?;
        let (successor, successor_manifest) = heads.1.with_current_head(artifacts, now,
            |head, _, manifest| (head.clone(), manifest.clone()))?;
        let request = update.request();
        if bundle.identity.scope_digest != bundles.scope_digest()
            || bundle.identity.cell_id != *source.cell_id()
            || !matches_reference(&bundle.head.artifact, &source_manifest)
            || request.scope.cell_id != *source.cell_id()
            || request.base_bundle_digest != bundle.bundle_digest
            || request.from_generation != source.generation()
            || request.candidate_generation != successor.generation()
            || source.generation().get().checked_add(1) != Some(successor.generation().get())
            || update.candidate().declaration().source_head_digest != source.head_digest()
            || update.candidate().head() != &successor
            || successor_manifest.manifest.bytes_digest != update.receipt().candidate_artifact_digest
            || !successor_manifest.manifest.lineage_digests.contains(&update.binding_digest())
            || !successor_manifest.manifest.predecessor_ids.contains(&source_manifest.manifest.artifact_id)
        {
            return Err(E::Binding("actual original update, published heads and current bundle"));
        }
        update.candidate().declaration().contract.require_head(&source)
            .map_err(|_| E::Binding("original source contract"))?;
        let (readback, selection_digest) = current_components(artifacts, bundle,
            &successor_manifest, selection, now)?;
        let binding = Self {
            bundle_head: bundles.head_digest(), bundle: bundle.clone(), source, successor,
            source_manifest, successor_manifest,
            owner_trust: readback.registry.trust_digest(),
            storage_binding: readback.registry.receipt().binding,
            selection_trust: selection.0.trust_digest(), selection_digest,
        };
        Ok((binding, readback))
    }

    /// This first profile changes the head and resets state. The host supplies
    /// the complete, separately qualified successor calibration; it is never
    /// generated from a training score or a nonzero digest here.
    pub fn require_definitions(
        &self,
        adoption: &CellDefinitionAdoptionV1,
        successor_bundle: &CellParameterBundleV1,
        update: &PreparedCellHeadUpdateV1,
    ) -> Result<(), E> {
        let before = &adoption.predecessor;
        let after = &adoption.successor;
        let request = update.request();
        if adoption.expected.scope != request.scope
            || adoption.expected.source_frontier != request.source_frontier
            || before.bundle_digest != self.bundle.bundle_digest
            || before.state_schema_digest != self.bundle.state_schema_digest
            || before.cell_id != *self.source.cell_id()
            || before.runtime.generation != self.source.generation()
            || before.runtime.head_digest != self.source.head_digest()
            || before.runtime.weights_digest != self.source.head_digest()
            || before.runtime.encoder_digest != self.source.encoder_digest()
            || before.runtime.model_manifest_digest != self.source_manifest.manifest_digest
            || before.runtime.input_feature_dimension != self.source.input_width()
            || before.runtime.normalization_digest != update.candidate().declaration().contract.normalization_digest
        {
            return Err(E::Binding("actual admitted predecessor definition"));
        }
        let mut expected = before.clone();
        expected.bundle_digest = successor_bundle.bundle_digest;
        expected.state_schema_digest = successor_bundle.state_schema_digest;
        expected.native.generation = self.successor.generation();
        expected.native.model_digest = self.successor.head_digest();
        expected.runtime.generation = self.successor.generation();
        expected.runtime.head_digest = self.successor.head_digest();
        expected.runtime.weights_digest = self.successor.head_digest();
        expected.runtime.model_manifest_digest = self.successor_manifest.manifest_digest;
        expected.runtime.native_config_digest = expected.native.digest()
            .map_err(|_| E::Binding("successor numerical kernel"))?;
        expected.runtime.calibration = after.runtime.calibration.clone();
        if &expected != after {
            return Err(E::Binding("explicit head-only definition and unchanged host limits"));
        }
        // Both complete definitions pass the original sealed kernel/runtime
        // checks. Calibration authenticity remains the external admission owner.
        adoption.digest()?;
        Ok(())
    }
}

pub(super) fn current_components(
    artifacts: &LearningArtifactOwnerService,
    bundle: &CellParameterBundleV1,
    head: &ValidatedArtifactManifestV2,
    selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
    now: u64,
) -> Result<(Readback, Digest32), E> {
    bundle.validate()?;
    let registry = artifacts.current_registry_view(now)?;
    let selected = selection.0.verify(selection.1, &registry, now)?;
    if selected.artifact_id() != &head.manifest.artifact_id {
        return Err(E::Binding("independently selected head"));
    }
    let mut views = Vec::with_capacity(bundle.artifact_manifest.entries.len() + 1);
    for component in &bundle.artifact_manifest.entries {
        let view = artifacts.current_artifact_view_v2(&component.artifact_id, now)?;
        if !matches_reference(component, view.manifest())
            || view.registry_receipt() != registry.receipt()
            || view.trust_digest() != registry.trust_digest()
        {
            return Err(E::Binding("complete current component view"));
        }
        views.push(view);
    }
    let current = artifacts.current_artifact_view_v2(&head.manifest.artifact_id, now)?;
    if current.manifest() != head
        || current.registry_receipt() != registry.receipt()
        || current.trust_digest() != registry.trust_digest()
    {
        return Err(E::Binding("selected full head view"));
    }
    views.push(current);
    let result = Readback { registry, views };
    result.revalidate(artifacts, selection, now)?;
    Ok((result, selected.selection_digest()))
}

pub(super) fn matches_reference(reference: &CasArtifactRefV1, manifest: &ValidatedArtifactManifestV2) -> bool {
    reference.artifact_id == manifest.manifest.artifact_id
        && reference.content_digest == manifest.manifest.bytes_digest
        && reference.manifest_digest == manifest.manifest_digest
        && reference.compatibility_digest == manifest.manifest.compatibility_digest
        && reference.encoded_size_bytes == manifest.manifest.encoded_size_bytes
}

