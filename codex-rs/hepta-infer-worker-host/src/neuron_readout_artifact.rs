//! A typed V2 interpretation of the existing canonical diagonal-readout bytes.
//! These declarations and registry records do not issue dispatch or source authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellReadoutArtifactV1;
use codex_hepta_neuron::cell_readout_reconstruction_manifest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub(super) type Error = Box<dyn std::error::Error + Send + Sync>;
pub(super) type Result<T> = std::result::Result<T, Error>;

const OBJECTIVE: &[u8] = b"hepta.cell.readout.reconstruction.x-to-x.q24.ties-away.v1";
const PROFILE: &[u8] = b"hepta.cell-reconstruction.registered-artifact.v1";

/// Host declarations, not training attestation or signing material. The existing
/// artifact owner and independent selector authenticate the resulting manifest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellReconstructionArtifactProfileV1 {
    pub artifact_id: StableId,
    pub producer_id: StableId,
    pub training_code_digest: Digest32,
    /// Genesis is not evidence of dataset independence. The host must declare
    /// outside sources; known payload and ancestor datasets are added below.
    pub provenance_mode: ProvenanceModeV1,
    pub source_dataset_digests: Vec<Digest32>,
    pub created_at: u64,
    pub expires_at: u64,
}

/// Bind canonical diagonal bytes and the complete declared predecessor closure.
/// `now_unix_seconds` checks data validity only; consumers read their own clock.
/// Every ancestor must later match the real CURRENT, including its full V2 digest.
pub fn cell_reconstruction_artifact_manifest_v1(
    definition: &CellDefinitionV1,
    artifact: &CellReadoutArtifactV1,
    profile: CellReconstructionArtifactProfileV1,
    ancestors: &[ValidatedArtifactManifestV2],
    now_unix_seconds: u64,
) -> Result<ValidatedArtifactManifestV2> {
    let definition_digest = definition.semantic_digest()?;
    let payload = artifact.to_bytes()?;
    let artifact_digest = Digest32::of_bytes(&payload);
    let model_manifest = cell_readout_reconstruction_manifest_v1(artifact)?;
    let runtime = &definition.runtime;
    if runtime.head_digest != artifact_digest
        || runtime.weights_digest != artifact_digest
        || runtime.encoder_digest.into_array() != artifact.feature_schema
        || runtime.generation.get() != artifact.generation
        || runtime.input_feature_dimension != artifact.weights_q24.len()
        || runtime.state_width != artifact.weights_q24.len()
        || runtime.model_manifest_digest != model_manifest
    {
        return Err("registered readout definition differs from its actual artifact".into());
    }
    let schema = Digest32::of_parts(&[PROFILE, artifact.schema.as_bytes()]);
    let objective = Digest32::of_bytes(OBJECTIVE);
    let mut nodes = BTreeMap::new();
    if ancestors.len() > 32 || profile.source_dataset_digests.len() > 64 {
        return Err("registered readout declared provenance exceeds its bound".into());
    }
    for node in ancestors {
        let value = &node.manifest;
        if value.artifact_id == profile.artifact_id
            || value.kind != ArtifactKind::Model
            || value.schema_profile_digest != schema
            || value.objective_class_digest != objective
            || validate_artifact_manifest_v2(value.clone(), value.created_at)? != *node
            || nodes.insert(value.artifact_id.clone(), node).is_some()
        {
            return Err("registered readout predecessor interpretation is invalid".into());
        }
    }
    let mut datasets: BTreeSet<_> = profile.source_dataset_digests.into_iter().collect();
    let mut lineage = BTreeSet::from([
        artifact_digest,
        definition_digest,
        model_manifest,
        Digest32::from_array(artifact.feature_schema),
    ]);
    let predecessors = if let Some(original) = &artifact.lineage {
        let matches: Vec<_> = nodes
            .values()
            .filter(|node| {
                node.manifest.bytes_digest.into_array() == original.parent
                    && node.manifest.generation.get().checked_add(1) == Some(artifact.generation)
            })
            .collect();
        let [parent] = matches.as_slice() else {
            return Err("registered readout requires one exact original predecessor".into());
        };
        datasets.insert(Digest32::from_array(original.dataset));
        for value in [original.parent, original.profile, original.parameter_mask] {
            lineage.insert(Digest32::from_array(value));
        }
        vec![parent.manifest.artifact_id.clone()]
    } else {
        if !nodes.is_empty() {
            return Err("genesis readout cannot attach unrelated ancestors".into());
        }
        Vec::new()
    };
    let mut visited = BTreeSet::new();
    let mut pending = predecessors.clone();
    while let Some(id) = pending.pop() {
        if !visited.insert(id.clone()) {
            continue;
        }
        let node = nodes.get(&id).ok_or("missing readout predecessor node")?;
        let value = &node.manifest;
        if value.predecessor_ids.is_empty() && value.generation.get() != 1 {
            return Err("unproved non-genesis readout ancestor".into());
        }
        for predecessor in &value.predecessor_ids {
            let older = nodes
                .get(predecessor)
                .ok_or("missing readout predecessor edge")?;
            if older.manifest.generation >= value.generation {
                return Err("readout predecessor generation or cycle".into());
            }
            pending.push(predecessor.clone());
        }
        datasets.extend(value.source_dataset_digests.iter().copied());
        lineage.insert(node.manifest_digest);
        lineage.extend(value.lineage_digests.iter().copied());
    }
    if visited.len() != nodes.len() {
        return Err("unconnected readout predecessor declaration".into());
    }
    // A separate typed registration descriptor, not an alias for the inference
    // receipt's runtime_tuple_digest. The full Cell definition also stays pinned.
    let mut tuple = b"hepta.cell-reconstruction.registered-runtime.v1\0".to_vec();
    let model_id = runtime.model_id.as_str().as_bytes();
    tuple.extend_from_slice(&(model_id.len() as u64).to_be_bytes());
    tuple.extend_from_slice(model_id);
    for value in [
        runtime.model_manifest_digest,
        runtime.weights_digest,
        runtime.tokenizer_digest,
        runtime.preprocessor_digest,
        runtime.quantization_digest,
        runtime.runtime_digest,
        runtime.device_digest,
    ] {
        tuple.extend_from_slice(value.as_array());
    }
    Ok(validate_artifact_manifest_v2(
        LearningArtifactManifestV2 {
            artifact_id: profile.artifact_id,
            kind: ArtifactKind::Model,
            generation: Generation::new(artifact.generation)?,
            provenance_mode: profile.provenance_mode,
            source_dataset_digests: datasets.into_iter().collect(),
            lineage_digests: lineage.into_iter().collect(),
            predecessor_ids: predecessors,
            rollback_predecessor: None,
            bytes_digest: artifact_digest,
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: profile.training_code_digest,
            runtime_tuple_digest: Digest32::of_bytes(&tuple),
            device_profile_digest: runtime.device_digest,
            objective_class_digest: objective,
            compatibility_digest: definition_digest,
            schema_profile_digest: schema,
            normalization_digest: runtime.normalization_digest,
            producer_id: profile.producer_id,
            created_at: profile.created_at,
            expires_at: profile.expires_at,
        },
        now_unix_seconds,
    )?)
}

pub(super) fn projection(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let value = &validated.manifest;
    ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: value.kind,
        generation: value.generation,
        predecessor_id: if value.predecessor_ids.len() == 1 {
            value.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: value.bytes_digest,
        objective_digest: value.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    }
}
