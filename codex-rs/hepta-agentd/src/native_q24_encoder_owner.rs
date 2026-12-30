//! Two actual selected immutable payloads with full owner/current revalidation.
//! A session borrows the host's current trust configuration. The host serializes
//! reconfiguration; signatures permit loading only, never physical execution.
use std::fs::File;
use codex_hepta_learning_artifacts::{ArtifactSelectionVerifierV1, CellParameterBundleOwnerV1,
    LearningArtifactOwnerService, PinnedCandidateLoadError, RevalidatingCandidate,
    SignedArtifactSelectionV1, ValidatedArtifactManifestV2, VerifiedCurrentArtifactViewV2,
    VerifiedCurrentRegistryViewV1,
    load_pinned_candidate_v2};
use codex_hepta_types::{AuthorityPosture, Digest32};
use crate::LoadedPublishedCellHeadV1;
use super::{MAX_BYTES, NativeQ24AffineRoleV1, NativeQ24AffineV1, NativeQ24EncoderBindingV1,
    NativeQ24EncoderArtifactErrorV1 as E, native_q24_affine_schema_v1};

#[derive(Clone, Copy)]
pub struct NativeQ24EncoderSelectionsV1<'a> {
    pub base: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
    pub adapter: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
}

impl NativeQ24EncoderSelectionsV1<'_> {
    fn claims(&self) -> [Digest32; 2] {
        [Digest32::of_bytes(&self.base.1.signing_bytes()),
            Digest32::of_bytes(&self.adapter.1.signing_bytes())]
    }
    fn trusts(&self) -> [Digest32; 2] {
        [self.base.0.trust_digest(), self.adapter.0.trust_digest()]
    }
}

/// A snapshot of actual loaded numbers, not current authorization. The physical
/// driver still holds the live session and independently signed FinalUse owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeQ24EncoderMaterialV1 {
    base: NativeQ24AffineV1,
    adapter: NativeQ24AffineV1,
    binding: NativeQ24EncoderBindingV1,
}
impl NativeQ24EncoderMaterialV1 {
    pub fn base(&self) -> &NativeQ24AffineV1 { &self.base }
    pub fn adapter(&self) -> &NativeQ24AffineV1 { &self.adapter }
    pub fn binding(&self) -> &NativeQ24EncoderBindingV1 { &self.binding }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

pub struct LoadedNativeQ24EncoderV1 {
    material: NativeQ24EncoderMaterialV1,
    manifests: [ValidatedArtifactManifestV2; 2],
    base_cache: Option<RevalidatingCandidate>,
    adapter_cache: Option<RevalidatingCandidate>,
    owner_trust: Digest32,
    storage_binding: Digest32,
    selection_trusts: [Digest32; 2],
}

impl LoadedNativeQ24EncoderV1 {
    pub fn load(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        selection: NativeQ24EncoderSelectionsV1<'_>,
        base_files: (File, File), adapter_files: (File, File), now: u64,
    ) -> Result<Self, E> {
        let (base_current, _) = selected_current(artifacts, selection.base, now)?;
        let (adapter_current, _) = selected_current(artifacts, selection.adapter, now)?;
        require_pair(&base_current, &adapter_current)?;
        for view in [&base_current, &adapter_current] {
            let m = &view.manifest().manifest;
            if m.schema_profile_digest != native_q24_affine_schema_v1()
                || m.encoded_size_bytes == 0 || m.encoded_size_bytes > MAX_BYTES as u64
            { return Err(E::Binding("bounded selected parameter envelope")); }
        }
        let base_pin = load_pinned_candidate_v2(base_files.0, base_files.1, &base_current)?;
        let adapter_pin = load_pinned_candidate_v2(adapter_files.0, adapter_files.1, &adapter_current)?;
        let base = NativeQ24AffineV1::decode(base_pin.bytes())?;
        let adapter = NativeQ24AffineV1::decode(adapter_pin.bytes())?;
        if base.role() != NativeQ24AffineRoleV1::Base || adapter.role() != NativeQ24AffineRoleV1::Adapter {
            return Err(E::Binding("selected component roles"));
        }
        base.require_manifest(base_current.manifest(), now)?;
        adapter.require_manifest(adapter_current.manifest(), now)?;
        let manifests = [base_current.manifest().clone(), adapter_current.manifest().clone()];
        let (binding, _) = NativeQ24EncoderBindingV1::capture(artifacts, bundles, head,
            (&base, &adapter), &manifests, selection.claims(), now)?;
        let owner_trust = base_current.trust_digest();
        let storage_binding = base_current.registry_receipt().binding;
        artifacts.revalidate_current_artifact_view_v2(&base_current, now)?;
        artifacts.revalidate_current_artifact_view_v2(&adapter_current, now)?;
        let mut base_cache = RevalidatingCandidate::new(base_pin);
        let mut adapter_cache = RevalidatingCandidate::new(adapter_pin);
        base_cache.with_current_v2(base_current, |_| ())?;
        adapter_cache.with_current_v2(adapter_current, |_| ())?;
        Ok(Self { material: NativeQ24EncoderMaterialV1 { base, adapter, binding }, manifests,
            base_cache: Some(base_cache), adapter_cache: Some(adapter_cache), owner_trust,
            storage_binding, selection_trusts: selection.trusts() })
    }

    pub fn close(&mut self) { self.base_cache = None; self.adapter_cache = None; }

    /// No authority is granted by borrowing owners. Every material/binding read
    /// rechecks them; any failure closes both caches and requires explicit reload.
    pub fn session<'a>(&'a mut self, artifacts: &'a LearningArtifactOwnerService,
        bundles: &'a CellParameterBundleOwnerV1, head: &'a mut LoadedPublishedCellHeadV1,
        selection: NativeQ24EncoderSelectionsV1<'a>) -> CurrentNativeQ24EncoderV1<'a>
    { CurrentNativeQ24EncoderV1 { loaded: self, artifacts, bundles, head, selection, readback: None } }
}

pub struct CurrentNativeQ24EncoderV1<'a> {
    loaded: &'a mut LoadedNativeQ24EncoderV1,
    artifacts: &'a LearningArtifactOwnerService,
    bundles: &'a CellParameterBundleOwnerV1,
    head: &'a mut LoadedPublishedCellHeadV1,
    selection: NativeQ24EncoderSelectionsV1<'a>,
    readback: Option<CurrentReadback>,
}

struct CurrentReadback {
    registries: [VerifiedCurrentRegistryViewV1; 2],
    components: Vec<VerifiedCurrentArtifactViewV2>,
}

impl CurrentNativeQ24EncoderV1<'_> {
    pub fn material(&mut self, now: u64) -> Result<NativeQ24EncoderMaterialV1, E> {
        self.with_current(now, |material| material.clone())
    }
    pub fn current_binding(&mut self, now: u64) -> Result<NativeQ24EncoderBindingV1, E> {
        self.with_current(now, |material| material.binding.clone())
    }
    pub fn close(&mut self) { self.loaded.close(); self.readback = None; }

    /// Revalidate the most recent real readback against the same owners at a
    /// fresh time after other owner I/O. This does not read CURRENT, authorize
    /// execution, or replace the full before/after current_binding reads.
    /// Original target/lineage semantics are retained; historical ancestor
    /// datasets are not incorrectly unioned into the current target's sources.
    pub fn revalidate_readback(&mut self, now: u64) -> Result<(), E> {
        let result = (|| -> Result<(), E> {
            let readback = self.readback.as_ref().ok_or(PinnedCandidateLoadError::Unavailable)?;
            if self.selection.trusts() != self.loaded.selection_trusts {
                return Err(E::Binding("current selection trust changed; reload required"));
            }
            for (selection, registry) in [self.selection.base, self.selection.adapter]
                .into_iter().zip(&readback.registries)
            {
                self.artifacts.revalidate_current_registry_view(registry, now)?;
                selection.0.verify(selection.1, registry, now)?;
            }
            for current in &readback.components {
                self.artifacts.revalidate_current_artifact_view_v2(current, now)?;
            }
            Ok(())
        })();
        if result.is_err() { self.close(); }
        result
    }

    fn with_current<T>(&mut self, now: u64, read: impl FnOnce(&NativeQ24EncoderMaterialV1) -> T) -> Result<T, E> {
        self.readback = None;
        let (mut base_cache, mut adapter_cache) = self.loaded.base_cache.take()
            .zip(self.loaded.adapter_cache.take()).ok_or(PinnedCandidateLoadError::Unavailable)?;
        if self.selection.trusts() != self.loaded.selection_trusts {
            return Err(E::Binding("current selection trust changed; reload required"));
        }
        let (base_current, base_registry) = selected_current(self.artifacts, self.selection.base, now)?;
        let (adapter_current, adapter_registry) = selected_current(self.artifacts, self.selection.adapter, now)?;
        require_pair(&base_current, &adapter_current)?;
        if [base_current.manifest(), adapter_current.manifest()] != [&self.loaded.manifests[0], &self.loaded.manifests[1]]
            || base_current.trust_digest() != self.loaded.owner_trust
            || base_current.registry_receipt().binding != self.loaded.storage_binding
        { return Err(E::Binding("actual current parameter owner/manifest changed")); }
        let m = &self.loaded.material;
        m.base.require_manifest(base_current.manifest(), now)?;
        m.adapter.require_manifest(adapter_current.manifest(), now)?;
        let (binding, components) = NativeQ24EncoderBindingV1::capture(self.artifacts, self.bundles, self.head,
            (&m.base, &m.adapter), &self.loaded.manifests, self.selection.claims(), now)?;
        if binding != m.binding { return Err(E::Binding("current bundle/head/selection changed")); }
        self.artifacts.revalidate_current_artifact_view_v2(&base_current, now)?;
        self.artifacts.revalidate_current_artifact_view_v2(&adapter_current, now)?;
        base_cache.with_current_v2(base_current, |_| ())?;
        adapter_cache.with_current_v2(adapter_current, |_| ())?;
        let result = read(m);
        self.loaded.base_cache = Some(base_cache);
        self.loaded.adapter_cache = Some(adapter_cache);
        self.readback = Some(CurrentReadback { registries: [base_registry, adapter_registry], components });
        Ok(result)
    }
}

fn require_pair(base: &VerifiedCurrentArtifactViewV2, adapter: &VerifiedCurrentArtifactViewV2) -> Result<(), E> {
    if base.registry_receipt() != adapter.registry_receipt() || base.trust_digest() != adapter.trust_digest() {
        return Err(E::Binding("component selections from different current owners"));
    }
    Ok(())
}

fn selected_current(owner: &LearningArtifactOwnerService,
    selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1), now: u64)
    -> Result<(VerifiedCurrentArtifactViewV2, VerifiedCurrentRegistryViewV1), E>
{
    let registry = owner.current_registry_view(now)?;
    let selected = selection.0.verify(selection.1, &registry, now)?;
    let current = owner.current_artifact_view_v2(selected.artifact_id(), now)?;
    if current.registry_receipt() != registry.receipt()
        || current.trust_digest() != registry.trust_digest()
        || &current.manifest().manifest.artifact_id != selected.artifact_id()
    { return Err(E::Binding("selected full current artifact")); }
    owner.revalidate_current_registry_view(&registry, now)?;
    owner.revalidate_current_artifact_view_v2(&current, now)?;
    Ok((current, registry))
}
