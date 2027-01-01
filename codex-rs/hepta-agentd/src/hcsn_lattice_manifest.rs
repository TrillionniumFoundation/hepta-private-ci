//! Bounded manifest claims for a registered independent head, never admission.
use crate::HcsnLatticeModelErrorV1 as Error;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;

pub fn encode_hcsn_lattice_manifest_v1(m: &LearningArtifactManifestV2) -> Result<Vec<u8>, Error> {
    let kind = match m.kind {
        ArtifactKind::Model => "model",
        ArtifactKind::Parameters => "parameters",
        _ => return Err(Error::Binding("model or parameters kind")),
    };
    if m.provenance_mode != ProvenanceModeV1::DatasetIndependent {
        return Err(Error::Binding("independent provenance required"));
    }
    let value = serde_json::json!({"schema":"hepta.hcsn-lattice-artifact-manifest.v1", "manifest": {
        "artifact_id":m.artifact_id.as_str(), "kind":kind, "generation":m.generation.get(),
        "provenance_mode":"dataset_independent",
        "source_dataset_digests":m.source_dataset_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "lineage_digests":m.lineage_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "predecessor_ids":m.predecessor_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "rollback_predecessor":m.rollback_predecessor.as_ref().map(StableId::as_str),
        "bytes_digest":m.bytes_digest.to_string(), "encoded_size_bytes":m.encoded_size_bytes,
        "training_code_digest":m.training_code_digest.to_string(), "runtime_tuple_digest":m.runtime_tuple_digest.to_string(),
        "device_profile_digest":m.device_profile_digest.to_string(), "objective_class_digest":m.objective_class_digest.to_string(),
        "compatibility_digest":m.compatibility_digest.to_string(), "schema_profile_digest":m.schema_profile_digest.to_string(),
        "normalization_digest":m.normalization_digest.to_string(), "producer_id":m.producer_id.as_str(),
        "created_at":m.created_at, "expires_at":m.expires_at,
    }});
    let bytes = serde_json::to_vec(&value).map_err(|_| Error::Binding("manifest JSON"))?;
    if decode_hcsn_lattice_manifest_v1(&bytes)? != *m {
        return Err(Error::Binding("lossless manifest"));
    }
    Ok(bytes)
}

pub fn decode_hcsn_lattice_manifest_v1(bytes: &[u8]) -> Result<LearningArtifactManifestV2, Error> {
    if bytes.len() > 65_536 {
        return Err(Error::Binding("manifest byte bound"));
    }
    let envelope: Envelope =
        serde_json::from_slice(bytes).map_err(|_| Error::Binding("manifest JSON"))?;
    if envelope.schema != "hepta.hcsn-lattice-artifact-manifest.v1" {
        return Err(Error::Binding("manifest schema"));
    }
    let m = envelope.manifest;
    if m.provenance_mode != "dataset_independent"
        || !m.source_dataset_digests.is_empty()
        || !(1..=1024).contains(&m.lineage_digests.len())
        || m.predecessor_ids.len() > 1
    {
        return Err(Error::Binding("independent manifest bounds"));
    }
    let digest = |s: String| {
        s.parse::<Digest32>()
            .map_err(|_| Error::Binding("manifest digest"))
    };
    let id = |s: String| StableId::new(s).map_err(|_| Error::Binding("manifest identity"));
    Ok(LearningArtifactManifestV2 {
        artifact_id: id(m.artifact_id)?,
        kind: match m.kind.as_str() {
            "model" => ArtifactKind::Model,
            "parameters" => ArtifactKind::Parameters,
            _ => return Err(Error::Binding("model or parameters kind")),
        },
        generation: Generation::new(m.generation)
            .map_err(|_| Error::Binding("manifest generation"))?,
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: m
            .lineage_digests
            .into_iter()
            .map(digest)
            .collect::<Result<_, _>>()?,
        predecessor_ids: m
            .predecessor_ids
            .into_iter()
            .map(id)
            .collect::<Result<_, _>>()?,
        rollback_predecessor: m.rollback_predecessor.map(id).transpose()?,
        bytes_digest: digest(m.bytes_digest)?,
        encoded_size_bytes: m.encoded_size_bytes,
        training_code_digest: digest(m.training_code_digest)?,
        runtime_tuple_digest: digest(m.runtime_tuple_digest)?,
        device_profile_digest: digest(m.device_profile_digest)?,
        objective_class_digest: digest(m.objective_class_digest)?,
        compatibility_digest: digest(m.compatibility_digest)?,
        schema_profile_digest: digest(m.schema_profile_digest)?,
        normalization_digest: digest(m.normalization_digest)?,
        producer_id: id(m.producer_id)?,
        created_at: m.created_at,
        expires_at: m.expires_at,
    })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Envelope {
    schema: String,
    manifest: Manifest,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    artifact_id: String,
    kind: String,
    generation: u64,
    provenance_mode: String,
    source_dataset_digests: Vec<String>,
    lineage_digests: Vec<String>,
    predecessor_ids: Vec<String>,
    rollback_predecessor: Option<String>,
    bytes_digest: String,
    encoded_size_bytes: u64,
    training_code_digest: String,
    runtime_tuple_digest: String,
    device_profile_digest: String,
    objective_class_digest: String,
    compatibility_digest: String,
    schema_profile_digest: String,
    normalization_digest: String,
    producer_id: String,
    created_at: u64,
    expires_at: u64,
}
