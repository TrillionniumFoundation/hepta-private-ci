//! Current all-source consumption and original-ACK recovery of the tagged child.
use super::*;
use crate::CellHeadSourceAuthorityPreparationEntryV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_types::AuthorityPosture;
use std::time::Instant;

impl CompletedCellHeadSourceAuthorityV1 {
    /// Reconstruct descriptions from the real original completed journal.
    /// All source purposes already come from the current aggregate entry.
    pub fn read_completed_for_preparation<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadSourceAuthorityPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original_baseline: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<Self, Error> {
        source.check_current()?;
        journal.with_completed_readback(request, |usage, completion| {
            let mut candidate =
                CompletedCellHeadPublicationV1::from_completion(pins, request, usage, completion)?;
            source.require_completed(
                candidate.binding.spec.artifact_digest,
                candidate.binding.binding_digest,
                candidate.use_digest,
            )?;
            let descriptor = source.origin().descriptor.clone();
            descriptor.require_candidate(&candidate)?;
            if usage.inputs().binding.spec.artifact_digest.into_array()
                != descriptor.parent_artifact
                || usage.inputs().binding.binding_digest.into_array() != descriptor.parent_binding
            {
                return Err(Error::Binding("aggregate recovered original parent"));
            }
            let baseline = candidate
                .pins
                .predecessor_closure
                .iter()
                .find(|v| v.manifest_digest.into_array() == descriptor.baseline.manifest_digest)
                .ok_or(Error::Binding("aggregate recovered fixed baseline"))?;
            if source_authority_seed::verify_baseline(
                owner,
                original_baseline,
                baseline,
                clock,
                source.current_head(),
            )? != descriptor.baseline
            {
                return Err(Error::Binding("aggregate original baseline ACK changed"));
            }
            candidate.source_authority_root = Some(CellHeadSourceAuthorityCommitmentV1::TwoDomain(
                descriptor.root()?,
            ));
            source.check_current()?;
            Ok(Self {
                candidate,
                descriptor,
            })
        })?
    }

    /// Read the actual original durable child ACK. No re-publish or new grant.
    pub fn read_current_publication_for_preparation(
        self,
        source: &CellHeadSourceAuthorityPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadSourceAuthorityV1, Error> {
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("aggregate recovery complete descriptor"));
        }
        source.require_completed(
            self.candidate.binding.spec.artifact_digest,
            self.candidate.binding.binding_digest,
            self.candidate.use_digest,
        )?;
        let published = self.candidate.read_acknowledged_checked(
            owner,
            original,
            source.current_head(),
            clock,
            || source.check_current().map_err(Into::into),
        )?;
        source.require_publication(&parent_use::identity(&published)?)?;
        Ok(PublishedCellHeadSourceAuthorityV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}

impl PublishedCellHeadSourceAuthorityV1 {
    pub fn load_shadow_for_preparation(
        self,
        source: &CellHeadSourceAuthorityPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadSourceAuthorityShadowV1, Error> {
        source.require_publication(&parent_use::identity(&self.published)?)?;
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("aggregate complete load descriptor"));
        }
        let shadow = self.published.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Into::into),
        )?;
        Ok(CellHeadSourceAuthorityShadowV1 {
            shadow,
            descriptor: self.descriptor,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceAuthorityPreparationAdmissionV1 {
    pub parent: CellHeadShadowAdmissionV1,
    pub source_authority_root: Digest32,
    pub current_source_lease_digests: [Digest32; 2],
    pub preparation_digest: Digest32,
}
#[derive(Debug)]
pub struct CellHeadSourceAuthorityPreparationAttemptV1<T> {
    pub admission: CellHeadSourceAuthorityPreparationAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

impl CellHeadSourceAuthorityShadowV1 {
    pub fn with_parent_preparation<T>(
        &mut self,
        source: &CellHeadSourceAuthorityPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &crate::CellHeadParentPreparationReadRequestV1,
        persist_admission: impl FnOnce(
            &CellHeadSourceAuthorityPreparationAdmissionV1,
        ) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadSourceAuthorityPreparationAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .shadow
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.shadow.published.candidate;
        let root = self.descriptor.root()?;
        if self.descriptor != source.origin().descriptor
            || candidate.source_authority_root
                != Some(CellHeadSourceAuthorityCommitmentV1::TwoDomain(root))
            || request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
            || request.preparation_digest != source.intent()
        {
            return Err(Error::Binding(
                "aggregate selected bytes/work/complete sources",
            ));
        }
        source.require_publication(&parent_use::identity(&self.shadow.published)?)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("aggregate exact selected CURRENT"));
        }
        let leases = source.lease_digests();
        let admission = CellHeadSourceAuthorityPreparationAdmissionV1 {
            parent: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.aggregate-prepare-read.v1",
                    root.as_array(),
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.preparation_digest.as_array(),
                    leases[0].as_array(),
                    leases[1].as_array(),
                ]),
                source_use_digest: candidate.use_digest,
                registry_head_digest: current.receipt().head_digest,
                registry_witness_digest: current.witness_digest(),
                artifact_owner_trust_digest: current.trust_digest(),
            },
            source_authority_root: root,
            current_source_lease_digests: leases,
            preparation_digest: request.preparation_digest,
        };
        cache.with_current(current, now, |_| ())?;
        persist_admission(&admission)?;
        source.check_current()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head()
            || current.witness_digest() != admission.parent.registry_witness_digest
        {
            return Err(Error::Binding("aggregate CURRENT changed during admission"));
        }
        let next = self
            .shadow
            .attempted_parent_reads
            .checked_add(1)
            .ok_or(Error::Binding(
                "aggregate parent callback counter exhausted",
            ))?;
        let outcome = cache.with_current(current, now, |bytes| {
            source.check_current()?;
            if bytes != candidate.payload {
                return Err(Error::Binding("aggregate selected payload differs"));
            }
            self.shadow.attempted_parent_reads = next;
            Ok::<_, Error>(consume(CurrentCellHeadParentV1 {
                artifact: &candidate.artifact,
                binding: &candidate.binding,
            }))
        })??;
        let source_postcheck = source.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.shadow
                .published
                .require_current(owner, &current, now)?;
            if current.receipt().head_digest != source.current_head() {
                return Err(Error::Binding("aggregate final CURRENT pin changed"));
            }
            cache.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.shadow.cache = Some(cache);
        }
        Ok(CellHeadSourceAuthorityPreparationAttemptV1 {
            admission,
            outcome,
            source_postcheck,
            artifact_postcheck,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
            candidate_adopted: false,
        })
    }
}

impl PublishedCellHeadSourceAuthorityV1 {
    /// Re-observe the actual acknowledged child under newly current aggregate
    /// ParentUse; old Replay is not consulted or renewed. This is descriptive.
    pub fn observe_current_origin(
        &self,
        source: &crate::CellHeadSourceAuthorityEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadSourceAuthorityPreviewV1, Error> {
        source.require_publication(&parent_use::identity(&self.published)?)?;
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding(
                "aggregate reauthorization complete descriptor",
            ));
        }
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("aggregate reauthorization exact CURRENT"));
        }
        source.check_current()?;
        Ok(CellHeadSourceAuthorityPreviewV1 {
            origin: source.origin().clone(),
        })
    }
}

#[path = "cell_head_source_authority_successor.rs"]
mod successor;
pub use successor::CellHeadSourceAuthorityPreparedSuccessorV1;
pub use successor::CellHeadSourceAuthoritySuccessorSeedV1;
pub use successor::CellHeadThreeSourceAuthorityAdmissionV1;
pub use successor::CellHeadThreeSourceAuthorityOriginV1;
pub use successor::CellHeadThreeSourceAuthorityParentAttemptV1;
pub use successor::CellHeadThreeSourceAuthorityPreviewV1;
pub use successor::CellHeadThreeSourceAuthorityShadowV1;
pub use successor::CompletedCellHeadThreeSourceAuthorityV1;
pub use successor::PublishedCellHeadThreeSourceAuthorityV1;
