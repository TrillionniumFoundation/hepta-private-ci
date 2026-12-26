//! Actual Artifact recovery and bounded parent read for separate Prepare.
use super::*;
use crate::CellHeadParentPreparationEntryV1;
use crate::CellHeadParentUseEntryV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_types::AuthorityPosture;
use std::time::Instant;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentPreparationReadRequestV1 {
    pub artifact_digest: Digest32,
    pub binding_digest: Digest32,
    pub preparation_digest: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentPreparationAdmissionV1 {
    pub parent: CellHeadShadowAdmissionV1,
    pub origin_digest: Digest32,
    pub current_preparation_lease_digest: Digest32,
    pub preparation_digest: Digest32,
}
#[derive(Debug)]
pub struct CellHeadParentPreparationAttemptV1<T> {
    pub admission: CellHeadParentPreparationAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

impl CompletedCellHeadPublicationV1 {
    /// Read the actual original strict completion under a current Prepare.
    /// A descriptive route or origin cannot construct this live entry.
    pub fn read_completed_for_preparation<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadParentPreparationEntryV1<'_>,
    ) -> Result<Self, Error> {
        source.check_current()?;
        journal.with_completed_readback(request, |usage, completion| {
            let completed = Self::from_completion(pins, request, usage, completion)?;
            source.require_completed(
                completed.binding.spec.artifact_digest,
                completed.binding.binding_digest,
                completed.use_digest,
            )?;
            Ok(completed)
        })?
    }

    /// Recover from the owner's durable ACK without resending a publication.
    /// Both fresh CURRENT reads must equal the explicit independently selected
    /// head; actual ACK, complete ancestors and exact original bytes remain
    /// authenticated by the original Artifact owner.
    pub fn read_current_publication_for_preparation(
        self,
        source: &CellHeadParentPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        expected_current_head: Digest32,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadArtifactV1, Error> {
        source.require_completed(
            self.binding.spec.artifact_digest,
            self.binding.binding_digest,
            self.use_digest,
        )?;
        if expected_current_head != source.current_head() {
            return Err(Error::Binding("Prepare recovery selected CURRENT differs"));
        }
        let published =
            self.read_acknowledged_checked(owner, original, expected_current_head, clock, || {
                source.check_current().map_err(Into::into)
            })?;
        source.require_recovered_publication(&parent_use::identity(&published)?)?;
        Ok(published)
    }
}

impl PublishedCellHeadArtifactV1 {
    /// Load exact published bytes under the same new derived-purpose borrow.
    /// The old source grant is not reissued and historical grants remain data.
    pub fn load_shadow_for_preparation(
        self,
        source: &CellHeadParentPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadPublishedShadowV1, Error> {
        source.require_recovered_publication(&parent_use::identity(&self)?)?;
        self.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Into::into),
        )
    }
}

impl CellHeadPublishedShadowV1 {
    /// Re-observe actual ACK/source identity under the already granted exact
    /// ParentUse. This descriptive preview cannot issue a new permission.
    pub fn observe_parent_reauthorization(
        &mut self,
        source: &CellHeadParentUseEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadParentUsePublicationOriginV1, Error> {
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let identity = parent_use::identity(&self.published)?;
        source.require_recovered_publication(&identity)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("reauthorization exact CURRENT pin"));
        }
        cache.with_current(current, now, |bytes| {
            if bytes != self.published.candidate.payload {
                return Err(Error::Binding("reauthorization actual parent bytes"));
            }
            Ok::<_, Error>(())
        })??;
        let origin = source.observed_publication_origin(identity)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("reauthorization final CURRENT pin"));
        }
        cache.with_current(current, now, |_| ())?;
        source.check_current()?;
        self.cache = Some(cache);
        Ok(origin)
    }

    /// Current explicit preparation only; this does not authorize a fit. The
    /// actual selected parent, original ACK, manifest and ancestors stay current.
    pub fn with_parent_preparation<T>(
        &mut self,
        source: &CellHeadParentPreparationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentPreparationReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadParentPreparationAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadParentPreparationAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.published.candidate;
        if request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
        {
            return Err(Error::Binding("preparation parent bytes or interpretation"));
        }
        source.require_publication(
            &parent_use::identity(&self.published)?,
            request.preparation_digest,
        )?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("preparation parent exact CURRENT pin"));
        }
        let admission = CellHeadParentPreparationAdmissionV1 {
            parent: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.prepare-successor-read.v1",
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.preparation_digest.as_array(),
                    source.lease_digest().as_array(),
                ]),
                source_use_digest: candidate.use_digest,
                registry_head_digest: current.receipt().head_digest,
                registry_witness_digest: current.witness_digest(),
                artifact_owner_trust_digest: current.trust_digest(),
            },
            origin_digest: source.origin_digest()?,
            current_preparation_lease_digest: source.lease_digest(),
            preparation_digest: request.preparation_digest,
        };
        cache.with_current(current, now, |_| ())?;
        persist_admission(&admission)?;
        source.check_current()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head()
            || current.witness_digest() != admission.parent.registry_witness_digest
        {
            return Err(Error::Binding(
                "preparation parent CURRENT changed during admission",
            ));
        }
        let next = self
            .attempted_parent_reads
            .checked_add(1)
            .ok_or(Error::Binding(
                "preparation parent callback counter exhausted",
            ))?;
        let outcome = cache.with_current(current, now, |bytes| {
            source.check_current()?;
            if bytes != candidate.payload {
                return Err(Error::Binding("preparation parent payload differs"));
            }
            self.attempted_parent_reads = next;
            Ok::<_, Error>(consume(CurrentCellHeadParentV1 {
                artifact: &candidate.artifact,
                binding: &candidate.binding,
            }))
        })??;
        let source_postcheck = source.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            if current.receipt().head_digest != source.current_head() {
                return Err(Error::Binding("preparation parent final CURRENT changed"));
            }
            cache.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.cache = Some(cache);
        }
        Ok(CellHeadParentPreparationAttemptV1 {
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
