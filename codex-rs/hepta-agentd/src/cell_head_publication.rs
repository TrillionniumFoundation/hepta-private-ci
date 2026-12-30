//! CellHead publication and cold read-only use through the existing owner.
//!
//! The host authenticates semantic/source records and independent evaluation
//! before requesting publication. This adapter binds their identities to the
//! actual payload, uses the real durable writer, and refreshes authenticated
//! CURRENT and dataset withdrawal eligibility before each prediction. It does
//! not turn publication into selection, FinalUse, or source permission.

use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::AnchoredCellHeadCampaignV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadLearningDeclarationV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadPayloadErrorV1;
use codex_hepta_neuron::CellHeadRidgeCandidateV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::LoadedAnchoredCellHeadPayloadV1;
use codex_hepta_neuron::LoadedCellHeadPayloadV1;
use codex_hepta_neuron::PreparedCellHeadUpdateV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::TrajectoryHeadBatchV1;
use codex_hepta_neuron::cell_head_campaign_payload_schema_v1;
use codex_hepta_neuron::cell_head_ridge_payload_schema_v1;
use codex_hepta_neuron::encode_cell_head_campaign_payload_v1;
use codex_hepta_neuron::encode_cell_head_ridge_payload_v1;
use codex_hepta_types::Digest32;

use crate::CellHeadCampaignPublicationSourcesV1;
use crate::cell_head_campaign_publication::validate_campaign_binding;

#[derive(Debug, thiserror::Error)]
pub enum CellHeadPublicationErrorV1 {
    #[error("cell head publication binding: {0}")]
    Binding(&'static str),
    #[error("artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("pinned artifact: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("cell head payload: {0}")]
    Payload(#[from] CellHeadPayloadErrorV1),
    #[error("cell head prediction: {0}")]
    Head(#[from] CellHeadError),
    #[error("trajectory statistics: {0}")]
    Statistics(#[from] HeadLearningErrorV1),
}

/// References to the actual dataset and current source use supplied by the host.
/// These digests are not credentials; the host owns their authentication.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPublicationSourceV1 {
    pub dataset_digest: Digest32,
    pub source_use_digest: Digest32,
}

impl CellHeadPublicationSourceV1 {
    pub fn binding_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.cell-head.publication-source.v1\0",
            self.dataset_digest.as_array(),
            self.source_use_digest.as_array(),
        ])
    }
}

/// Exact request retained for retry or historical ACK lookup.
#[derive(Clone, Debug)]
pub struct PreparedCellHeadPublicationV1 {
    request: LearningArtifactPublishRequestV1,
}

impl PreparedCellHeadPublicationV1 {
    /// Publish an exact fixed-anchor revision with all currently retained sources.
    /// Source bindings preserve declarations; the host authenticates their use.
    pub fn prepare_campaign(
        campaign: &AnchoredCellHeadCampaignV1,
        sources: &CellHeadCampaignPublicationSourcesV1,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        let expected = encode_cell_head_campaign_payload_v1(campaign)?;
        if request.payload != expected
            || request
                .admission
                .validated_manifest
                .manifest
                .encoded_size_bytes
                != expected.len() as u64
        {
            return Err(CellHeadPublicationErrorV1::Binding("campaign payload"));
        }
        let loaded = LoadedAnchoredCellHeadPayloadV1::from_payload(
            &expected,
            Digest32::of_bytes(&expected),
        )?;
        validate_campaign_binding(
            &loaded,
            sources,
            &request.admission.validated_manifest,
            request.admission.admitted_at,
        )?;
        Ok(Self { request })
    }

    /// Preserve the concrete update request's dataset and parameter bindings
    /// when entering the existing durable publication path. The host still
    /// authenticates the source, semantic record and independent evaluation.
    pub fn prepare_update(
        update: &PreparedCellHeadUpdateV1,
        source: &CellHeadPublicationSourceV1,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        let manifest = &request.admission.validated_manifest.manifest;
        if source.dataset_digest != update.receipt().dataset_digest
            || request.payload != update.payload()
            || manifest.bytes_digest != update.receipt().candidate_artifact_digest
            || !manifest.lineage_digests.contains(&update.binding_digest())
        {
            return Err(CellHeadPublicationErrorV1::Binding("update request"));
        }
        Self::prepare(update.candidate(), source, request)
    }

    pub fn prepare(
        candidate: &CellHeadRidgeCandidateV1,
        source: &CellHeadPublicationSourceV1,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        let expected = encode_cell_head_ridge_payload_v1(candidate)?;
        if request.payload != expected
            || request
                .admission
                .validated_manifest
                .manifest
                .encoded_size_bytes
                != expected.len() as u64
        {
            return Err(CellHeadPublicationErrorV1::Binding("candidate payload"));
        }
        let loaded =
            LoadedCellHeadPayloadV1::from_payload(&expected, Digest32::of_bytes(&expected))?;
        validate_binding(
            &loaded,
            source,
            &request.admission.validated_manifest,
            request.admission.admitted_at,
        )?;
        Ok(Self { request })
    }

    /// Bind all observed trajectory provenance to the exact merged statistics
    /// used by the candidate. The host still authenticates each source owner.
    pub fn prepare_trajectories(
        candidate: &CellHeadRidgeCandidateV1,
        batches: &[TrajectoryHeadBatchV1],
        source: &CellHeadPublicationSourceV1,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        let Some(first) = batches.first() else {
            return Err(CellHeadPublicationErrorV1::Binding(
                "empty trajectory sources",
            ));
        };
        let lineage = &request
            .admission
            .validated_manifest
            .manifest
            .lineage_digests;
        if batches
            .iter()
            .any(|batch| !lineage.contains(&batch.digest()))
        {
            return Err(CellHeadPublicationErrorV1::Binding("trajectory provenance"));
        }
        let mut statistics = first.statistics().clone();
        for batch in &batches[1..] {
            statistics = statistics.merge_exact(batch.statistics())?;
        }
        if statistics.digest()? != candidate.solution().statistics_digest {
            return Err(CellHeadPublicationErrorV1::Binding("trajectory statistics"));
        }
        Self::prepare(candidate, source, request)
    }

    pub fn publish(
        &self,
        owner: &mut LearningArtifactOwnerService,
        now: u64,
    ) -> Result<ArtifactPublicationReceiptV1, CellHeadPublicationErrorV1> {
        let mut request = self.request.clone();
        request.now = now;
        Ok(owner.publish(request)?)
    }

    /// Historical acknowledgement remains evidence, never present-use authority.
    pub fn acknowledged_receipt(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, CellHeadPublicationErrorV1> {
        Ok(owner.acknowledged_publication_receipt(&self.request)?)
    }
}

enum PublishedCellHeadPayloadV1 {
    Ridge(Box<LoadedCellHeadPayloadV1>),
    Campaign(Box<LoadedAnchoredCellHeadPayloadV1>),
}

impl PublishedCellHeadPayloadV1 {
    fn from_payload(
        bytes: &[u8],
        digest: Digest32,
        schema: Digest32,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        if schema == cell_head_ridge_payload_schema_v1() {
            Ok(Self::Ridge(Box::new(
                LoadedCellHeadPayloadV1::from_payload(bytes, digest)?,
            )))
        } else if schema == cell_head_campaign_payload_schema_v1() {
            Ok(Self::Campaign(Box::new(
                LoadedAnchoredCellHeadPayloadV1::from_payload(bytes, digest)?,
            )))
        } else {
            Err(CellHeadPublicationErrorV1::Binding("payload schema"))
        }
    }

    fn head(&self) -> &CellHeadV1 {
        match self {
            Self::Ridge(model) => model.head(),
            Self::Campaign(model) => model.head(),
        }
    }

    fn declaration(&self) -> &CellHeadLearningDeclarationV1 {
        match self {
            Self::Ridge(model) => model.declaration(),
            Self::Campaign(model) => model.declaration(),
        }
    }
}

pub struct LoadedPublishedCellHeadV1 {
    manifest: ValidatedArtifactManifestV2,
    model: PublishedCellHeadPayloadV1,
    cache: Option<RevalidatingCandidate>,
    trust_digest: Digest32,
    storage_binding: Digest32,
}

impl LoadedPublishedCellHeadV1 {
    /// Cold load needs no live candidate. The full V2 manifest must be bound by
    /// its support digest in the authenticated current owner's V1 registry.
    pub fn load(
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        source: &CellHeadPublicationSourceV1,
        now: u64,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        Self::load_bound(
            owner,
            snapshot,
            payload,
            manifest,
            now,
            |model, manifest| match model {
                PublishedCellHeadPayloadV1::Ridge(model) => {
                    validate_binding(model, source, manifest, now)
                }
                PublishedCellHeadPayloadV1::Campaign(_) => Err(
                    CellHeadPublicationErrorV1::Binding("ridge source interface"),
                ),
            },
        )
    }

    /// Cold campaign use requires the actual anchor and retained source map.
    /// This follows the same durable owner lifecycle as the ridge interface.
    pub fn load_campaign(
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        sources: &CellHeadCampaignPublicationSourcesV1,
        now: u64,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        Self::load_bound(
            owner,
            snapshot,
            payload,
            manifest,
            now,
            |model, manifest| match model {
                PublishedCellHeadPayloadV1::Campaign(model) => {
                    validate_campaign_binding(model, sources, manifest, now)
                }
                PublishedCellHeadPayloadV1::Ridge(_) => Err(CellHeadPublicationErrorV1::Binding(
                    "campaign source interface",
                )),
            },
        )
    }

    fn load_bound(
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        now: u64,
        check: impl FnOnce(
            &PublishedCellHeadPayloadV1,
            &ValidatedArtifactManifestV2,
        ) -> Result<(), CellHeadPublicationErrorV1>,
    ) -> Result<Self, CellHeadPublicationErrorV1> {
        require_compatibility_lineage(&manifest)?;
        let current = owner.current_registry_view(now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if owner
            .withdrawal_registry()
            .admit_manifest(manifest.manifest.clone(), now)?
            != manifest
        {
            return Err(CellHeadPublicationErrorV1::Binding("current manifest"));
        }
        let value = &manifest.manifest;
        let pin = ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: if value.predecessor_ids.len() == 1 {
                value.predecessor_ids.first().cloned()
            } else {
                None
            },
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: manifest.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        };
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: pin,
            },
        )?;
        let model = PublishedCellHeadPayloadV1::from_payload(
            candidate.bytes(),
            value.bytes_digest,
            value.schema_profile_digest,
        )?;
        check(&model, &manifest)?;
        let storage_binding = current.receipt().binding;
        let trust_digest = current.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, |_| ())?;
        Ok(Self {
            manifest,
            model,
            cache: Some(cache),
            trust_digest,
            storage_binding,
        })
    }

    pub fn declaration(&self) -> &CellHeadLearningDeclarationV1 {
        self.model.declaration()
    }

    pub fn close(&mut self) {
        self.cache = None;
    }

    /// The caller revalidates external source/semantic permissions first and
    /// supplies a trusted host time. This method refreshes artifact-owner state.
    /// Owner, expiry or withdrawal failure closes this cached model until reload.
    pub fn predict(
        &mut self,
        owner: &LearningArtifactOwnerService,
        batch: &SharedFeatureBatchV1,
        now: u64,
    ) -> Result<CellHeadOutputV1, CellHeadPublicationErrorV1> {
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        require_compatibility_lineage(&self.manifest)?;
        let current = owner.current_registry_view(now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if current.trust_digest() != self.trust_digest
            || current.receipt().binding != self.storage_binding
            || owner
                .withdrawal_registry()
                .admit_manifest(self.manifest.manifest.clone(), now)?
                != self.manifest
        {
            return Err(CellHeadPublicationErrorV1::Binding(
                "current owner or manifest",
            ));
        }
        let prediction = cache.with_current(current, |_| self.model.head().evaluate(batch))?;
        self.cache = Some(cache);
        Ok(prediction?)
    }
}

/// The current consumer reads the V1 compatibility registry, which represents
/// at most one artifact dependency. V2 sidecar history and multiple datasets
/// remain valid publication data, but cannot silently stand in for that graph.
fn require_compatibility_lineage(
    manifest: &ValidatedArtifactManifestV2,
) -> Result<(), CellHeadPublicationErrorV1> {
    if manifest.manifest.predecessor_ids.len() > 1 {
        return Err(CellHeadPublicationErrorV1::Binding(
            "compatibility predecessor graph",
        ));
    }
    Ok(())
}

fn validate_binding(
    model: &LoadedCellHeadPayloadV1,
    source: &CellHeadPublicationSourceV1,
    manifest: &ValidatedArtifactManifestV2,
    now: u64,
) -> Result<(), CellHeadPublicationErrorV1> {
    use CellHeadPublicationErrorV1 as E;
    if validate_artifact_manifest_v2(manifest.manifest.clone(), now)? != *manifest {
        return Err(E::Binding("manifest digest"));
    }
    let value = &manifest.manifest;
    let declaration = model.declaration();
    let contract = &declaration.contract;
    let contract_digest = contract
        .digest()
        .map_err(|_| E::Binding("learning contract"))?;
    if source.dataset_digest.is_zero()
        || source.source_use_digest.is_zero()
        || value.kind != ArtifactKind::Policy
        || value.generation != model.head().generation()
        || value.provenance_mode != ProvenanceModeV1::DatasetDerived
        || value.source_dataset_digests != [source.dataset_digest]
        || value.bytes_digest != model.payload_digest()
        || value.objective_class_digest != contract.objective_digest
        || value.compatibility_digest != contract_digest
        || value.schema_profile_digest != cell_head_ridge_payload_schema_v1()
        || value.normalization_digest != contract.normalization_digest
    {
        return Err(E::Binding("candidate manifest"));
    }
    if [
        model.candidate_digest(),
        model.statistics_digest(),
        model.head().head_digest(),
        declaration.semantic_owner_record_digest,
        declaration.source_head_digest,
        contract.encoder_digest,
        contract_digest,
        source.binding_digest(),
    ]
    .iter()
    .any(|digest| !value.lineage_digests.contains(digest))
    {
        return Err(E::Binding("candidate lineage"));
    }
    Ok(())
}
