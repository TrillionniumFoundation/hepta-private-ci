//! Full V2 provenance from immutable private owner files.
use super::admissions::CurrentArtifactProvenance;
use super::*;
use crate::ArtifactManifest;
use crate::read_artifact_admission_by_digest;
use crate::read_artifact_admission_by_manifest_digest;
use std::collections::BTreeSet;

impl ArtifactOwnerStoreReader<'_> {
    pub(super) fn validate_checkpoint_admission(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<WithdrawalBoundArtifactAdmissionV3, ArtifactOwnerHostError> {
        let path = self
            .root
            .join("admissions")
            .join(format!("{}.bin", checkpoint.admission_digest));
        let file = open_owner_file(&path)?;
        let admission =
            read_artifact_admission_by_digest(file.try_clone()?, checkpoint.admission_digest)?;
        verify_owner_file(&file, &path)?;
        if admission.withdrawal_scope_digest != checkpoint.withdrawal_scope_digest
            || admission.withdrawal_head_digest != checkpoint.withdrawal_head_digest
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let index = self.manifest_admission_path(admission.validated_manifest.manifest_digest);
        let file = open_owner_file(&index)?;
        let indexed = read_artifact_admission_by_manifest_digest(
            file.try_clone()?,
            admission.validated_manifest.manifest_digest,
        )?;
        verify_owner_file(&file, &index)?;
        if indexed.validated_manifest != admission.validated_manifest
            || indexed.withdrawal_scope_digest != admission.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::ProvenanceMismatch);
        }
        Ok(admission)
    }

    pub(super) fn validate_parent_provenance(
        &self,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        registry: &ArtifactRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.check_parent_provenance(admission, registry, /*require_eligible*/ true)
    }

    fn check_parent_provenance(
        &self,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        registry: &ArtifactRegistry,
        require_eligible: bool,
    ) -> Result<(), ArtifactOwnerHostError> {
        let child = &admission.validated_manifest.manifest;
        for predecessor_id in &child.predecessor_ids {
            let parent = registry
                .manifest(predecessor_id)
                .ok_or(ArtifactOwnerHostError::ProvenanceMismatch)?;
            if (require_eligible && !registry.is_eligible(predecessor_id))
                || parent.generation >= child.generation
                || parent.kind != child.kind
                || parent.objective_digest != child.objective_class_digest
            {
                return Err(ArtifactOwnerHostError::ProvenanceMismatch);
            }
            let stored = self.read_manifest_admission(parent)?;
            if stored.withdrawal_scope_digest != admission.withdrawal_scope_digest
                || !stored
                    .validated_manifest
                    .manifest
                    .source_dataset_digests
                    .iter()
                    .all(|dataset| child.source_dataset_digests.contains(dataset))
            {
                return Err(ArtifactOwnerHostError::ProvenanceMismatch);
            }
        }
        Ok(())
    }

    pub(super) fn current_provenance(
        &self,
        registry: &ArtifactRegistry,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<CurrentArtifactProvenance, ArtifactOwnerHostError> {
        if withdrawals.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest) {
            return Err(ArtifactOwnerHostError::ProvenanceMismatch);
        }
        let mut ineligible = BTreeSet::new();
        let mut unavailable = BTreeSet::new();
        let mut seen = BTreeSet::new();
        let mut source_datasets = BTreeMap::new();
        let mut eligible_until: Option<u64> = None;
        for record in registry.records() {
            let ArtifactEvent::Register { manifest, .. } = &record.event else {
                continue;
            };
            let admission = self.read_manifest_admission(manifest)?;
            let full = &admission.validated_manifest.manifest;
            if admission.withdrawal_scope_digest != self.verifier.trust.withdrawal_scope_digest
                || full
                    .predecessor_ids
                    .iter()
                    .any(|parent| !seen.contains(parent))
            {
                return Err(ArtifactOwnerHostError::ProvenanceMismatch);
            }
            // Current exclusions are an overlay. A withdrawn parent may already
            // be ineligible in V1 history; all full V2 parents still propagate.
            self.check_parent_provenance(&admission, registry, /*require_eligible*/ false)?;
            let excluded = withdrawals.admit_manifest(full.clone(), now).is_err()
                || full
                    .predecessor_ids
                    .iter()
                    .any(|parent| unavailable.contains(parent));
            if excluded {
                ineligible.insert(manifest.artifact_id.clone());
            }
            if excluded || !registry.is_eligible(&manifest.artifact_id) {
                unavailable.insert(manifest.artifact_id.clone());
            } else {
                eligible_until =
                    Some(eligible_until.map_or(full.expires_at, |at| at.min(full.expires_at)));
            }
            source_datasets.insert(
                manifest.artifact_id.clone(),
                full.source_dataset_digests.iter().copied().collect(),
            );
            seen.insert(manifest.artifact_id.clone());
        }
        Ok(CurrentArtifactProvenance {
            ineligible,
            source_datasets,
            eligible_until,
        })
    }

    pub(super) fn read_manifest_admission(
        &self,
        manifest: &ArtifactManifest,
    ) -> Result<WithdrawalBoundArtifactAdmissionV3, ArtifactOwnerHostError> {
        let path = self.manifest_admission_path(manifest.support_digest);
        let file = open_owner_file(&path)?;
        let admission =
            read_artifact_admission_by_manifest_digest(file.try_clone()?, manifest.support_digest)?;
        verify_owner_file(&file, &path)?;
        let v2 = &admission.validated_manifest.manifest;
        let projected_parent = if v2.predecessor_ids.len() == 1 {
            v2.predecessor_ids.first()
        } else {
            None
        };
        if v2.artifact_id != manifest.artifact_id
            || v2.kind != manifest.kind
            || v2.generation != manifest.generation
            || projected_parent != manifest.predecessor_id.as_ref()
            || v2.bytes_digest != manifest.content_digest
            || v2.objective_class_digest != manifest.objective_digest
            || v2.compatibility_digest != manifest.compatibility_digest
            || v2.producer_id != manifest.producer_id
            || v2.encoded_size_bytes != manifest.encoded_size_bytes
        {
            return Err(ArtifactOwnerHostError::ProvenanceMismatch);
        }
        Ok(admission)
    }

    pub(super) fn manifest_admission_path(&self, manifest_digest: Digest32) -> PathBuf {
        self.root
            .join("admissions")
            .join(format!("{manifest_digest}.manifest"))
    }
}
