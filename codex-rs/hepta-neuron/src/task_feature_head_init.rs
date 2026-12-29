//! Deterministic zero-Head initialization for the fixed captured-feature pilot.
//! The seed descriptor is retained, so initial lineage is not an invented prior Head.

use crate::LoadedTaskHeadV1;
use crate::TaskFeatureIdentityV1;
use crate::TaskHeadError;
use codex_hepta_types::Digest32;
use serde_json::json;

pub const CAPTURED_TASK_HEAD_PARAMETERS_V1: usize = 10_249;
pub const CAPTURED_TASK_HEAD_WEIGHT_BYTES_V1: usize = 40_996;

#[derive(Debug)]
pub struct CapturedTaskHeadInitialArtifactV1 {
    descriptor: Vec<u8>,
    manifest: Vec<u8>,
    weights: Vec<u8>,
    descriptor_digest: Digest32,
    manifest_digest: Digest32,
    weights_digest: Digest32,
}
impl CapturedTaskHeadInitialArtifactV1 {
    /// The caller prepays initialization, serialization, hashing and loader work.
    pub fn zero_v1(identity: &TaskFeatureIdentityV1) -> Result<Self, TaskHeadError> {
        let weights = vec![0_u8; CAPTURED_TASK_HEAD_WEIGHT_BYTES_V1];
        let weights_digest = Digest32::of_bytes(&weights);
        let descriptor = serde_json::to_vec(&json!({
            "schema": "hepta.native-task-head.seed-descriptor.v1",
            "initialization": "all-positive-zero-f32-words",
            "feature_identity": identity,
            "feature_layout": "concat-text-image-product-absolute-difference-cosine-v1",
            "width": 2049, "state_width": 1, "adapter_rank": 1, "task_count": 2,
            "class_0": "image-text-mismatch", "class_1": "image-text-match",
            "weights_sha256": weights_digest.to_string(),
            "weights_bytes": weights.len(),
            "mode": "SHADOW_ONLY", "authority": "DENY_ALL"
        }))
        .map_err(|_| TaskHeadError::ManifestEncoding)?;
        let descriptor_digest = Digest32::of_bytes(&descriptor);
        let manifest = serde_json::to_vec(&json!({
            "schema": "hepta.native-task-head.v1",
            "numeric_profile": "f32-io-f64-accum-gelu-erf-v1",
            "state_contract": "zero_state_only",
            "mode": "SHADOW_ONLY", "authority": "DENY_ALL",
            "feature_identity": identity,
            "feature_layout": "concat-text-image-product-absolute-difference-cosine-v1",
            "width": 2049, "state_width": 1, "adapter_rank": 1, "task_count": 2,
            "required_present_mask": 3, "temperature": 1.0,
            "confidence_threshold": 0.5,
            "source_head_manifest_sha256": descriptor_digest.to_string(),
            "source_head_weights_sha256": weights_digest.to_string(),
            "weights_sha256": weights_digest.to_string(), "weights_bytes": weights.len()
        }))
        .map_err(|_| TaskHeadError::ManifestEncoding)?;
        if descriptor.len() > 4096 || manifest.len() > 8192 {
            return Err(TaskHeadError::ArtifactBounds);
        }
        let manifest_digest = Digest32::of_bytes(&manifest);
        // This is the original loader, not an alternate in-memory parameter path.
        let loaded = LoadedTaskHeadV1::from_artifact(&manifest, &weights, manifest_digest)?;
        if loaded.continuous_pullback_shape_v1().parameters != CAPTURED_TASK_HEAD_PARAMETERS_V1 {
            return Err(TaskHeadError::WeightsShape);
        }
        Ok(Self {
            descriptor,
            manifest,
            weights,
            descriptor_digest,
            manifest_digest,
            weights_digest,
        })
    }
    pub fn descriptor_bytes(&self) -> &[u8] {
        &self.descriptor
    }
    pub fn manifest_bytes(&self) -> &[u8] {
        &self.manifest
    }
    pub fn weights_le(&self) -> &[u8] {
        &self.weights
    }
    pub fn descriptor_digest(&self) -> Digest32 {
        self.descriptor_digest
    }
    pub fn manifest_digest(&self) -> Digest32 {
        self.manifest_digest
    }
    pub fn weights_digest(&self) -> Digest32 {
        self.weights_digest
    }
    pub fn load(&self) -> Result<LoadedTaskHeadV1, TaskHeadError> {
        LoadedTaskHeadV1::from_artifact(&self.manifest, &self.weights, self.manifest_digest)
    }
}

#[cfg(test)]
#[path = "task_feature_head_init_tests.rs"]
mod tests;
