//! Fixed gen4 descriptor extends the complete acknowledged A/B parent with C.
use super::*;
use codex_hepta_memory::SharedReplayOriginV1;
use serde::Deserialize;
use serde::Serialize;

const THREE_PROFILE: &str = "hepta.cell-head.source-authority-three-domain.v1";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct ThreeSourceDescriptor {
    profile: String,
    parent: SourceDescriptor,
    parent_publication: CellHeadParentUsePublicationIdentityV1,
    parent_manifest: [u8; 32],
    fresh: SourceDomain,
    candidate_artifact: [u8; 32],
    candidate_binding: [u8; 32],
    completed_use: [u8; 32],
}
impl ThreeSourceDescriptor {
    fn root(&self) -> Result<Digest32, Error> {
        self.parent.root()?;
        let bytes = serde_json::to_vec(&(THREE_PROFILE, self))
            .map_err(|_| Error::Binding("three-source descriptor encoding"))?;
        if self.profile != THREE_PROFILE
            || self.fresh.owner == self.parent.inherited.owner
            || self.fresh.owner == self.parent.fresh.owner
            || bytes.len() > 1_048_576
            || [
                self.parent_manifest,
                self.candidate_artifact,
                self.candidate_binding,
                self.completed_use,
            ]
            .into_iter()
            .any(|v| v == [0; 32])
            || !self.parent_publication.matches_completion(
                Digest32::from_array(self.parent.candidate_artifact),
                Digest32::from_array(self.parent.candidate_binding),
                Digest32::from_array(self.parent.completed_use),
            )
        {
            return Err(Error::Binding("bounded distinct three-source descriptor"));
        }
        Ok(Digest32::of_bytes(&bytes))
    }
    fn require_candidate(&self, candidate: &CompletedCellHeadPublicationV1) -> Result<(), Error> {
        let closure = &candidate.pins.predecessor_closure;
        let parent_root = self.parent.root()?;
        if candidate.artifact.head().generation().get() != 4
            || closure.len() != 3
            || candidate.binding.spec.artifact_digest.into_array() != self.candidate_artifact
            || candidate.binding.binding_digest.into_array() != self.candidate_binding
            || candidate.use_digest.into_array() != self.completed_use
            || !closure.iter().any(|m| {
                m.manifest.generation.get() == 1
                    && m.manifest_digest.into_array() == self.parent.baseline.manifest_digest
            })
            || !closure.iter().any(|m| {
                m.manifest.generation.get() == 2
                    && m.manifest_digest.into_array() == self.parent.first_manifest
                    && m.manifest.bytes_digest.into_array() == self.parent.parent_artifact
                    && m.manifest.compatibility_digest.into_array() == self.parent.parent_binding
            })
            || !closure.iter().any(|m| {
                m.manifest.generation.get() == 3
                    && m.manifest.artifact_id == candidate.pins.predecessor_artifact_id
                    && m.manifest_digest.into_array() == self.parent_manifest
                    && m.manifest.bytes_digest.into_array() == self.parent.candidate_artifact
                    && m.manifest.compatibility_digest.into_array() == self.parent.candidate_binding
                    && m.manifest.schema_profile_digest
                        == Digest32::of_bytes(b"hepta.cell-head.source-authority-two-domain.v1")
                    && m.manifest.lineage_digests.contains(&parent_root)
            })
        {
            return Err(Error::Binding("complete three-source strict candidate"));
        }
        self.root()?;
        Ok(())
    }
    fn require_pair(
        &self,
        pair: &CellHeadSourceAuthorityParentReplayEntryV1<'_>,
    ) -> Result<(), Error> {
        pair.check_current()?;
        if pair.parent().origin().descriptor != self.parent
            || pair.parent().origin().publication != self.parent_publication
            || pair.parent().work().into_array() != self.completed_use
            || pair.fresh_source_owner()? != self.fresh.owner
            || pair.fresh().parent_use_origin()? != self.fresh.sources
        {
            return Err(Error::Binding(
                "three-source actual parent and fresh origin",
            ));
        }
        pair.parent()
            .require_publication(&self.parent_publication)?;
        pair.check_current()?;
        Ok(())
    }
}
/// Persistable complete description, never a verifier, grant, or live owner.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadThreeSourceAuthorityOriginV1 {
    descriptor: ThreeSourceDescriptor,
    publication: CellHeadParentUsePublicationIdentityV1,
}
impl CellHeadThreeSourceAuthorityOriginV1 {
    pub(crate) fn domains(
        &self,
    ) -> [(
        &crate::cognitive_current_cut_host::ParentUseSourceOwner,
        &SharedReplayOriginV1,
    ); 3] {
        [
            (
                &self.descriptor.parent.inherited.owner,
                &self.descriptor.parent.inherited.sources,
            ),
            (
                &self.descriptor.parent.fresh.owner,
                &self.descriptor.parent.fresh.sources,
            ),
            (&self.descriptor.fresh.owner, &self.descriptor.fresh.sources),
        ]
    }
    pub(crate) fn require_shape(&self) -> Result<(), Error> {
        self.descriptor.root()?;
        if !self.publication.matches_completion(
            Digest32::from_array(self.descriptor.candidate_artifact),
            Digest32::from_array(self.descriptor.candidate_binding),
            Digest32::from_array(self.descriptor.completed_use),
        ) {
            return Err(Error::Binding("three-source acknowledged identity"));
        }
        Ok(())
    }
    pub fn committed_root(&self) -> Result<Digest32, Error> {
        self.descriptor.root()
    }
    pub(crate) fn matches_publication(
        &self,
        identity: &CellHeadParentUsePublicationIdentityV1,
    ) -> bool {
        &self.publication == identity
    }
    pub(crate) fn matches_completion(
        &self,
        artifact: Digest32,
        binding: Digest32,
        usage: Digest32,
    ) -> bool {
        self.publication
            .matches_completion(artifact, binding, usage)
    }
}
/// Produced only after actual completed publication and all-source observation.
pub struct CellHeadThreeSourceAuthorityPreviewV1 {
    origin: CellHeadThreeSourceAuthorityOriginV1,
}
impl CellHeadThreeSourceAuthorityPreviewV1 {
    pub fn origin(&self) -> &CellHeadThreeSourceAuthorityOriginV1 {
        &self.origin
    }
}
pub struct CompletedCellHeadThreeSourceAuthorityV1 {
    candidate: CompletedCellHeadPublicationV1,
    descriptor: ThreeSourceDescriptor,
}
impl CompletedCellHeadThreeSourceAuthorityV1 {
    pub fn read_completed<W: AnchorWitnessStore>(
        seed: CellHeadSourceAuthoritySuccessorSeedV1,
        pair: &CellHeadSourceAuthorityParentReplayEntryV1<'_>,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
    ) -> Result<Self, Error> {
        pair.check_current()?;
        journal.with_completed_readback(request, |usage, completion| {
            pair.fresh().require_training_use(usage)?;
            if seed.completed_work != usage.digest().into_array()
                || usage.inputs().binding.spec.artifact_digest.into_array()
                    != seed.parent.candidate_artifact
                || usage.inputs().binding.binding_digest.into_array()
                    != seed.parent.candidate_binding
            {
                return Err(Error::Binding("three-source original completed seed"));
            }
            let mut candidate =
                CompletedCellHeadPublicationV1::from_completion(pins, request, usage, completion)?;
            let descriptor = ThreeSourceDescriptor {
                profile: THREE_PROFILE.into(),
                parent: seed.parent,
                parent_publication: seed.parent_publication,
                parent_manifest: seed.parent_manifest,
                fresh: seed.fresh,
                candidate_artifact: candidate.binding.spec.artifact_digest.into_array(),
                candidate_binding: candidate.binding.binding_digest.into_array(),
                completed_use: candidate.use_digest.into_array(),
            };
            descriptor.require_candidate(&candidate)?;
            descriptor.require_pair(pair)?;
            candidate.source_authority_root = Some(
                CellHeadSourceAuthorityCommitmentV1::ThreeDomain(descriptor.root()?),
            );
            Ok(Self {
                candidate,
                descriptor,
            })
        })?
    }
    pub fn manifest(&self, created_at: u64, expires_at: u64) -> LearningArtifactManifestV2 {
        self.candidate.manifest(created_at, expires_at)
    }
    pub fn payload(&self) -> &[u8] {
        self.candidate.payload()
    }
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.candidate.binding()
    }
    /// The caller must obtain the exact signed proposal outside source locks.
    pub fn publish<W: AnchorWitnessStore>(
        self,
        pair: &CellHeadSourceAuthorityParentReplayEntryV1<'_>,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        original_work: &CellUpdateRequestV1,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadThreeSourceAuthorityV1, Error> {
        self.descriptor.require_pair(pair)?;
        self.descriptor.require_candidate(&self.candidate)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if current.receipt().head_digest != pair.parent().current_head() {
            return Err(Error::Binding("three-source publication parent CURRENT"));
        }
        pair.check_current()?;
        let published = self.candidate.publish(
            &mut CellHeadPublicationSourceV1 {
                journal,
                request: original_work,
                replay: pair.fresh(),
            },
            owner,
            request,
            clock,
        )?;
        Ok(PublishedCellHeadThreeSourceAuthorityV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}
/// No ordinary publication extraction can discard either inherited source.
pub struct PublishedCellHeadThreeSourceAuthorityV1 {
    published: PublishedCellHeadArtifactV1,
    descriptor: ThreeSourceDescriptor,
}
impl PublishedCellHeadThreeSourceAuthorityV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        self.published.receipt()
    }
    pub fn observe_origin(
        &self,
        pair: &CellHeadSourceAuthorityParentReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        required_current_head: Digest32,
    ) -> Result<CellHeadThreeSourceAuthorityPreviewV1, Error> {
        self.descriptor.require_pair(pair)?;
        for _ in 0..2 {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            if current.receipt().head_digest != required_current_head {
                return Err(Error::Binding("three-source observation CURRENT pin"));
            }
            self.descriptor.require_pair(pair)?;
        }
        let origin = CellHeadThreeSourceAuthorityOriginV1 {
            descriptor: self.descriptor.clone(),
            publication: parent_use::identity(&self.published)?,
        };
        origin.require_shape()?;
        Ok(CellHeadThreeSourceAuthorityPreviewV1 { origin })
    }
}

#[path = "cell_head_three_source_authority_consumer.rs"]
mod consumer;
pub use consumer::CellHeadThreeSourceAuthorityAdmissionV1;
pub use consumer::CellHeadThreeSourceAuthorityParentAttemptV1;
pub use consumer::CellHeadThreeSourceAuthorityShadowV1;
