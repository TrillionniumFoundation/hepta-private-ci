//! Read the ordinary publisher's exact provenance and raw payload files.
//! CURRENT and live withdrawal/time checks remain with the calling service.

use super::*;
use crate::ArtifactManifest;
use crate::ValidatedArtifactManifestV2;
use crate::manifest_provenance::MAX_PROVENANCE_BYTES;

impl LearningArtifactOwnerHost {
    pub(crate) fn read_published_artifact_material_v1(
        &self,
        current: &VerifiedCurrentRegistryViewV1,
        expected: &ArtifactManifest,
        maximum_payload_bytes: usize,
    ) -> Result<(ValidatedArtifactManifestV2, Vec<u8>), ArtifactOwnerHostError> {
        // Enforce the caller's smaller profile before opening or allocating.
        // The original payload reader also checks exact file length under its
        // shared lock before allocation, then verifies the complete content.
        if maximum_payload_bytes == 0
            || maximum_payload_bytes > 64 * 1024 * 1024
            || expected.encoded_size_bytes == 0
            || expected.encoded_size_bytes > maximum_payload_bytes as u64
        {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        if !current.registry().is_eligible(&expected.artifact_id)
            || current.registry().manifest(&expected.artifact_id) != Some(expected)
        {
            return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch);
        }
        let provenance = PathBuf::from("manifest-provenance-v1")
            .join(format!("{}.manifest", expected.support_digest));
        let path = crate::storage::resolve_beneath_trusted_root(&self.root, provenance).map_err(
            |error| match error {
                crate::ArtifactStorageError::Io(std::io::ErrorKind::NotFound) => {
                    ArtifactOwnerHostError::ManifestProvenanceMissing
                }
                _ => error.into(),
            },
        )?;
        let bytes =
            read_small_record(&path, MAX_PROVENANCE_BYTES).map_err(|error| match error {
                ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound) => {
                    ArtifactOwnerHostError::ManifestProvenanceMissing
                }
                _ => error,
            })?;
        // Existing codec checks the full V2 preimage, its original commitment,
        // and every field of the V1 projection. Missing bodies are not rebuilt.
        let manifest = crate::manifest_provenance::decode(&bytes, expected)?;
        let relative = PathBuf::from("payloads").join(format!(
            "{}-{}.bin",
            expected.artifact_id, expected.content_digest
        ));
        let path = crate::storage::resolve_beneath_trusted_root(&self.root, relative)?;
        let payload = read_candidate_payload(
            open_owner_file(&path)?,
            current.registry(),
            &expected.artifact_id,
        )?;
        Ok((manifest, payload))
    }
}
