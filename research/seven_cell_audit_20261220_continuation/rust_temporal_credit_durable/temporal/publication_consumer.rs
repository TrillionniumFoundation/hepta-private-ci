//! Read-only current use of a genuinely published temporal candidate.
//! This module owns neither selection nor activation. The embedding journals
//! admission before the numerical call and retains both later observations.

use super::*;
use std::fs::File;
use std::time::Instant;

pub type TemporalActionConsumerResultV1<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalActionConsumptionAdmissionV1 {
    pub artifact_digest: Digest32,
    pub binding_digest: Digest32,
    pub request_digest: Digest32,
    pub source_use_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub registry_witness_digest: Digest32,
    pub artifact_owner_trust_digest: Digest32,
}

/// A numerical result is historical even when a subsequent check refuses reuse.
#[derive(Debug)]
pub struct TemporalActionConsumptionAttemptV1 {
    pub admission: TemporalActionConsumptionAdmissionV1,
    pub numerical: CellActionHeadAttemptV1,
    pub source_postcheck: Result<AdmittedHeadSourceReceiptV1, Error>,
    pub artifact_postcheck: TemporalActionConsumerResultV1<RegistrySnapshotReceipt>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

/// Private construction re-reads the original Completed attempt and actual ACK.
/// This is an immutable artifact consumer, not a policy installation or permit.
pub struct PublishedTemporalActionHeadV1 {
    candidate: PreparedTemporalActionHeadPublicationV1,
    manifest: ValidatedArtifactManifestV2,
    receipt: ArtifactPublicationReceiptV1,
    storage_binding: Digest32,
    trust_digest: Digest32,
    model: FrozenCellActionHeadV1<CellActivationIdentityEncoderV1>,
    cache: Option<RevalidatingCandidate>,
    attempted_executions: u64,
}

impl PreparedTemporalActionHeadPublicationV1 {
    /// The request must be the exact previously acknowledged publication. This
    /// read does not re-publish, acquire a writer lease, or synthesize a receipt.
    #[allow(clippy::too_many_arguments)]
    pub fn load_published<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>(
        self,
        journal: &mut TemporalCreditJournalV1<W>,
        source: &mut TemporalActionPublicationSourceV1<'_, A>,
        owner: &LearningArtifactOwnerService,
        issued: &LearningArtifactPublishRequestV1,
        snapshot: File,
        payload: File,
        mut clock_seconds: impl FnMut() -> TemporalActionConsumerResultV1<u64>,
    ) -> TemporalActionConsumerResultV1<PublishedTemporalActionHeadV1> {
        let manifest = issued.admission.validated_manifest.clone();
        let value = &manifest.manifest;
        if validate_artifact_manifest_v2(value.clone(), value.created_at)? != manifest
            || value != &self.manifest(value.created_at, value.expires_at)
            || issued.payload.as_slice() != self.payload()
        {
            return Err(Error::Binding("exact completed publication request").into());
        }
        self.require_source(journal, source, owner, clock_seconds()?)?;
        let receipt = owner
            .acknowledged_publication_receipt(issued)?
            .ok_or(Error::Binding("original publication has no ACK"))?;
        let now = clock_seconds()?;
        self.require_artifact(owner, &manifest, now)?;
        let current = owner.current_registry_view(now)?;
        if current.receipt().binding != issued.signed_current_head.binding
            || !current
                .registry()
                .records()
                .iter()
                .any(|record| record.chain_digest == receipt.registry_head_digest)
        {
            return Err(Error::Binding("acknowledged publication registry prefix").into());
        }
        let loaded = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: lineage::projection(&manifest),
            },
        )?;
        if loaded.bytes() != self.payload() {
            return Err(Error::Binding("published temporal native bytes").into());
        }
        let model = FrozenCellActionHeadV1::from_activation_identity_bytes(
            loaded.bytes(),
            self.binding.spec.clone(),
        )?;
        if model.binding() != self.binding() {
            return Err(Error::Binding("published temporal action binding").into());
        }
        let mut cache = RevalidatingCandidate::new(loaded);
        cache.with_current(current, |_| ())?;
        self.require_source(journal, source, owner, clock_seconds()?)?;
        Ok(PublishedTemporalActionHeadV1 {
            candidate: self,
            manifest,
            receipt,
            storage_binding: issued.signed_current_head.binding,
            trust_digest: owner.trust_digest(),
            model,
            cache: Some(cache),
            attempted_executions: 0,
        })
    }
}

impl PublishedTemporalActionHeadV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.model.binding()
    }
    pub fn artifact_id(&self) -> &StableId {
        &self.manifest.manifest.artifact_id
    }
    pub fn source_use_digest(&self) -> Digest32 {
        self.candidate.handoff.training_use_digest
    }
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.receipt
    }
    pub fn attempted_executions(&self) -> u64 {
        self.attempted_executions
    }

    fn current_artifact(
        &self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> TemporalActionConsumerResultV1<VerifiedCurrentRegistryViewV1> {
        self.candidate
            .require_artifact(owner, &self.manifest, now)?;
        let current = owner.current_registry_view(now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
            || !current
                .registry()
                .records()
                .iter()
                .any(|record| record.chain_digest == self.receipt.registry_head_digest)
        {
            return Err(Error::Binding("current original publication owner").into());
        }
        Ok(current)
    }

    /// Every observation uses the real source authorization, original temporal
    /// journal, bundle owner and artifact owner. Failure closes this cache.
    pub fn check_current<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>(
        &mut self,
        journal: &mut TemporalCreditJournalV1<W>,
        source: &mut TemporalActionPublicationSourceV1<'_, A>,
        owner: &LearningArtifactOwnerService,
        mut clock_seconds: impl FnMut() -> TemporalActionConsumerResultV1<u64>,
    ) -> TemporalActionConsumerResultV1<()> {
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.candidate
            .require_source(journal, source, owner, clock_seconds()?)?;
        cache.with_current(self.current_artifact(owner, clock_seconds()?)?, |_| ())?;
        self.candidate
            .require_source(journal, source, owner, clock_seconds()?)?;
        self.cache = Some(cache);
        Ok(())
    }

    /// Persist admission in the host's original durable attempt before entering
    /// the numerical callback. Admission I/O cannot extend source authority.
    /// Any failed precheck closes this instance; a later failure retains output
    /// and separately reports each postcheck. There is no automatic retry.
    #[allow(clippy::too_many_arguments)]
    pub fn execute_current<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>(
        &mut self,
        journal: &mut TemporalCreditJournalV1<W>,
        source: &mut TemporalActionPublicationSourceV1<'_, A>,
        owner: &LearningArtifactOwnerService,
        mut clock_seconds: impl FnMut() -> TemporalActionConsumerResultV1<u64>,
        request: &CellActionHeadRequestV1,
        persist_admission: impl FnOnce(
            &TemporalActionConsumptionAdmissionV1,
        ) -> TemporalActionConsumerResultV1<()>,
    ) -> TemporalActionConsumerResultV1<TemporalActionConsumptionAttemptV1> {
        let started = Instant::now();
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.candidate
            .require_source(journal, source, owner, clock_seconds()?)?;
        let request_digest = request.digest_for(self.binding())?;
        let current = self.current_artifact(owner, clock_seconds()?)?;
        let admission = TemporalActionConsumptionAdmissionV1 {
            artifact_digest: self.binding().spec.artifact_digest,
            binding_digest: self.binding().binding_digest,
            request_digest,
            source_use_digest: self.source_use_digest(),
            registry_head_digest: current.receipt().head_digest,
            registry_witness_digest: current.witness_digest(),
            artifact_owner_trust_digest: current.trust_digest(),
        };
        cache.with_current(current, |_| ())?;
        persist_admission(&admission)?;
        self.candidate
            .require_source(journal, source, owner, clock_seconds()?)?;
        let current = self.current_artifact(owner, clock_seconds()?)?;
        if current.receipt().head_digest != admission.registry_head_digest
            || current.witness_digest() != admission.registry_witness_digest
        {
            return Err(Error::Binding("Artifact CURRENT changed during admission").into());
        }
        let next = self
            .attempted_executions
            .checked_add(1)
            .ok_or(Error::Binding("temporal consumption counter exhausted"))?;
        let numerical = cache.with_current(current, |_| {
            self.candidate
                .require_source(journal, source, owner, clock_seconds()?)?;
            self.attempted_executions = next;
            Ok::<_, Box<dyn std::error::Error + Send + Sync>>(self.model.execute(request))
        })??;
        let source_postcheck = clock_seconds()
            .map_err(|_| Error::Binding("post-execution source clock"))
            .and_then(|now| self.candidate.require_source(journal, source, owner, now));
        let artifact_postcheck = (|| {
            let current = self.current_artifact(owner, clock_seconds()?)?;
            let receipt = current.receipt();
            cache.with_current(current, |_| ())?;
            Ok(receipt)
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.cache = Some(cache);
        }
        Ok(TemporalActionConsumptionAttemptV1 {
            admission,
            numerical,
            source_postcheck,
            artifact_postcheck,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
