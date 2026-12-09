//! Exact payload for importing an already trained readout as a research model.
//! Original training metadata remains descriptive; this creates no source grant.

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;

use super::model::ObservedGoalErrorModelV1;
use super::model::TARGET;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_wire::require_digest;

const MAGIC: &[u8] = b"hepta.observed-goal-error.frozen-readout.research-payload.v1\0";
const MAX_PAYLOAD: usize = 2 * 1024 * 1024;

/// Host-provided publication facts. None of these fields is an authority token
/// or a measurement made by the payload encoder. The existing owner checks its
/// actual writer lease and signed CURRENT before acknowledging publication.
pub struct ObservedGoalErrorArtifactProfileV1 {
    pub artifact_id: StableId,
    pub producer_id: StableId,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub device_profile_digest: Digest32,
    pub created_at: u64,
    pub expires_at: u64,
}

/// Immutable import of one original trained readout, still ResearchCandidateOnly.
/// This is not an observed-feedback fit completion or a qualified deployment.
/// The training dataset identity is read from the pinned checkpoint's metadata;
/// importing it does not verify the original dataset's contents or custody.
pub struct FrozenObservedGoalErrorArtifactV1 {
    pub(super) model: ObservedGoalErrorModelV1,
    payload: Vec<u8>,
    dataset: Digest32,
    source_plan: Digest32,
}

impl FrozenObservedGoalErrorArtifactV1 {
    pub fn from_frozen_readout(
        original: &[u8],
        checkpoint: Digest32,
        readout: Digest32,
    ) -> SemanticPredictionResultV1<Self> {
        let model = ObservedGoalErrorModelV1::from_frozen_readout(original, checkpoint, readout)?;
        let value: Value = serde_json::from_slice(original)?;
        let head = value["heads"]
            .as_array()
            .and_then(|heads| {
                heads
                    .iter()
                    .find(|head| head["parameters_sha256"] == readout.to_string())
            })
            .ok_or("original trained readout metadata absent")?;
        let dataset = require_digest(
            head["training_data_sha256"]
                .as_str()
                .ok_or("original training dataset absent")?,
        )?;
        let source_plan = require_digest(
            value["source_plan_sha256"]
                .as_str()
                .ok_or("original source plan absent")?,
        )?;
        let mut payload = MAGIC.to_vec();
        payload.extend_from_slice(readout.as_array());
        add_frame(&mut payload, original)?;
        add_frame(&mut payload, &model.parameter_bytes())?;
        if payload.len() > MAX_PAYLOAD {
            return Err("frozen research readout payload exceeds bound".into());
        }
        Ok(Self {
            model,
            payload,
            dataset,
            source_plan,
        })
    }

    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    /// Construct the exact V2 semantic fields from the original bytes. The host
    /// still supplies real provenance/runtime facts and obtains owner signatures.
    pub fn manifest(
        &self,
        profile: ObservedGoalErrorArtifactProfileV1,
    ) -> SemanticPredictionResultV1<ValidatedArtifactManifestV2> {
        let mut normalization = b"hepta.observed-goal-error.frozen-normalization.f64le.v1".to_vec();
        for value in self.model.mean.iter().chain(&self.model.scale) {
            normalization.extend_from_slice(&value.to_le_bytes());
        }
        let model_digest = self.model.digest()?;
        let numerical = self.model.numerical_digest();
        let compatibility =
            Digest32::of_parts(&[MAGIC, model_digest.as_array(), numerical.as_array()]);
        Ok(validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: profile.artifact_id,
                kind: ArtifactKind::Model,
                generation: Generation::new(self.model.generation())?,
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![self.dataset],
                lineage_digests: vec![
                    self.model.original_checkpoint()?,
                    self.model.original_readout()?,
                    model_digest,
                    numerical,
                    self.source_plan,
                ],
                predecessor_ids: Vec::new(),
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(&self.payload),
                encoded_size_bytes: self.payload.len() as u64,
                training_code_digest: profile.training_code_digest,
                runtime_tuple_digest: profile.runtime_tuple_digest,
                device_profile_digest: profile.device_profile_digest,
                objective_class_digest: Digest32::of_bytes(TARGET.as_bytes()),
                compatibility_digest: compatibility,
                schema_profile_digest: Digest32::of_bytes(MAGIC),
                normalization_digest: Digest32::of_bytes(&normalization),
                producer_id: profile.producer_id,
                created_at: profile.created_at,
                expires_at: profile.expires_at,
            },
            profile.created_at,
        )?)
    }

    pub(super) fn require_manifest(
        &self,
        manifest: &ValidatedArtifactManifestV2,
        now: u64,
    ) -> SemanticPredictionResultV1<()> {
        let value = &manifest.manifest;
        let expected = self.manifest(ObservedGoalErrorArtifactProfileV1 {
            artifact_id: value.artifact_id.clone(),
            producer_id: value.producer_id.clone(),
            training_code_digest: value.training_code_digest,
            runtime_tuple_digest: value.runtime_tuple_digest,
            device_profile_digest: value.device_profile_digest,
            created_at: value.created_at,
            expires_at: value.expires_at,
        })?;
        if expected != *manifest || validate_artifact_manifest_v2(value.clone(), now)? != expected {
            return Err(
                "research artifact manifest differs from its exact original readout".into(),
            );
        }
        Ok(())
    }

    pub(super) fn decode(payload: &[u8]) -> SemanticPredictionResultV1<Self> {
        if payload.len() > MAX_PAYLOAD {
            return Err("research readout payload exceeds bound".into());
        }
        let mut remainder = payload
            .strip_prefix(MAGIC)
            .ok_or("research payload schema changed")?;
        if remainder.len() < 32 {
            return Err("research readout identity truncated".into());
        }
        let readout = Digest32::from_array(remainder[..32].try_into()?);
        remainder = &remainder[32..];
        let original = take_frame(&mut remainder)?;
        let parameters = take_frame(&mut remainder)?;
        if !remainder.is_empty() {
            return Err("research payload has trailing bytes".into());
        }
        let value = Self::from_frozen_readout(original, Digest32::of_bytes(original), readout)?;
        if value.model.parameter_bytes() != parameters || value.payload != payload {
            return Err("cold readout differs from original numerical bytes".into());
        }
        Ok(value)
    }
}

fn add_frame(output: &mut Vec<u8>, bytes: &[u8]) -> SemanticPredictionResultV1<()> {
    output.extend_from_slice(&u32::try_from(bytes.len())?.to_be_bytes());
    output.extend_from_slice(bytes);
    Ok(())
}

fn take_frame<'a>(input: &mut &'a [u8]) -> SemanticPredictionResultV1<&'a [u8]> {
    if input.len() < 4 {
        return Err("research payload frame truncated".into());
    }
    let length = usize::try_from(u32::from_be_bytes(input[..4].try_into()?))?;
    *input = &input[4..];
    if length > input.len() {
        return Err("research payload frame length exceeds retained bytes".into());
    }
    let (value, rest) = input.split_at(length);
    *input = rest;
    Ok(value)
}
