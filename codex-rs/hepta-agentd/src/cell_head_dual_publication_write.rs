//! Original durable Artifact write and independent postchecks for the new purpose.
use super::*;
use crate::CellHeadDualModelUpdateLeaseV1;
use crate::CellHeadDualPublicationEntryV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;

impl CompletedCellHeadDualPublicationV1 {
    pub(crate) fn require_request(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), Error> {
        let manifest = &request.admission.validated_manifest;
        let value = &manifest.manifest;
        if validate_artifact_manifest_v2(value.clone(), value.created_at)? != *manifest
            || value != &self.manifest(value.created_at, value.expires_at)?
            || request.payload != self.payload
        {
            return Err(Error::Binding("exact dual manifest and original payload"));
        }
        Ok(())
    }
}
impl CellHeadDualPublicationEntryV1<'_, '_> {
    /// Actual original-owner completion, source scope, new publication purpose
    /// and Artifact writer are all needed. The complete ACK survives refusal.
    pub fn publish(
        &self,
        completed: &CellHeadDualCompletedEntryV1<'_>,
        model: &CellHeadDualModelUpdateLeaseV1,
        owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadDualArtifactV1, Error> {
        self.require_operation(&request)?;
        let candidate = self.preview.candidate.clone();
        candidate.require_request(&request)?;
        let manifest = request.admission.validated_manifest.clone();
        let storage_binding = request.signed_current_head.binding;
        let trust_digest = owner.trust_digest();
        let admission = (|| {
            self.require_completed(completed, model)?;
            let now = clock.now_unix_ms()? / 1000;
            validate_artifact_manifest_v2(manifest.manifest.clone(), now)?;
            let current = owner.current_registry_view(now)?;
            owner.revalidate_current_registry_view(&current, now)?;
            if current.receipt().head_digest != request.expected_registry_predecessor_head {
                return Err(Error::Binding("exact Artifact predecessor CURRENT"));
            }
            candidate.lineage.require_current(owner, &current, now)?;
            request.now = clock.now_unix_ms()? / 1000;
            self.require_completed(completed, model)?;
            Ok::<_, Error>(())
        })();
        if let Err(cause) = admission {
            return Err(Error::PublicationRefused {
                cause: Box::new(cause),
                historical_readback: owner.acknowledged_publication_receipt(&request),
            });
        }
        let receipt = match owner.publish(request.clone()) {
            Ok(receipt) => receipt,
            Err(cause) => {
                return Err(Error::PublicationRefused {
                    cause: Box::new(cause.into()),
                    historical_readback: owner.acknowledged_publication_receipt(&request),
                });
            }
        };
        let published = PublishedCellHeadDualArtifactV1 {
            candidate,
            manifest,
            receipt,
            storage_binding,
            trust_digest,
            source: self.preview.source.clone(),
        };
        // Both checks actually execute; a source refusal does not suppress the
        // independent Artifact result or erase the already durable receipt.
        let source_postcheck = self.require_completed(completed, model);
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            published.require_current(owner, &current, now)
        })();
        if source_postcheck.is_err() || artifact_postcheck.is_err() {
            return Err(Error::AcknowledgedUnavailable {
                receipt: Box::new(published.receipt),
                source_postcheck: source_postcheck.map_err(Box::new),
                artifact_postcheck: artifact_postcheck.map_err(Box::new),
            });
        }
        Ok(published)
    }
}
impl PublishedCellHeadDualArtifactV1 {
    pub(crate) fn require_current(
        &self,
        owner: &LearningArtifactOwnerService,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), Error> {
        owner.revalidate_current_registry_view(current, now)?;
        if !owner.status(now).ready
            || current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
            || current
                .registry()
                .manifest(&self.manifest.manifest.artifact_id)
                != Some(&lineage::projection(&self.manifest))
            || !current
                .registry()
                .is_eligible(&self.manifest.manifest.artifact_id)
            || validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)? != self.manifest
            || owner
                .withdrawal_registry()
                .admit_manifest(self.manifest.manifest.clone(), now)?
                != self.manifest
            || self.source.digest()? != self.candidate.source_root
            || !current
                .registry()
                .records()
                .iter()
                .any(|r| r.chain_digest == self.receipt.registry_head_digest)
        {
            return Err(Error::Binding(
                "current dual publication owner and source commitment",
            ));
        }
        self.candidate.lineage.require_current(owner, current, now)
    }
}
