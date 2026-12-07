//! A separate signed-feature risk model for feedback from executed programs.
//! Candidate slots are not stable action classes. One shared binary GoalError
//! head consumes the selected program's own full feature vector; an unexecuted
//! program contributes no row. These values confer no policy/adoption rights.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;

use crate::SemanticEncoderIdentityV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_wire::require_digest;

pub(super) const WIDTH: usize = 1024;
pub(super) const TARGET: &str = "actual-executed-program-independent-reference-goal-error";
pub(super) const RECIPE: &str = "hepta.observed-selected-program.binary-goal-error.logistic.v1";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum UseScope {
    ResearchCandidateOnly,
}

#[derive(Deserialize)]
struct OriginalNumbers {
    parameters_sha256: String,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64_vector")]
    mean: Vec<f64>,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64_vector")]
    scale: Vec<f64>,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64_vector")]
    coefficients: Vec<f64>,
    #[serde(deserialize_with = "crate::cell_semantic_number::exact_f64")]
    bias: f64,
}

#[derive(Deserialize)]
struct OriginalCheckpointNumbers {
    heads: Vec<OriginalNumbers>,
}

/// A single stable target head, never one head per left/right candidate slot.
/// The original train-only normalization is frozen. The full 1024 signed FP32
/// input stays intact; there is no clipping, quantization or slot encoding.
#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObservedGoalErrorModelV1 {
    schema: String,
    use_scope: UseScope,
    target: String,
    pub(super) encoder: SemanticEncoderIdentityV1,
    pub(super) base: String,
    origin_checkpoint: String,
    origin_readout: String,
    pub(super) generation: u64,
    pub(super) mean: Vec<f64>,
    pub(super) scale: Vec<f64>,
    pub(super) coefficients: Vec<f64>,
    pub(super) bias: f64,
}

impl ObservedGoalErrorModelV1 {
    /// Import one explicitly named original readout as the parent.
    /// Its parameter ID identifies a stable ensemble member, not an action.
    /// The whole original checkpoint pin binds every normalization/parameter
    /// byte. Import is descriptive and does not claim the model is qualified.
    /// Decimal numbers retain their original lexemes for Rust's IEEE parser.
    /// Cross-language bit equivalence still requires a numerical witness.
    /// Binary persistence starts with the resulting Rust research model.
    pub fn from_frozen_readout(
        original: &[u8],
        expected_checkpoint: Digest32,
        original_readout: Digest32,
    ) -> SemanticPredictionResultV1<Self> {
        if original.is_empty()
            || original.len() > 1024 * 1024
            || expected_checkpoint.is_zero()
            || original_readout.is_zero()
            || Digest32::of_bytes(original) != expected_checkpoint
        {
            return Err("exact bounded original risk checkpoint required".into());
        }
        let value: Value = serde_json::from_slice(original)?;
        if value["schema"] != "hepta.software-pred-checkpoint.v1" || value["target"] != "goal_error"
        {
            return Err("explicit original GoalError checkpoint required".into());
        }
        let heads = value["heads"]
            .as_array()
            .ok_or("original readouts absent")?;
        let matches = heads
            .iter()
            .filter(|head| head["parameters_sha256"] == original_readout.to_string())
            .collect::<Vec<_>>();
        if matches.len() != 1 {
            return Err("exact stable original readout identity required".into());
        }
        let head = matches[0];
        if head["kind"] != "trained_frozen_feature_logistic_readout"
            || head["feature_count"] != WIDTH
            || head["base_sha256"] != value["base_sha256"]
            || head["base_weights_updated"] != false
        {
            return Err("original signed-feature readout basis changed".into());
        }
        let original_numbers: OriginalCheckpointNumbers = serde_json::from_slice(original)?;
        let numbers = original_numbers
            .heads
            .into_iter()
            .find(|head| head.parameters_sha256 == original_readout.to_string())
            .ok_or("original numerical readout absent")?;
        let model = Self {
            schema: "hepta.observed-program-goal-error-model.v1".into(),
            use_scope: UseScope::ResearchCandidateOnly,
            target: TARGET.into(),
            encoder: serde_json::from_value(value["encoder_identity"].clone())?,
            base: value["base_sha256"]
                .as_str()
                .ok_or("original base missing")?
                .into(),
            origin_checkpoint: expected_checkpoint.to_string(),
            origin_readout: original_readout.to_string(),
            generation: 1,
            mean: numbers.mean,
            scale: numbers.scale,
            coefficients: numbers.coefficients,
            bias: numbers.bias,
        };
        model.validate()?;
        Ok(model)
    }

    pub fn encoder(&self) -> &SemanticEncoderIdentityV1 {
        &self.encoder
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn target_semantics(&self) -> &str {
        &self.target
    }
    pub fn original_checkpoint(&self) -> SemanticPredictionResultV1<Digest32> {
        require_digest(&self.origin_checkpoint)
    }
    pub fn original_readout(&self) -> SemanticPredictionResultV1<Digest32> {
        require_digest(&self.origin_readout)
    }
    pub fn digest(&self) -> SemanticPredictionResultV1<Digest32> {
        Ok(Digest32::of_bytes(&serde_json::to_vec(self)?))
    }
    /// Binary parameter commitment, independent of Python JSON float spelling.
    pub fn numerical_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.parameter_bytes())
    }
    pub(super) fn parameter_bytes(&self) -> Vec<u8> {
        let mut bytes = b"hepta.observed-program-risk.f64-parameters.v1".to_vec();
        for value in self
            .mean
            .iter()
            .chain(&self.scale)
            .chain(&self.coefficients)
            .chain(std::iter::once(&self.bias))
        {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }
    /// Exact IEEE-754 restore; JSON remains the human-readable description.
    pub(super) fn restore_parameters(&mut self, bytes: &[u8]) -> SemanticPredictionResultV1<()> {
        self.validate()?;
        let bytes = bytes
            .strip_prefix(b"hepta.observed-program-risk.f64-parameters.v1")
            .ok_or("risk numerical payload domain differs")?;
        if bytes.len() != (3 * WIDTH + 1) * 8 {
            return Err("risk numerical payload width differs".into());
        }
        let values = bytes
            .chunks_exact(8)
            .map(|part| f64::from_le_bytes(part.try_into().expect("exact f64 chunk")))
            .collect::<Vec<_>>();
        self.mean.copy_from_slice(&values[..WIDTH]);
        self.scale.copy_from_slice(&values[WIDTH..2 * WIDTH]);
        self.coefficients
            .copy_from_slice(&values[2 * WIDTH..3 * WIDTH]);
        self.bias = values[3 * WIDTH];
        self.validate()
    }
    /// An uncalibrated research estimate. Never supply it as a qualified
    /// confidence, IndependentSelection result or an adopted canonical policy.
    pub fn estimate_goal_error(
        &self,
        original_features: &[f32],
    ) -> SemanticPredictionResultV1<f64> {
        self.validate()?;
        Ok(sigmoid(self.logit(&self.normalized(original_features)?)?))
    }
    pub(super) fn validate(&self) -> SemanticPredictionResultV1<()> {
        if self.schema != "hepta.observed-program-goal-error-model.v1"
            || self.target != TARGET
            || self.generation == 0
            || !self.bias.is_finite()
            || [&self.mean, &self.scale, &self.coefficients]
                .iter()
                .any(|v| v.len() != WIDTH || v.iter().any(|x| !x.is_finite()))
            || self.scale.iter().any(|x| *x <= 0.0)
        {
            return Err("invalid full signed-feature GoalError model".into());
        }
        self.encoder.validate()?;
        for value in [&self.base, &self.origin_checkpoint, &self.origin_readout] {
            require_digest(value)?;
        }
        Ok(())
    }
    pub(super) fn normalized(&self, original: &[f32]) -> SemanticPredictionResultV1<Vec<f64>> {
        if original.len() != WIDTH || original.iter().any(|x| !x.is_finite()) {
            return Err("complete finite original signed FP32 feature required".into());
        }
        let values = original
            .iter()
            .zip(&self.mean)
            .zip(&self.scale)
            .map(|((x, mean), scale)| (f64::from(*x) - mean) / scale)
            .collect::<Vec<_>>();
        if values.iter().any(|x| !x.is_finite()) {
            return Err("feature normalization overflow; no clipping permitted".into());
        }
        Ok(values)
    }
    pub(super) fn logit(&self, normalized: &[f64]) -> SemanticPredictionResultV1<f64> {
        let value = self.bias
            + normalized
                .iter()
                .zip(&self.coefficients)
                .map(|(x, w)| x * w)
                .sum::<f64>();
        if !value.is_finite() {
            return Err("risk logit overflow; candidate unavailable".into());
        }
        Ok(value)
    }
}

pub(super) fn sigmoid(value: f64) -> f64 {
    if value >= 0.0 {
        1.0 / (1.0 + (-value).exp())
    } else {
        value.exp() / (1.0 + value.exp())
    }
}

/// New feedback law, independent of the legacy onehot Q24 imitation ABI.
/// The exact plan is persisted before fit admission. This training contract
/// makes no claim that its choices preceded data inspection or evaluation.
#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObservedGoalErrorUpdatePlanV1 {
    pub steps: u32,
    pub learning_rate: f64,
    pub parent_anchor_l2: f64,
    pub maximum_elapsed_micros: u64,
}

impl ObservedGoalErrorUpdatePlanV1 {
    pub(super) fn validate(&self) -> SemanticPredictionResultV1<()> {
        if !(1..=64).contains(&self.steps)
            || !self.learning_rate.is_finite()
            || !(0.0..=0.2).contains(&self.learning_rate)
            || self.learning_rate == 0.0
            || !self.parent_anchor_l2.is_finite()
            || !(0.0..=1.0).contains(&self.parent_anchor_l2)
            || !(1..=30_000_000).contains(&self.maximum_elapsed_micros)
        {
            return Err("bounded observed-risk update plan required".into());
        }
        Ok(())
    }
    pub fn recipe(&self) -> &str {
        RECIPE
    }
}
