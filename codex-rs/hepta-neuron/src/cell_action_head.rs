//! Typed action readout over a real Encoder owner, separate from reconstruction.
//! The enclosing host owns source authentication, durable admission and readback.

use std::error::Error;
use std::fmt;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadArtifactError;
use crate::CellHeadArtifactV1;
use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_input_digest_v1;

pub const CELL_ACTION_HEAD_PROFILE_V1: &str = "cell-action-head-affine-q24-toward-zero-v1";
pub const CELL_ACTION_HEAD_INPUT_RECIPE_V1: &str = "witnessed-cell-sparse-activation-q24-v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadSpecV1 {
    pub artifact_digest: Digest32,
    /// Admitted source semantics, not proof that the source was authenticated.
    pub source_profile_digest: Digest32,
    pub source_input_width: usize,
    /// Exact ordered interpretation of the head's action rows.
    pub candidate_ids: Vec<StableId>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBindingV1 {
    pub spec: CellActionHeadSpecV1,
    pub head_cell_id: StableId,
    pub head_generation: Generation,
    pub feature_generation: Generation,
    pub feature_space_digest: Digest32,
    pub head_digest: Digest32,
    pub feature_width: usize,
    pub binding_digest: Digest32,
}

impl CellActionHeadBindingV1 {
    /// Explicit numerical profile. It makes no sparse-checkpoint/source-owner
    /// assertion and cannot be used by the legacy sparse input request port.
    pub const NUMERICAL_INPUT_RECIPE_V1: &'static str =
        "owner-produced-shared-feature-batch-q24-v1";

    /// Bind the actual parent and declared action meaning for numerical inputs.
    /// A private SharedFeatureBatch and separate current source/model authority
    /// are still required at execution/training; this is not either capability.
    pub fn for_numerical_shared_features(
        spec: CellActionHeadSpecV1,
        parent: &CellHeadArtifactV1,
    ) -> Result<Self, CellActionHeadErrorV1> {
        let bytes = parent.to_bytes().map_err(CellActionHeadErrorV1::Artifact)?;
        if Digest32::of_bytes(&bytes) != spec.artifact_digest {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let mut binding = Self::for_head(spec, parent.head(), parent.head().generation())?;
        binding.binding_digest = binding.digest_for_recipe(Self::NUMERICAL_INPUT_RECIPE_V1)?;
        Ok(binding)
    }

    /// Identify the unique complete canonical domain, not just a caller label.
    /// Consumers must compare this with their expected recipe; accepting either
    /// domain is not proof that an input came from the expected producer.
    pub fn input_recipe(&self) -> Result<&'static str, CellActionHeadErrorV1> {
        validate_spec(&self.spec)?;
        let legacy =
            self.binding_digest == self.digest_for_recipe(CELL_ACTION_HEAD_INPUT_RECIPE_V1)?;
        let numerical =
            self.binding_digest == self.digest_for_recipe(Self::NUMERICAL_INPUT_RECIPE_V1)?;
        match (legacy, numerical) {
            (true, false) => Ok(CELL_ACTION_HEAD_INPUT_RECIPE_V1),
            (false, true) => Ok(Self::NUMERICAL_INPUT_RECIPE_V1),
            _ => Err(CellActionHeadErrorV1::Binding),
        }
    }

    fn digest_for_recipe(&self, recipe: &'static str) -> Result<Digest32, CellActionHeadErrorV1> {
        let profile = if recipe == CELL_ACTION_HEAD_INPUT_RECIPE_V1 {
            CELL_ACTION_HEAD_PROFILE_V1
        } else if recipe == Self::NUMERICAL_INPUT_RECIPE_V1 {
            "cell-action-head-numerical-shared-features-q24-v1"
        } else {
            return Err(CellActionHeadErrorV1::Binding);
        };
        let bytes = serde_json::to_vec(&(
            profile,
            recipe,
            self.spec.artifact_digest.into_array(),
            self.spec.source_profile_digest.into_array(),
            self.spec.source_input_width,
            self.spec
                .candidate_ids
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>(),
            self.head_cell_id.as_str(),
            self.head_generation.get(),
            self.feature_generation.get(),
            self.feature_space_digest.into_array(),
            self.head_digest.into_array(),
            self.feature_width,
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Digest32::of_bytes(&bytes))
    }

    /// Recheck public binding data against the actual immutable artifact.
    /// Consistency is not source authentication or an Encoder capability.
    pub(crate) fn validate_parent(
        &self,
        parent: &CellHeadArtifactV1,
    ) -> Result<(), CellActionHeadErrorV1> {
        validate_spec(&self.spec)?;
        let bytes = parent.to_bytes().map_err(CellActionHeadErrorV1::Artifact)?;
        let recipe = self.input_recipe()?;
        let expected = if recipe == CELL_ACTION_HEAD_INPUT_RECIPE_V1 {
            Self::for_head(self.spec.clone(), parent.head(), self.feature_generation)?
        } else {
            Self::for_numerical_shared_features(self.spec.clone(), parent)?
        };
        if Digest32::of_bytes(&bytes) != self.spec.artifact_digest || *self != expected {
            return Err(CellActionHeadErrorV1::Binding);
        }
        Ok(())
    }

    pub(crate) fn for_head(
        spec: CellActionHeadSpecV1,
        head: &CellHeadV1,
        feature_generation: Generation,
    ) -> Result<Self, CellActionHeadErrorV1> {
        validate_spec(&spec)?;
        if feature_generation != head.generation()
            || spec.candidate_ids.len() != head.action_width()
        {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_PROFILE_V1,
            CELL_ACTION_HEAD_INPUT_RECIPE_V1,
            spec.artifact_digest.into_array(),
            spec.source_profile_digest.into_array(),
            spec.source_input_width,
            spec.candidate_ids
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>(),
            head.cell_id().as_str(),
            head.generation().get(),
            feature_generation.get(),
            head.encoder_digest().into_array(),
            head.head_digest().into_array(),
            head.input_width(),
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Self {
            spec,
            head_cell_id: head.cell_id().clone(),
            head_generation: head.generation(),
            feature_generation,
            feature_space_digest: head.encoder_digest(),
            head_digest: head.head_digest(),
            feature_width: head.input_width(),
            binding_digest: Digest32::of_bytes(&bytes),
        })
    }
}

pub(crate) fn validate_spec(spec: &CellActionHeadSpecV1) -> Result<(), CellActionHeadErrorV1> {
    if spec.artifact_digest.is_zero()
        || spec.source_profile_digest.is_zero()
        || !(5..=256).contains(&spec.source_input_width)
        || !(1..=16).contains(&spec.candidate_ids.len())
        || spec
            .candidate_ids
            .iter()
            .enumerate()
            .any(|(i, id)| spec.candidate_ids[..i].contains(id))
    {
        return Err(CellActionHeadErrorV1::Binding);
    }
    Ok(())
}

/// Freeze these exact owner-supplied assertions before dispatch. An evidence
/// digest is a content binding, not authentication or a freshness guarantee.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadRequestV1 {
    pub request_id: StableId,
    pub binding_digest: Digest32,
    /// The Observe Cell can differ from the action head's Decide Cell.
    pub source_cell_id: StableId,
    pub source_evidence_digest: Digest32,
    pub source_profile_digest: Digest32,
    pub input_digest: Digest32,
    pub input_q24: Vec<i64>,
}

impl CellActionHeadRequestV1 {
    /// Preflight and identify a request against the actual port binding.
    pub fn digest_for(
        &self,
        binding: &CellActionHeadBindingV1,
    ) -> Result<Digest32, CellActionHeadErrorV1> {
        if self.binding_digest.is_zero()
            || self.binding_digest != binding.binding_digest
            || binding.input_recipe()? != CELL_ACTION_HEAD_INPUT_RECIPE_V1
            || self.source_profile_digest != binding.spec.source_profile_digest
            || self.source_evidence_digest.is_zero()
            || !(5..=256).contains(&self.input_q24.len())
            || self.input_q24.len() != binding.spec.source_input_width
            || self
                .input_q24
                .iter()
                .any(|value| !(0..=MAX_CELL_HEAD_Q24_V1).contains(value))
            || self.input_digest != canonical_shared_encoder_input_digest_v1(&self.input_q24)
        {
            return Err(CellActionHeadErrorV1::Request);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_PROFILE_V1,
            CELL_ACTION_HEAD_INPUT_RECIPE_V1,
            self.request_id.as_str(),
            self.binding_digest.into_array(),
            self.source_cell_id.as_str(),
            self.source_evidence_digest.into_array(),
            self.source_profile_digest.into_array(),
            self.input_digest.into_array(),
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Owner calls may themselves use an explicit frozen panel; they are not a
/// claim about physical base forwards. Time excludes cold-load construction.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CellActionHeadCostV1 {
    pub encoder_owner_attempts: u64,
    pub head_attempts: u64,
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadFeaturesV1 {
    pub feature_digest: Digest32,
    /// Actual validated Encoder output, including when head evaluation fails.
    /// Persisted values are evidence, never a reconstructed Encoder authority.
    pub values_q24: Arc<[i64]>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadAttemptV1 {
    pub binding_digest: Digest32,
    /// Invalid requests are refused before hashing an unbounded input.
    pub request_digest: Option<Digest32>,
    pub features: Option<CellActionHeadFeaturesV1>,
    pub outcome: Result<CellHeadOutputV1, CellActionHeadErrorV1>,
    pub cost: CellActionHeadCostV1,
    pub authority: AuthorityPosture,
}

/// Numerical execution only. The host must persist admission before execute,
/// retain this entire attempt, and recover by readback without redispatch.
/// An indeterminate backend outcome fences this live instance permanently.
/// Cold construction does not establish a previous backend's quiescence; the
/// host must independently resolve or isolate it before admitting a new owner.
pub trait CellActionHeadPortV1 {
    fn binding(&self) -> &CellActionHeadBindingV1;
    fn execute(&mut self, request: &CellActionHeadRequestV1) -> CellActionHeadAttemptV1;
    /// Process-local inspection, not durable or multi-request recovery.
    fn last_attempt(&self) -> Option<&CellActionHeadAttemptV1>;
}

pub struct FrozenCellActionHeadV1<D> {
    binding: CellActionHeadBindingV1,
    artifact: CellHeadArtifactV1,
    encoder: SharedEncoderOwnerV1<D>,
    last_attempt: Option<CellActionHeadAttemptV1>,
}

impl<D: SharedEncoderDriver> FrozenCellActionHeadV1<D> {
    pub fn from_bytes(
        bytes: &[u8],
        spec: CellActionHeadSpecV1,
        encoder: SharedEncoderOwnerV1<D>,
    ) -> Result<Self, CellActionHeadErrorV1> {
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1 {
            return Err(CellActionHeadErrorV1::Binding);
        }
        validate_spec(&spec)?;
        if Digest32::of_bytes(bytes) != spec.artifact_digest {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let artifact =
            CellHeadArtifactV1::from_bytes(bytes).map_err(CellActionHeadErrorV1::Artifact)?;
        let head = artifact.head();
        if encoder.encoder_digest() != head.encoder_digest()
            || encoder.generation() != head.generation()
        {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let binding = CellActionHeadBindingV1::for_head(spec, head, encoder.generation())?;
        Ok(Self {
            binding,
            artifact,
            encoder,
            last_attempt: None,
        })
    }
}

impl<D: SharedEncoderDriver> CellActionHeadPortV1 for FrozenCellActionHeadV1<D> {
    fn binding(&self) -> &CellActionHeadBindingV1 {
        &self.binding
    }

    fn execute(&mut self, request: &CellActionHeadRequestV1) -> CellActionHeadAttemptV1 {
        let started = Instant::now();
        let mut cost = CellActionHeadCostV1::default();
        let mut features = None;
        let validated = request.digest_for(&self.binding);
        let request_digest = validated.as_ref().ok().copied();
        if let Some(original) = self.last_attempt.as_ref().filter(|attempt| {
            matches!(
                &attempt.outcome,
                Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
                    SharedEncoderDriverError::Indeterminate
                )))
            )
        }) {
            if request_digest.is_some() && request_digest == original.request_digest {
                return original.clone();
            }
            cost.elapsed_nanos = started.elapsed().as_nanos();
            return CellActionHeadAttemptV1 {
                binding_digest: self.binding.binding_digest,
                request_digest,
                features: None,
                outcome: Err(CellActionHeadErrorV1::DispatchFenced),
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
                .map_err(CellActionHeadErrorV1::Encoder)?;
            features = Some(CellActionHeadFeaturesV1 {
                feature_digest: batch.feature_digest(),
                values_q24: batch.shared_feature_vector_q24(),
            });
            cost.head_attempts += 1;
            self.artifact
                .head()
                .evaluate(&batch)
                .map_err(CellActionHeadErrorV1::Head)
        });
        cost.elapsed_nanos = started.elapsed().as_nanos();
        let attempt = CellActionHeadAttemptV1 {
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

    fn last_attempt(&self) -> Option<&CellActionHeadAttemptV1> {
        self.last_attempt.as_ref()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellActionHeadErrorV1 {
    Binding,
    Request,
    Encoding,
    /// A prior indeterminate dispatch remains the live owner's last attempt.
    DispatchFenced,
    Artifact(CellHeadArtifactError),
    Encoder(SharedEncoderError),
    Head(CellHeadError),
}

impl fmt::Display for CellActionHeadErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for CellActionHeadErrorV1 {}

#[cfg(test)]
#[path = "cell_action_head_tests.rs"]
mod tests;
