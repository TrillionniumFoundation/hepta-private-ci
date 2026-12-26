//! Current all-source consumption and original-ACK recovery of the tagged child.
use super::*;
use crate::CellHeadThreeSourceAuthorityEntryV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_types::AuthorityPosture;
use std::time::Instant;

impl CompletedCellHeadThreeSourceAuthorityV1 {
    /// Reconstruct descriptions from the real original completed journal.
    /// All source purposes already come from the current three-source entry.
    pub fn read_completed_for_current<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadThreeSourceAuthorityEntryV1<'_>,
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
                != descriptor.parent.candidate_artifact
                || usage.inputs().binding.binding_digest.into_array()
                    != descriptor.parent.candidate_binding
            {
                return Err(Error::Binding("three-source recovered original parent"));
            }
            let baseline = candidate
                .pins
                .predecessor_closure
                .iter()
                .find(|v| {
                    v.manifest_digest.into_array() == descriptor.parent.baseline.manifest_digest
                })
                .ok_or(Error::Binding("three-source recovered fixed baseline"))?;
            if source_authority_seed::verify_baseline(
                owner,
                original_baseline,
                baseline,
                clock,
                source.current_head(),
            )? != descriptor.parent.baseline
            {
                return Err(Error::Binding("three-source original baseline ACK changed"));
            }
            candidate.source_authority_root = Some(
                CellHeadSourceAuthorityCommitmentV1::ThreeDomain(descriptor.root()?),
            );
            source.check_current()?;
            Ok(Self {
                candidate,
                descriptor,
            })
        })?
    }

    /// Read the actual original durable child ACK. No re-publish or new grant.
    pub fn read_current_publication(
        self,
        source: &CellHeadThreeSourceAuthorityEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadThreeSourceAuthorityV1, Error> {
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("three-source recovery complete descriptor"));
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
        Ok(PublishedCellHeadThreeSourceAuthorityV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}

impl PublishedCellHeadThreeSourceAuthorityV1 {
    pub fn load_shadow(
        self,
        source: &CellHeadThreeSourceAuthorityEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadThreeSourceAuthorityShadowV1, Error> {
        source.require_publication(&parent_use::identity(&self.published)?)?;
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("three-source complete load descriptor"));
        }
        let shadow = self.published.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Into::into),
        )?;
        Ok(CellHeadThreeSourceAuthorityShadowV1 {
            shadow,
            descriptor: self.descriptor,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadThreeSourceAuthorityAdmissionV1 {
    pub parent: CellHeadShadowAdmissionV1,
    pub source_authority_root: Digest32,
    pub current_source_lease_digests: [Digest32; 3],
    pub successor_work_digest: Digest32,
}
#[derive(Debug)]
pub struct CellHeadThreeSourceAuthorityParentAttemptV1<T> {
    pub admission: CellHeadThreeSourceAuthorityAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

/// The ordinary shadow stays private. No C-only execution/parent method escapes.
pub struct CellHeadThreeSourceAuthorityShadowV1 {
    shadow: CellHeadPublishedShadowV1,
    descriptor: ThreeSourceDescriptor,
}
impl CellHeadThreeSourceAuthorityShadowV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.shadow.binding()
    }

    pub fn with_parent<T>(
        &mut self,
        source: &CellHeadThreeSourceAuthorityEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadThreeSourceAuthorityAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadThreeSourceAuthorityParentAttemptV1<T>, Error> {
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
                != Some(CellHeadSourceAuthorityCommitmentV1::ThreeDomain(root))
            || request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
            || request.successor_work_digest != source.work()
        {
            return Err(Error::Binding(
                "three-source selected bytes/work/complete sources",
            ));
        }
        source.require_publication(&parent_use::identity(&self.shadow.published)?)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("three-source exact selected CURRENT"));
        }
        let leases = source.lease_digests();
        let admission = CellHeadThreeSourceAuthorityAdmissionV1 {
            parent: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.three-source-parent-read.v1",
                    root.as_array(),
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.successor_work_digest.as_array(),
                    leases[0].as_array(),
                    leases[1].as_array(),
                    leases[2].as_array(),
                ]),
                source_use_digest: candidate.use_digest,
                registry_head_digest: current.receipt().head_digest,
                registry_witness_digest: current.witness_digest(),
                artifact_owner_trust_digest: current.trust_digest(),
            },
            source_authority_root: root,
            current_source_lease_digests: leases,
            successor_work_digest: request.successor_work_digest,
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
            return Err(Error::Binding(
                "three-source CURRENT changed during admission",
            ));
        }
        let next = self
            .shadow
            .attempted_parent_reads
            .checked_add(1)
            .ok_or(Error::Binding(
                "three-source parent callback counter exhausted",
            ))?;
        let outcome = cache.with_current(current, now, |bytes| {
            source.check_current()?;
            if bytes != candidate.payload {
                return Err(Error::Binding("three-source selected payload differs"));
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
                return Err(Error::Binding("three-source final CURRENT pin changed"));
            }
            cache.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.shadow.cache = Some(cache);
        }
        Ok(CellHeadThreeSourceAuthorityParentAttemptV1 {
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
