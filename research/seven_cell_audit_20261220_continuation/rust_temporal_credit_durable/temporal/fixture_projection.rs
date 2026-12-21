//! Reuse the unchanged A3 fixture with its exact private publication projection.
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
pub(crate) fn projection(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let v = &validated.manifest;
    ArtifactManifest {
        artifact_id: v.artifact_id.clone(),
        kind: v.kind,
        generation: v.generation,
        predecessor_id: if v.predecessor_ids.len() == 1 {
            v.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: v.bytes_digest,
        objective_digest: v.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: v.producer_id.clone(),
        compatibility_digest: v.compatibility_digest,
        encoded_size_bytes: v.encoded_size_bytes,
    }
}
