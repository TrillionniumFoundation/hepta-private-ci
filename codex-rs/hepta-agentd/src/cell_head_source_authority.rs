//! Signed anti-omission descriptor for the bounded two-domain descendant.
use super::source_authority_seed::BaselineIdentity;
use super::*;
use crate::CellHeadParentReplayEntryV1;
use crate::CellHeadParentUseOriginV1;
use crate::cognitive_current_cut_host::ParentUseSourceOwner;
use codex_hepta_memory::SharedReplayOriginV1;
use serde::Deserialize;
use serde::Serialize;

pub(super) const PROFILE: &str = "hepta.cell-head.source-authority-two-domain.v1";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SourceDomain {
    pub owner: ParentUseSourceOwner,
    pub sources: SharedReplayOriginV1,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SourceDescriptor {
    profile: String,
    pub baseline: BaselineIdentity,
    pub first_manifest: [u8; 32],
    pub inherited: CellHeadParentUseOriginV1,
    pub fresh: SourceDomain,
    pub parent_artifact: [u8; 32],
    pub parent_binding: [u8; 32],
    pub candidate_artifact: [u8; 32],
    pub candidate_binding: [u8; 32],
    pub completed_use: [u8; 32],
}

impl SourceDescriptor {
    pub(super) fn root(&self) -> Result<Digest32, Error> {
        let bytes = serde_json::to_vec(&(PROFILE, self))
            .map_err(|_| Error::Binding("source-authority descriptor encoding"))?;
        if self.profile != PROFILE
            || self.inherited.owner == self.fresh.owner
            || bytes.len() > 1_048_576
            || [
                self.first_manifest,
                self.parent_artifact,
                self.parent_binding,
                self.candidate_artifact,
                self.candidate_binding,
                self.completed_use,
            ]
            .into_iter()
            .any(|v| v == [0; 32])
        {
            return Err(Error::Binding(
                "bounded distinct source-authority descriptor",
            ));
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub(super) fn require_candidate(
        &self,
        candidate: &CompletedCellHeadPublicationV1,
    ) -> Result<(), Error> {
        let closure = &candidate.pins.predecessor_closure;
        if candidate.artifact.head().generation().get() != 3
            || closure.len() != 2
            || candidate.binding.spec.artifact_digest.into_array() != self.candidate_artifact
            || candidate.binding.binding_digest.into_array() != self.candidate_binding
            || candidate.use_digest.into_array() != self.completed_use
            || !closure.iter().any(|m| {
                m.manifest.generation.get() == 1
                    && m.manifest_digest.into_array() == self.baseline.manifest_digest
            })
            || !closure.iter().any(|m| {
                m.manifest.artifact_id == candidate.pins.predecessor_artifact_id
                    && m.manifest.generation.get() == 2
                    && m.manifest_digest.into_array() == self.first_manifest
                    && m.manifest.bytes_digest.into_array() == self.parent_artifact
                    && m.manifest.compatibility_digest.into_array() == self.parent_binding
            })
        {
            return Err(Error::Binding("complete inherited strict candidate"));
        }
        self.root()?;
        Ok(())
    }

    pub(super) fn require_pair(&self, pair: &CellHeadParentReplayEntryV1<'_>) -> Result<(), Error> {
        pair.check_current()?;
        if pair.parent().inherited_origin()? != &self.inherited
            || pair.fresh_source_owner()? != self.fresh.owner
            || pair.fresh().parent_use_origin()? != self.fresh.sources
        {
            return Err(Error::Binding("source-authority actual joint origins"));
        }
        pair.parent().require_publication(
            &self.inherited.publication,
            Digest32::from_array(self.completed_use),
        )?;
        pair.check_current()?;
        Ok(())
    }
}

/// Persistable description only. Every future use needs each original registry
/// and actual metadata owner; this record cannot issue or restore a live lease.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadSourceAuthorityOriginV1 {
    pub(super) descriptor: SourceDescriptor,
    pub(super) publication: CellHeadParentUsePublicationIdentityV1,
}

impl CellHeadSourceAuthorityOriginV1 {
    pub(crate) fn inherited_parent(&self) -> &CellHeadParentUseOriginV1 {
        &self.descriptor.inherited
    }
    pub(crate) fn domains(&self) -> [(&ParentUseSourceOwner, &SharedReplayOriginV1); 2] {
        [
            (
                &self.descriptor.inherited.owner,
                &self.descriptor.inherited.sources,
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
            return Err(Error::Binding(
                "source-authority acknowledged child identity",
            ));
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

/// Actual current joint source and acknowledged Artifact observation. Private
/// construction only; its accessor produces descriptions, not current rights.
pub struct CellHeadSourceAuthorityPreviewV1 {
    origin: CellHeadSourceAuthorityOriginV1,
}
impl CellHeadSourceAuthorityPreviewV1 {
    pub fn origin(&self) -> &CellHeadSourceAuthorityOriginV1 {
        &self.origin
    }
}

/// The ordinary completed value stays private; it cannot be published through
/// B alone once this wrapper has committed inherited source obligations.
pub struct CompletedCellHeadSourceAuthorityV1 {
    candidate: CompletedCellHeadPublicationV1,
    descriptor: SourceDescriptor,
}
impl CompletedCellHeadSourceAuthorityV1 {
    pub fn read_completed<W: AnchorWitnessStore>(
        seed: CellHeadSingleSourceSeedV1,
        pair: &CellHeadParentReplayEntryV1<'_>,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
    ) -> Result<Self, Error> {
        pair.check_current()?;
        if &seed.origin != pair.parent().inherited_origin()? {
            return Err(Error::Binding("source-authority original seed owner"));
        }
        journal.with_completed_readback(request, |usage, completion| {
            pair.fresh().require_training_use(usage)?;
            let mut candidate =
                CompletedCellHeadPublicationV1::from_completion(pins, request, usage, completion)?;
            let descriptor = SourceDescriptor {
                profile: PROFILE.into(),
                baseline: seed.baseline,
                first_manifest: seed.first_manifest,
                inherited: seed.origin,
                fresh: SourceDomain {
                    owner: pair.fresh_source_owner()?,
                    sources: pair.fresh().parent_use_origin()?,
                },
                parent_artifact: usage.inputs().binding.spec.artifact_digest.into_array(),
                parent_binding: usage.inputs().binding.binding_digest.into_array(),
                candidate_artifact: candidate.binding.spec.artifact_digest.into_array(),
                candidate_binding: candidate.binding.binding_digest.into_array(),
                completed_use: candidate.use_digest.into_array(),
            };
            descriptor.require_candidate(&candidate)?;
            descriptor.require_pair(pair)?;
            candidate.source_authority_root = Some(descriptor.root()?);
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

    /// The actual signed manifest already exists; issuer operations must remain
    /// outside this synchronous joint original-source callback.
    pub fn publish<W: AnchorWitnessStore>(
        self,
        pair: &CellHeadParentReplayEntryV1<'_>,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        original_work: &CellUpdateRequestV1,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadSourceAuthorityV1, Error> {
        self.descriptor.require_pair(pair)?;
        self.descriptor.require_candidate(&self.candidate)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if current.receipt().head_digest != pair.parent().current_head() {
            return Err(Error::Binding(
                "aggregate publication selected parent CURRENT",
            ));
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
        Ok(PublishedCellHeadSourceAuthorityV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}

/// Actual ACK without an ordinary Published extraction method.
pub struct PublishedCellHeadSourceAuthorityV1 {
    pub(super) published: PublishedCellHeadArtifactV1,
    pub(super) descriptor: SourceDescriptor,
}
impl PublishedCellHeadSourceAuthorityV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        self.published.receipt()
    }
    pub fn observe_origin(
        &self,
        pair: &CellHeadParentReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        required_current_head: Digest32,
    ) -> Result<CellHeadSourceAuthorityPreviewV1, Error> {
        self.descriptor.require_pair(pair)?;
        for _ in 0..2 {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            if current.receipt().head_digest != required_current_head {
                return Err(Error::Binding("source-authority observation CURRENT pin"));
            }
            self.descriptor.require_pair(pair)?;
        }
        let origin = CellHeadSourceAuthorityOriginV1 {
            descriptor: self.descriptor.clone(),
            publication: parent_use::identity(&self.published)?,
        };
        origin.require_shape()?;
        Ok(CellHeadSourceAuthorityPreviewV1 { origin })
    }
}

#[path = "cell_head_source_authority_consumer.rs"]
mod consumer;
pub use consumer::CellHeadSourceAuthorityAdmissionV1;
pub use consumer::CellHeadSourceAuthorityParentAttemptV1;
pub use consumer::CellHeadSourceAuthorityShadowV1;

#[path = "cell_head_source_evaluation.rs"]
mod evaluation;
pub use evaluation::CellHeadBaselineEvaluationAdmissionV1;
pub use evaluation::CellHeadBaselineEvaluationAttemptV1;
pub use evaluation::CellHeadBaselineEvaluationShadowV1;
pub use evaluation::CellHeadEvaluationAdmissionV1;
pub use evaluation::CellHeadEvaluationAttemptV1;
pub use evaluation::CellHeadEvaluationReadRequestV1;
pub use evaluation::CellHeadEvaluationShadowV1;
pub use evaluation::CompletedCellHeadBaselineEvaluationV1;
pub use evaluation::CompletedCellHeadEvaluationV1;
pub use evaluation::CurrentCellHeadEvaluationV1;
pub use evaluation::PublishedCellHeadBaselineEvaluationV1;
pub use evaluation::PublishedCellHeadEvaluationV1;
