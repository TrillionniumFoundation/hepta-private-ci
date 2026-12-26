//! The existing publisher produces provenance; dataset preparation consumes it.

use super::*;
use crate::CreateOnlyArtifactFile;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;
use crate::dataset_revocation::prepare_dataset_revocation_for_targets;
use crate::manifest_provenance::MAX_PROVENANCE_BYTES;
use crate::manifest_provenance::decode;
use crate::manifest_provenance::encode;

const DIRECTORY: &str = "manifest-provenance-v1";

impl LearningArtifactOwnerHost {
    pub(super) fn persist_manifest_provenance(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        let value = &transaction.intent().admission.validated_manifest;
        if registry.manifest(&value.manifest.artifact_id) != Some(&value.compatibility_manifest()) {
            return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch);
        }
        let bytes = encode(value)?;
        ensure_real_directory(&self.root, DIRECTORY)?;
        let relative = PathBuf::from(DIRECTORY).join(format!("{}.manifest", value.manifest_digest));
        match CreateOnlyArtifactFile::create_beneath_trusted_root(&self.root, &relative) {
            Ok(mut file) => {
                file.0
                    .write_all(&bytes)
                    .and_then(|()| file.0.sync_all())
                    .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
            }
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let path = self.root.join(&relative);
                let (file, existing) = open_small_record(&path, MAX_PROVENANCE_BYTES)?;
                if existing != bytes {
                    return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch);
                }
                sync_recovered_owner_file(&file, &path)?;
            }
            Err(error) => return Err(error.into()),
        }
        sync_owner_directory(&self.root.join(DIRECTORY))
    }

    /// Prepare against the original owner's CURRENT snapshot and retained V2
    /// manifests. The caller authenticates notice, scope and evaluator; request
    /// fields are not credentials. Every registration must have exact provenance,
    /// including unrelated registrations, so missing legacy files cannot silently
    /// omit affected artifacts. This method does not persist a Revoke or CURRENT.
    pub fn prepare_published_dataset_revocation(
        &self,
        expected_head: Digest32,
        request: &DatasetRevocationRequest,
        now: u64,
    ) -> Result<PreparedDatasetRevocation, ArtifactOwnerHostError> {
        let observation = self.acquire_current_observation_exclusive()?;
        self.require_current_writer(now)?;
        let view = self.current_registry_view(now)?;
        let prepared =
            self.prepare_registry_dataset_revocation(view.registry(), expected_head, request)?;
        observation.validate()?;
        Ok(prepared)
    }

    pub(super) fn prepare_registry_dataset_revocation(
        &self,
        registry: &ArtifactRegistry,
        expected_head: Digest32,
        request: &DatasetRevocationRequest,
    ) -> Result<PreparedDatasetRevocation, ArtifactOwnerHostError> {
        self.store_reader()
            .prepare_registry_dataset_revocation(registry, expected_head, request)
    }
}

impl ArtifactOwnerStoreReader<'_> {
    pub(super) fn prepare_registry_dataset_revocation(
        &self,
        registry: &ArtifactRegistry,
        expected_head: Digest32,
        request: &DatasetRevocationRequest,
    ) -> Result<PreparedDatasetRevocation, ArtifactOwnerHostError> {
        if registry.snapshot().head_digest != expected_head {
            return Err(ArtifactOwnerHostError::RegistryPredecessorMismatch);
        }
        let mut targets = Vec::new();
        for record in registry.records() {
            if let ArtifactEvent::Register { manifest, .. } = &record.event {
                let relative =
                    PathBuf::from(DIRECTORY).join(format!("{}.manifest", manifest.support_digest));
                let path = crate::storage::resolve_beneath_trusted_root(&self.root, relative)
                    .map_err(|error| match error {
                        crate::ArtifactStorageError::Io(std::io::ErrorKind::NotFound) => {
                            ArtifactOwnerHostError::ManifestProvenanceMissing
                        }
                        _ => error.into(),
                    })?;
                let bytes =
                    read_small_record(&path, MAX_PROVENANCE_BYTES).map_err(
                        |error| match error {
                            ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound) => {
                                ArtifactOwnerHostError::ManifestProvenanceMissing
                            }
                            _ => error,
                        },
                    )?;
                let provenance = decode(&bytes, manifest)?;
                if provenance
                    .manifest
                    .source_dataset_digests
                    .contains(&request.dataset_digest)
                {
                    targets.push(manifest.artifact_id.clone());
                }
            }
        }
        prepare_dataset_revocation_for_targets(registry, expected_head, request, targets)
            .map_err(ArtifactOwnerHostError::DatasetRevocation)
    }
}
