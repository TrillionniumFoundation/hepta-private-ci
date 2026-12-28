//! Restore a retained original preimage, never infer one from an old commitment.

use super::*;
use crate::ArtifactManifest;
use crate::CreateOnlyArtifactFile;
use crate::manifest_provenance::MAX_PROVENANCE_BYTES;
use crate::manifest_provenance::decode;
use crate::manifest_provenance::envelope_from_canonical_preimage;

/// Bounded, process-local preparation. This opaque value is not an authorization.
#[derive(Debug)]
pub struct ManifestProvenanceRestorePlanV1 {
    pub(crate) expected_current: SignedCurrentArtifactHeadV1,
    pub(crate) prepared_at: u64,
    trust_digest: Digest32,
    artifact_id: StableId,
    envelope: Vec<u8>,
}

/// Observation of one exact immutable sidecar; no source or FinalUse authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ManifestProvenanceRestoreReceiptV1 {
    pub artifact_id: StableId,
    pub support_digest: Digest32,
    pub observed_current: SignedCurrentArtifactHeadV1,
    pub trust_digest: Digest32,
    pub encoded_bytes: usize,
    pub authority: AuthorityPosture,
}

impl LearningArtifactOwnerHost {
    pub(crate) fn prepare_restore_manifest_provenance_v1(
        &self,
        expected_current: &SignedCurrentArtifactHeadV1,
        artifact_id: &StableId,
        original: &[u8],
        now: u64,
    ) -> Result<ManifestProvenanceRestorePlanV1, ArtifactOwnerHostError> {
        let target = self.manifest_provenance_restore_target(expected_current, artifact_id, now)?;
        Ok(ManifestProvenanceRestorePlanV1 {
            expected_current: expected_current.clone(),
            prepared_at: now,
            trust_digest: self.trust_digest(),
            artifact_id: artifact_id.clone(),
            envelope: envelope_from_canonical_preimage(original, &target)?,
        })
    }

    pub(crate) fn restore_manifest_provenance_v1(
        &self,
        plan: &ManifestProvenanceRestorePlanV1,
        now: u64,
    ) -> Result<ManifestProvenanceRestoreReceiptV1, ArtifactOwnerHostError> {
        if now < plan.prepared_at || self.trust_digest() != plan.trust_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let target = self.manifest_provenance_restore_target(
            &plan.expected_current,
            &plan.artifact_id,
            now,
        )?;
        decode(&plan.envelope, &target)?;
        let directory = "manifest-provenance-v1";
        ensure_real_directory(&self.root, directory)?;
        let relative = PathBuf::from(directory).join(format!("{}.manifest", target.support_digest));
        match CreateOnlyArtifactFile::create_beneath_trusted_root(&self.root, &relative) {
            Ok(mut file) => {
                file.0
                    .write_all(&plan.envelope)
                    .and_then(|()| file.0.sync_all())
                    .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
            }
            Err(crate::ArtifactStorageError::AlreadyExists) => {}
            Err(error) => return Err(error.into()),
        }
        // Reopen through the existing private/regular/single-link/inode checks.
        // A partial or different existing file is never truncated or repaired.
        let path = self.root.join(relative);
        let mut file = open_owner_file(&path)?;
        match file.try_lock_shared() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => return Err(ArtifactOwnerHostError::WriterFenceBusy),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        let mut actual = Vec::new();
        (&mut file)
            .take(MAX_PROVENANCE_BYTES as u64 + 1)
            .read_to_end(&mut actual)?;
        verify_owner_file(&file, &path)?;
        if actual.len() > MAX_PROVENANCE_BYTES {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        if actual != plan.envelope {
            return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch);
        }
        sync_recovered_owner_file(&file, &path)?;
        sync_owner_directory(&self.root.join(directory))?;
        self.manifest_provenance_restore_target(&plan.expected_current, &plan.artifact_id, now)?;
        Ok(ManifestProvenanceRestoreReceiptV1 {
            artifact_id: plan.artifact_id.clone(),
            support_digest: target.support_digest,
            observed_current: plan.expected_current.clone(),
            trust_digest: plan.trust_digest,
            encoded_bytes: actual.len(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn manifest_provenance_restore_target(
        &self,
        expected_current: &SignedCurrentArtifactHeadV1,
        artifact_id: &StableId,
        now: u64,
    ) -> Result<ArtifactManifest, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        if !self.recovery_required_operations()?.is_empty() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let view = self.current_registry_view(now)?;
        if view.signed_head() != expected_current {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        view.registry()
            .manifest(artifact_id)
            .cloned()
            .ok_or(ArtifactOwnerHostError::ManifestProvenanceMismatch)
    }
}

#[cfg(test)]
#[path = "owner_manifest_provenance_restore_tests.rs"]
mod tests;
