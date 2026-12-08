//! Numerical action execution for the independent signed dual feature binding.
//! Actual source authorization and durable admission belong to the host.
use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellActionHeadCostV1;
use crate::CellActionHeadFeaturesV1;
use crate::CellHeadArtifactError;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellHeadDualFeatureSpecV1;
use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_input_digest_v1;

pub const CELL_HEAD_DUAL_ACTION_PROFILE_V1: &str = "cell-head-dual-action-signed-identity-q24-v1";

/// A bounded owner-supplied observation, not proof of source authenticity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualActionRequestV1 {
    pub request_id: StableId,
    pub binding_digest: Digest32,
    pub source_cell_id: StableId,
    pub source_evidence_digest: Digest32,
    pub source_profile_digest: Digest32,
    pub input_digest: Digest32,
    pub input_q24: Vec<i64>,
}
impl CellHeadDualActionRequestV1 {
    pub fn digest_for(
        &self,
        binding: &CellHeadDualFeatureBindingV1,
    ) -> Result<Digest32, CellHeadDualActionErrorV1> {
        if self.binding_digest.is_zero()
            || self.binding_digest != binding.binding_digest
            || self.source_profile_digest != binding.spec.source_profile_digest
            || self.source_evidence_digest.is_zero()
            || !(1..=4096).contains(&self.input_q24.len())
            || self.input_q24.len() != binding.spec.feature_input_width
            || self
                .input_q24
                .iter()
                .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
            || self.input_digest != canonical_shared_encoder_input_digest_v1(&self.input_q24)
        {
            return Err(CellHeadDualActionErrorV1::Request);
        }
        let bytes = serde_json::to_vec(&(
            CELL_HEAD_DUAL_ACTION_PROFILE_V1,
            self.request_id.as_str(),
            self.binding_digest.into_array(),
            self.source_cell_id.as_str(),
            self.source_evidence_digest.into_array(),
            self.source_profile_digest.into_array(),
            self.input_digest.into_array(),
        ))
        .map_err(|_| CellHeadDualActionErrorV1::Encoding)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualActionAttemptV1 {
    pub binding_digest: Digest32,
    pub request_digest: Option<Digest32>,
    /// Observed real batch, retained even if identity or head evaluation fails.
    pub features: Option<CellActionHeadFeaturesV1>,
    pub outcome: Result<CellHeadOutputV1, CellHeadDualActionErrorV1>,
    pub cost: CellActionHeadCostV1,
    pub authority: AuthorityPosture,
}

/// Numerical work only. Implementations retain actual attempted work and never
/// convert a content digest into permission. The host must durably admit before
/// execute and recover uncertain work without redispatching it. A cold instance
/// does not establish that a previous backend is quiescent.
pub trait CellHeadDualActionPortV1 {
    fn binding(&self) -> &CellHeadDualFeatureBindingV1;
    fn execute(&mut self, request: &CellHeadDualActionRequestV1) -> CellHeadDualActionAttemptV1;
    /// Local inspection only, not a durable multi-request recovery mechanism.
    fn last_attempt(&self) -> Option<&CellHeadDualActionAttemptV1>;
}

pub struct FrozenCellHeadDualActionV1<D> {
    binding: CellHeadDualFeatureBindingV1,
    artifact: CellHeadArtifactV1,
    encoder: SharedEncoderOwnerV1<D>,
    last_attempt: Option<CellHeadDualActionAttemptV1>,
}
impl<D: SharedEncoderDriver> FrozenCellHeadDualActionV1<D> {
    /// Bind an actual immutable head to an existing concrete Encoder owner.
    /// An opaque owner is allowed here, but every output must satisfy identity.
    pub fn from_bytes(
        bytes: &[u8],
        spec: CellHeadDualFeatureSpecV1,
        encoder: SharedEncoderOwnerV1<D>,
    ) -> Result<Self, CellHeadDualActionErrorV1> {
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1
            || !(1..=4096).contains(&spec.feature_input_width)
            || !(1..=16).contains(&spec.candidate_ids.len())
            || spec.artifact_digest.is_zero()
            || Digest32::of_bytes(bytes) != spec.artifact_digest
        {
            return Err(CellHeadDualActionErrorV1::Binding);
        }
        let artifact =
            CellHeadArtifactV1::from_bytes(bytes).map_err(CellHeadDualActionErrorV1::Artifact)?;
        let binding = CellHeadDualFeatureBindingV1::for_parent(spec, &artifact)
            .map_err(|_| CellHeadDualActionErrorV1::Binding)?;
        if encoder.encoder_digest() != binding.feature_space_digest
            || encoder.generation() != binding.feature_generation
        {
            return Err(CellHeadDualActionErrorV1::Binding);
        }
        Ok(Self {
            binding,
            artifact,
            encoder,
            last_attempt: None,
        })
    }
}
impl<D: SharedEncoderDriver> CellHeadDualActionPortV1 for FrozenCellHeadDualActionV1<D> {
    fn binding(&self) -> &CellHeadDualFeatureBindingV1 {
        &self.binding
    }
    fn execute(&mut self, request: &CellHeadDualActionRequestV1) -> CellHeadDualActionAttemptV1 {
        let started = Instant::now();
        let mut cost = CellActionHeadCostV1::default();
        let mut features = None;
        let validated = request.digest_for(&self.binding);
        let request_digest = validated.as_ref().ok().copied();
        if let Some(original) = self.last_attempt.as_ref().filter(|attempt| {
            matches!(
                &attempt.outcome,
                Err(CellHeadDualActionErrorV1::Encoder(
                    SharedEncoderError::Driver(SharedEncoderDriverError::Indeterminate)
                ))
            )
        }) {
            if request_digest.is_some() && request_digest == original.request_digest {
                return original.clone();
            }
            cost.elapsed_nanos = started.elapsed().as_nanos();
            return CellHeadDualActionAttemptV1 {
                binding_digest: self.binding.binding_digest,
                request_digest,
                features: None,
                outcome: Err(CellHeadDualActionErrorV1::DispatchFenced),
                cost,
                authority: AuthorityPosture::DENY_ALL,
            };
        }
        let outcome = validated.and_then(|_| {
            let input = SharedEncoderRequestV1 {
                request_id: request.request_id.clone(),
                generation: self.binding.feature_generation,
                encoder_digest: self.binding.feature_space_digest,
                input_digest: request.input_digest,
                input_features_q24: request.input_q24.clone(),
            };
            cost.encoder_owner_attempts += 1;
            let batch = self
                .encoder
                .encode_for_cells(&input, std::slice::from_ref(&self.binding.head_cell_id))
                .map_err(CellHeadDualActionErrorV1::Encoder)?;
            features = Some(CellActionHeadFeaturesV1 {
                feature_digest: batch.feature_digest(),
                values_q24: batch.shared_feature_vector_q24(),
            });
            if batch.feature_vector_q24() != request.input_q24.as_slice() {
                return Err(CellHeadDualActionErrorV1::IdentityFeatureMismatch);
            }
            cost.head_attempts += 1;
            self.artifact
                .head()
                .evaluate(&batch)
                .map_err(CellHeadDualActionErrorV1::Head)
        });
        cost.elapsed_nanos = started.elapsed().as_nanos();
        let attempt = CellHeadDualActionAttemptV1 {
            binding_digest: self.binding.binding_digest,
            request_digest,
            features,
            outcome,
            cost,
            authority: AuthorityPosture::DENY_ALL,
        };
        self.last_attempt = Some(attempt.clone());
        attempt
    }
    fn last_attempt(&self) -> Option<&CellHeadDualActionAttemptV1> {
        self.last_attempt.as_ref()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadDualActionErrorV1 {
    Binding,
    Request,
    Encoding,
    IdentityFeatureMismatch,
    DispatchFenced,
    Artifact(CellHeadArtifactError),
    Encoder(SharedEncoderError),
    Head(CellHeadError),
}
impl fmt::Display for CellHeadDualActionErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for CellHeadDualActionErrorV1 {}

#[cfg(test)]
#[path = "cell_head_dual_action_tests.rs"]
mod tests;
