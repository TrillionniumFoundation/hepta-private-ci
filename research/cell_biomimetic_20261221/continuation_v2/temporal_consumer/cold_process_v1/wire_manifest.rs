//! Exact public Policy manifest data; product validators retain authority checks.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, generation, hash, require, stable};

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ManifestWire {
    ids: [String; 2], // artifact, producer
    numbers: [u64; 4], // generation, bytes, creation, expiry
    derived: bool,
    datasets: Vec<Hash>,
    lineage: Vec<Hash>,
    predecessors: Vec<String>,
    rollback: Option<String>,
    hashes: [Hash; 9], // payload, code, runtime, device, objective, compatibility, schema, normalization, manifest
}
impl ManifestWire {
    pub fn capture(value: &ValidatedArtifactManifestV2) -> PipelineResult<Self> {
        require(value.manifest.kind == ArtifactKind::Policy && !value.authority.grants_any(), "Policy-only retained manifest")?;
        let m = &value.manifest;
        Ok(Self {
            ids: [m.artifact_id.to_string(), m.producer_id.to_string()],
            numbers: [m.generation.get(), m.encoded_size_bytes, m.created_at, m.expires_at],
            derived: m.provenance_mode == ProvenanceModeV1::DatasetDerived,
            datasets: m.source_dataset_digests.iter().copied().map(Digest32::into_array).collect(),
            lineage: m.lineage_digests.iter().copied().map(Digest32::into_array).collect(),
            predecessors: m.predecessor_ids.iter().map(ToString::to_string).collect(),
            rollback: m.rollback_predecessor.as_ref().map(ToString::to_string),
            hashes: [m.bytes_digest, m.training_code_digest, m.runtime_tuple_digest,
                m.device_profile_digest, m.objective_class_digest, m.compatibility_digest,
                m.schema_profile_digest, m.normalization_digest, value.manifest_digest].map(Digest32::into_array),
        })
    }
    pub fn restore(&self) -> PipelineResult<ValidatedArtifactManifestV2> {
        let [payload, code, runtime, device, objective, compatibility, schema, normalization, expected] = self.hashes.map(hash);
        let m = LearningArtifactManifestV2 {
            artifact_id: stable(&self.ids[0])?, producer_id: stable(&self.ids[1])?,
            kind: ArtifactKind::Policy, generation: generation(self.numbers[0])?,
            encoded_size_bytes: self.numbers[1], created_at: self.numbers[2], expires_at: self.numbers[3],
            provenance_mode: if self.derived { ProvenanceModeV1::DatasetDerived } else { ProvenanceModeV1::DatasetIndependent },
            source_dataset_digests: self.datasets.iter().copied().map(hash).collect(),
            lineage_digests: self.lineage.iter().copied().map(hash).collect(),
            predecessor_ids: self.predecessors.iter().map(|v| stable(v)).collect::<PipelineResult<_>>()?,
            rollback_predecessor: self.rollback.as_deref().map(stable).transpose()?,
            bytes_digest: payload, training_code_digest: code, runtime_tuple_digest: runtime,
            device_profile_digest: device, objective_class_digest: objective,
            compatibility_digest: compatibility, schema_profile_digest: schema, normalization_digest: normalization,
        };
        let restored = validate_artifact_manifest_v2(m, self.numbers[2])?;
        require(restored.manifest_digest == expected, "original manifest digest")?;
        Ok(restored)
    }
}
