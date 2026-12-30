//! Concrete publication and selected readback; no authority is manufactured.
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentArtifactViewV2;
use codex_hepta_learning_artifacts::load_pinned_candidate_v2;
use codex_hepta_neuron::CellHeadLearningDeclarationV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellHeadSemanticErrorV1 as E;
use super::MAX_BYTES;
use super::cell_head_semantic_record_schema_v1;
use super::record::Record;
use super::record::Wire;
use crate::LoadedPublishedCellHeadV1;

/// The named publisher explicitly declares existing, unchanged row meanings.
/// Capturing or publishing this record grants no training or use permission.
pub struct PreparedCellHeadSemanticRecordV1 {
    record: Record,
}

impl PreparedCellHeadSemanticRecordV1 {
    pub fn declare(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        publisher: StableId,
        ordered_action_ids: Vec<StableId>,
        lambda_q24: i64,
        now: u64,
    ) -> Result<Self, E> {
        Ok(Self {
            record: Record::capture(artifacts, bundles, head, publisher,
                ordered_action_ids, lambda_q24, now)?,
        })
    }

    pub fn payload(&self) -> &[u8] {
        &self.record.payload
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.record.contract
    }

    pub fn publisher_id(&self) -> &StableId {
        &self.record.publisher
    }

    pub fn source_dataset_digests(&self) -> &[Digest32] {
        &self.record.datasets
    }

    pub fn required_lineage_digests(&self) -> &[Digest32] {
        &self.record.lineage
    }

    /// The caller supplies the real writer admission and signed CURRENT request.
    /// All bindings are refreshed before append. On an uncertain write, retain
    /// the original request and query the owner's existing historical ACK API;
    /// a historical receipt is not current loading or training authorization.
    pub fn publish(
        &self,
        artifacts: &mut LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        mut request: LearningArtifactPublishRequestV1,
        now: u64,
    ) -> Result<ArtifactPublicationReceiptV1, E> {
        let record = self.record.refresh(artifacts, bundles, head, now)?;
        if request.payload != record.payload {
            return Err(E::Binding("publication bytes"));
        }
        record.validate_manifest(&request.admission.validated_manifest, now)?;
        request.now = now;
        Ok(artifacts.publish(request)?)
    }
}

/// Exact record loading under a separately configured selection trust domain.
/// Selection authenticates what to load, not the truth of a semantic claim.
/// Bundle currentness is only that of the host-supplied in-process CAS owner;
/// this is neither durable bundle recovery nor runtime adoption.
pub struct LoadedCellHeadSemanticRecordV1 {
    record: Record,
    manifest: ValidatedArtifactManifestV2,
    cache: Option<RevalidatingCandidate>,
    owner_trust: Digest32,
    storage_binding: Digest32,
    selection_trust: Digest32,
}

impl LoadedCellHeadSemanticRecordV1 {
    /// Files are independently opened by the host. Both selection and full V2
    /// owner readback must identify the same current immutable manifest.
    pub fn load(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        files: (File, File),
        now: u64,
    ) -> Result<Self, E> {
        let current = selected_current(artifacts, selection, now)?;
        let manifest = current.manifest().clone();
        if manifest.manifest.kind != ArtifactKind::Parameters
            || manifest.manifest.schema_profile_digest != cell_head_semantic_record_schema_v1()
            || manifest.manifest.encoded_size_bytes == 0
            || manifest.manifest.encoded_size_bytes > MAX_BYTES as u64
        {
            return Err(E::Binding("record load envelope"));
        }
        let candidate = load_pinned_candidate_v2(files.0, files.1, &current)?;
        let wire = Wire::decode(candidate.bytes())?;
        let record = wire.capture_current(artifacts, bundles, head, now)?;
        record.validate_manifest(&manifest, now)?;
        let owner_trust = current.trust_digest();
        let storage_binding = current.registry_receipt().binding;
        artifacts.revalidate_current_artifact_view_v2(&current, now)?;
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current_v2(current, |_| ())?;
        Ok(Self {
            record, manifest, cache: Some(cache), owner_trust, storage_binding,
            selection_trust: selection.0.trust_digest(),
        })
    }

    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub fn close(&mut self) {
        self.cache = None;
    }

    /// Resolve only an actual SharedEncoder batch. Every call requires fresh
    /// signed selection, artifact/component readback and the exact current
    /// bundle. It never retags features, statistics or the campaign contract.
    /// Failure closes this resolver; explicit reload is required.
    ///
    /// The trusted host supplies current selector configuration and real time,
    /// revalidates the independent learning/source scope, and serializes its
    /// own final effect boundary. This read-only call has no global lock.
    pub fn declaration_for_features(
        &mut self,
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        features: &SharedFeatureBatchV1,
        now: u64,
    ) -> Result<CellHeadLearningDeclarationV1, E> {
        self.with_current_record(artifacts, bundles, head, selection, now,
            |record| record.declaration_for_features(features))
    }

    /// Read the actual current contract before making a physical Encoder call.
    /// This is a semantic declaration, not a driver/backend or learning grant.
    pub fn current_contract(
        &mut self,
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        now: u64,
    ) -> Result<HeadLearningContractV1, E> {
        self.with_current_record(artifacts, bundles, head, selection, now,
            |record| Ok(record.contract.clone()))
    }

    fn with_current_record<T>(
        &mut self,
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
        now: u64,
        consume: impl FnOnce(&Record) -> Result<T, E>,
    ) -> Result<T, E> {
        let mut cache = self.cache.take().ok_or(PinnedCandidateLoadError::Unavailable)?;
        if selection.0.trust_digest() != self.selection_trust {
            return Err(E::Binding("selection trust changed; reload required"));
        }
        let current = selected_current(artifacts, selection, now)?;
        if current.manifest() != &self.manifest
            || current.trust_digest() != self.owner_trust
            || current.registry_receipt().binding != self.storage_binding
        {
            return Err(E::Binding("semantic record owner or manifest changed"));
        }
        let record = self.record.refresh(artifacts, bundles, head, now)?;
        record.validate_manifest(current.manifest(), now)?;
        let result = consume(&record)?;
        artifacts.revalidate_current_artifact_view_v2(&current, now)?;
        cache.with_current_v2(current, |_| ())?;
        self.cache = Some(cache);
        Ok(result)
    }
}

fn selected_current(
    artifacts: &LearningArtifactOwnerService,
    selection: (&ArtifactSelectionVerifierV1, &SignedArtifactSelectionV1),
    now: u64,
) -> Result<VerifiedCurrentArtifactViewV2, E> {
    let registry = artifacts.current_registry_view(now)?;
    let verified = selection.0.verify(selection.1, &registry, now)?;
    let current = artifacts.current_artifact_view_v2(verified.artifact_id(), now)?;
    // The V2 manifest's full seal is the support digest of this same selected
    // V1 projection. No digest-only reconstruction or unverified pin is used.
    if current.registry_receipt() != registry.receipt()
        || current.trust_digest() != registry.trust_digest()
        || &current.manifest().manifest.artifact_id != verified.artifact_id()
    {
        return Err(E::Binding("selection and full owner view"));
    }
    artifacts.revalidate_current_registry_view(&registry, now)?;
    artifacts.revalidate_current_artifact_view_v2(&current, now)?;
    Ok(current)
}
