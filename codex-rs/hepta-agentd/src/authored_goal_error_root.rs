//! A genuinely new constant readout root. DatasetIndependent describes only
//! these authored zero readout parameters, never the frozen pretrained Qwen
//! dependency. No old trained normalization, parameter, or calibration enters.
use crate::{FrozenSoftwareFeatureBasisV1, SemanticPredictionResultV1 as Result};
use codex_hepta_learning_artifacts::{ArtifactKind, LearningArtifactManifestV2, ProvenanceModeV1, validate_artifact_manifest_v2};
use codex_hepta_types::{Digest32, Generation, StableId};

pub const AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1: &str = "hepta.authored-zero-goal-error-readout.f64le.v1";
const INITIALIZATION: &[u8] = b"hepta.authored-zero-goal-error-initialization.v1;readout-only;1024-signed-f32;mean=+0;scale=32;coefficients=+0;bias=+0;no-calibration;uncalibrated-research-only";
const NUMBERS: &[u8] = b"hepta.authored-zero-goal-error-parameters.f64le.v1";
const WIDTH: usize = crate::frozen_software_feature_basis::WIDTH;

/// Only explicit publication metadata. Creating a manifest here does not sign,
/// publish, grant source access, authorize fitting, or adopt a model.
pub struct AuthoredGoalErrorRootPinsV1 {
    pub artifact_id: StableId,
    pub objective_class_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub device_profile_digest: Digest32,
    pub producer_id: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthoredGoalErrorRootV1 {
    basis: FrozenSoftwareFeatureBasisV1,
    payload: Vec<u8>,
}

impl AuthoredGoalErrorRootV1 {
    /// No caller-supplied weights or statistics are accepted. All 3073 f64
    /// parameter values are explicitly emitted, with scale = sqrt(1024) = 32.
    pub fn initialize(basis: FrozenSoftwareFeatureBasisV1) -> Result<Self> {
        let mut payload = AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1.as_bytes().to_vec();
        let numbers = Self::parameter_bytes();
        for part in [INITIALIZATION, basis.original_bytes(), &numbers] {
            payload.extend_from_slice(&(part.len() as u64).to_le_bytes());
            payload.extend_from_slice(part);
        }
        Ok(Self { basis, payload })
    }

    /// Every original basis and parameter byte is checked. A rehashed payload
    /// with learned coefficients, old mean/scale, -0, a bias, or a calibration
    /// cannot be recovered as an authored constant root.
    pub fn from_original_bytes(bytes: &[u8], expected: Digest32) -> Result<Self> {
        if bytes.len() > 128 * 1024 || Digest32::of_bytes(bytes) != expected {
            return Err("bounded exact authored root bytes required".into());
        }
        let mut remaining = bytes.strip_prefix(AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1.as_bytes())
            .ok_or("authored readout root profile differs")?;
        let mut parts = Vec::new();
        for _ in 0..3 {
            let size = usize::try_from(u64::from_le_bytes(remaining.get(..8).ok_or("root frame missing")?.try_into()?))?;
            remaining = &remaining[8..];
            parts.push(remaining.get(..size).ok_or("root frame incomplete")?);
            remaining = &remaining[size..];
        }
        if !remaining.is_empty() || parts[0] != INITIALIZATION {
            return Err("authored initialization law or trailing bytes differ".into());
        }
        let basis = FrozenSoftwareFeatureBasisV1::from_original_bytes(parts[1], Digest32::of_bytes(parts[1]))?;
        let root = Self::initialize(basis)?;
        if root.payload != bytes {
            return Err("full authored zero parameters differ; no data-trained value can be imported".into());
        }
        Ok(root)
    }

    fn parameter_bytes() -> Vec<u8> {
        let mut bytes = NUMBERS.to_vec();
        for value in std::iter::repeat_n(0.0_f64, WIDTH)
            .chain(std::iter::repeat_n(32.0_f64, WIDTH))
            .chain(std::iter::repeat_n(0.0_f64, WIDTH + 1)) {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }

    pub fn basis(&self) -> &FrozenSoftwareFeatureBasisV1 { &self.basis }
    pub fn payload(&self) -> &[u8] { &self.payload }
    pub fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.payload) }
    pub fn numerical_digest(&self) -> Digest32 { Digest32::of_bytes(&Self::parameter_bytes()) }

    /// Uncalibrated diagnostic evaluation only. Actual future numerical
    /// training and new-source use require their distinct live owner entries.
    pub fn estimate_goal_error(&self, features: &[f32]) -> Result<f64> {
        if features.len() != WIDTH || features.iter().any(|x| !x.is_finite()) {
            return Err("complete finite signed FP32 feature required".into());
        }
        Ok(0.5)
    }

    pub fn manifest(&self, pins: AuthoredGoalErrorRootPinsV1, created_at: u64, expires_at: u64) -> Result<LearningArtifactManifestV2> {
        let normalization = (0..WIDTH).map(|_| 0.0_f64).chain((0..WIDTH).map(|_| 32.0_f64))
            .flat_map(f64::to_le_bytes).collect::<Vec<_>>();
        let manifest = LearningArtifactManifestV2 {
            artifact_id: pins.artifact_id, kind: ArtifactKind::Model, generation: Generation::new(1)?,
            provenance_mode: ProvenanceModeV1::DatasetIndependent,
            source_dataset_digests: vec![],
            lineage_digests: vec![self.basis.digest(), self.basis.base_digest()?, Digest32::of_bytes(INITIALIZATION), self.numerical_digest()],
            predecessor_ids: vec![], rollback_predecessor: None,
            bytes_digest: self.digest(), encoded_size_bytes: self.payload.len() as u64,
            training_code_digest: Digest32::of_bytes(&serde_json::to_vec(&(
                include_bytes!("authored_goal_error_root.rs").as_slice(),
                include_bytes!("frozen_software_feature_basis.rs").as_slice(),
            ))?),
            runtime_tuple_digest: pins.runtime_tuple_digest, device_profile_digest: pins.device_profile_digest,
            objective_class_digest: pins.objective_class_digest,
            compatibility_digest: Digest32::of_bytes(&serde_json::to_vec(&(AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1, self.basis.digest().to_string()))?),
            schema_profile_digest: Digest32::of_bytes(AUTHORED_GOAL_ERROR_ROOT_PROFILE_V1.as_bytes()),
            normalization_digest: Digest32::of_bytes(&normalization), producer_id: pins.producer_id, created_at, expires_at,
        };
        Ok(validate_artifact_manifest_v2(manifest, created_at)?.manifest)
    }
}

#[cfg(test)]
#[path = "authored_goal_error_root_tests.rs"]
mod tests;
