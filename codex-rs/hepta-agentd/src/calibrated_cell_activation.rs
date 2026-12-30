//! Fixed numeric adapter for an already-observed two-candidate policy request.
//!
//! This is structured-router imitation, not token/tool-argument generation.
//! Utility/confidence/OOD are existing upstream scores: their cost and semantics
//! remain dependencies. No source authentication, causal ordering, calibration,
//! Replay, ModelUpdate, adoption or effect authority is created here.
//! Q24 is lossy: distinct Q32 policy decisions can share these coordinates.
//! Retain the original Q32 policy gates and evaluate errors by decision margin.

use std::error::Error;
use std::fmt;

use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_neuron::CellActivationIdentityEncoderV1;
use codex_hepta_neuron::SharedEncoderError;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

pub const CALIBRATED_CELL_ACTIVATION_WIDTH_V1: usize = 14;
pub const CALIBRATED_CELL_ACTIVATION_PROFILE_V1: &str =
    "calibrated-two-candidate-policy-inputs-q24-v1";
const Q: i64 = 1 << 24;
const RECIPE: &[u8] = b"ordered-candidates:[legal,veto,confidence,ood,utility];risk:[low,elevated,high];minimum-confidence;round-nearest-ties-up;reject-utility-ood;deterministic-only";

/// Freeze these admitted meanings before observing labels or selecting a fit.
/// Digests bind assertions; the production host authenticates their origins.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CalibratedCellProfileSpecV1 {
    pub candidate_ids: [StableId; 2],
    pub action_semantics_digest: Digest32,
    pub score_semantics_digest: Digest32,
    pub policy_digest: Digest32,
    pub policy_generation: u64,
    pub objective_class_digest: Digest32,
    /// A policy decision input kept fixed rather than omitted from the model.
    pub maximum_in_domain_ood_score: ProbabilityQ32,
    pub utility_lower: FixedQ32,
    pub utility_upper: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CalibratedCellActivationProfileV1 {
    spec: CalibratedCellProfileSpecV1,
    source_profile: Digest32,
}

/// Descriptive predecision coordinates. Private fields prevent relabeling this
/// adapter's output; they do not turn a caller-supplied request into evidence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CalibratedCellActivationV1 {
    request_id: StableId,
    request_digest: Digest32,
    source_profile: Digest32,
    input: [i64; CALIBRATED_CELL_ACTIVATION_WIDTH_V1],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CalibratedCellActivationErrorV1 {
    InvalidProfile,
    CandidateOrder,
    PolicyBinding,
    IncompleteCandidateSet,
    RandomAssignment,
    UtilityOutOfRange(usize),
    RequestCommitment,
    UnsupportedTeacherDisposition,
    UnknownTeacherAction,
    EncoderBinding,
    Encoder(SharedEncoderError),
}

impl fmt::Display for CalibratedCellActivationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CalibratedCellActivationErrorV1 {}

impl CalibratedCellActivationProfileV1 {
    pub fn new(spec: CalibratedCellProfileSpecV1) -> Result<Self, CalibratedCellActivationErrorV1> {
        if spec.candidate_ids[0] == spec.candidate_ids[1]
            || spec.policy_generation == 0
            || spec.utility_lower.raw() >= spec.utility_upper.raw()
            || [
                spec.action_semantics_digest,
                spec.score_semantics_digest,
                spec.policy_digest,
                spec.objective_class_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(CalibratedCellActivationErrorV1::InvalidProfile);
        }
        let mut bytes = CALIBRATED_CELL_ACTIVATION_PROFILE_V1.as_bytes().to_vec();
        bytes.push(0);
        bytes.extend_from_slice(RECIPE);
        for id in &spec.candidate_ids {
            bytes.extend_from_slice(&(id.as_str().len() as u64).to_le_bytes());
            bytes.extend_from_slice(id.as_str().as_bytes());
        }
        for digest in [
            spec.action_semantics_digest,
            spec.score_semantics_digest,
            spec.policy_digest,
            spec.objective_class_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&spec.policy_generation.to_le_bytes());
        bytes.extend_from_slice(&spec.maximum_in_domain_ood_score.raw().to_le_bytes());
        bytes.extend_from_slice(&spec.utility_lower.raw().to_le_bytes());
        bytes.extend_from_slice(&spec.utility_upper.raw().to_le_bytes());
        Ok(Self {
            spec,
            source_profile: Digest32::of_bytes(&bytes),
        })
    }

    pub fn source_profile_digest(&self) -> Digest32 {
        self.source_profile
    }

    /// Preserve the real identity driver's generation/feature-space contract.
    pub fn encoder_owner(
        &self,
        generation: Generation,
    ) -> Result<
        SharedEncoderOwnerV1<CellActivationIdentityEncoderV1>,
        CalibratedCellActivationErrorV1,
    > {
        CellActivationIdentityEncoderV1::new(
            self.source_profile,
            generation,
            CALIBRATED_CELL_ACTIVATION_WIDTH_V1,
        )
        .and_then(CellActivationIdentityEncoderV1::into_owner)
        .map_err(CalibratedCellActivationErrorV1::Encoder)
    }

    /// Consume only the predecision request. This never runs the policy, reads
    /// its selected action, or manufactures a usefulness/value label. Policy
    /// owners still validate artifact currentness, support and completeness.
    pub fn encode(
        &self,
        request: &CalibratedDecisionRequestV1,
    ) -> Result<CalibratedCellActivationV1, CalibratedCellActivationErrorV1> {
        use CalibratedCellActivationErrorV1 as E;
        if request.candidates.len() != 2
            || request.candidates[0].candidate_id != self.spec.candidate_ids[0]
            || request.candidates[1].candidate_id != self.spec.candidate_ids[1]
        {
            return Err(E::CandidateOrder);
        }
        if request.policy_digest != self.spec.policy_digest
            || request.policy_generation != self.spec.policy_generation
            || request.objective_class_digest != self.spec.objective_class_digest
            || request.ood.maximum_in_domain_score != self.spec.maximum_in_domain_ood_score
        {
            return Err(E::PolicyBinding);
        }
        if request.completeness.candidate_count != 2
            || request.completeness.omitted_count_bound != 0
        {
            return Err(E::IncompleteCandidateSet);
        }
        if !matches!(request.assignment, AssignmentModeV1::Deterministic) {
            return Err(E::RandomAssignment);
        }
        let mut input = [0; CALIBRATED_CELL_ACTIVATION_WIDTH_V1];
        let lower = i128::from(self.spec.utility_lower.raw());
        let upper = i128::from(self.spec.utility_upper.raw());
        for (index, candidate) in request.candidates.iter().enumerate() {
            let utility = i128::from(candidate.utility.raw());
            if !(lower..=upper).contains(&utility) {
                return Err(E::UtilityOutOfRange(index));
            }
            let offset = index * 5;
            input[offset] = i64::from(candidate.legal) * Q;
            input[offset + 1] = i64::from(candidate.hard_veto) * Q;
            input[offset + 2] = probability_q24(candidate.calibrated_confidence.raw());
            input[offset + 3] = probability_q24(candidate.ood_score.raw());
            let denominator = upper - lower;
            input[offset + 4] =
                (((utility - lower) * i128::from(Q) + denominator / 2) / denominator) as i64;
        }
        input[match request.risk_class {
            RiskClass::Low => 10,
            RiskClass::Elevated => 11,
            RiskClass::High => 12,
        }] = Q;
        input[13] = probability_q24(request.minimum_confidence.raw());
        Ok(CalibratedCellActivationV1 {
            request_id: request.decision_id.clone(),
            request_digest: canonical_calibrated_request_digest_v1(request)
                .map_err(|_| E::RequestCommitment)?,
            source_profile: self.source_profile,
            input,
        })
    }

    /// Pure one-hot interpretation of a separately observed teacher action.
    /// The host must prove its relation to the original input before training.
    /// SlowPath/Abstained remain explicit nontraining events, never fake labels.
    pub fn teacher_label(
        &self,
        disposition: &CalibratedDispositionV1,
    ) -> Result<[i64; 2], CalibratedCellActivationErrorV1> {
        use CalibratedCellActivationErrorV1 as E;
        let CalibratedDispositionV1::Selected(selected) = disposition else {
            return Err(E::UnsupportedTeacherDisposition);
        };
        let index = self
            .spec
            .candidate_ids
            .iter()
            .position(|id| id == selected)
            .ok_or(E::UnknownTeacherAction)?;
        let mut label = [0; 2];
        label[index] = Q;
        Ok(label)
    }
}

fn probability_q24(raw_q32: u64) -> i64 {
    // ProbabilityQ32 bounds raw input by 2^32. No floating-point arithmetic.
    ((raw_q32 + 128) >> 8) as i64
}

impl CalibratedCellActivationV1 {
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub fn source_profile_digest(&self) -> Digest32 {
        self.source_profile
    }
    pub fn values_q24(&self) -> &[i64; CALIBRATED_CELL_ACTIVATION_WIDTH_V1] {
        &self.input
    }
    pub fn input_digest(&self) -> Digest32 {
        canonical_shared_encoder_input_digest_v1(&self.input)
    }

    /// Produce a real private batch through the original identity owner.
    /// Replaying these descriptive coordinates grants no source/ModelUpdate use.
    pub fn encode_for_cells(
        &self,
        owner: &mut SharedEncoderOwnerV1<CellActivationIdentityEncoderV1>,
        cell_ids: &[StableId],
    ) -> Result<SharedFeatureBatchV1, CalibratedCellActivationErrorV1> {
        let expected = CellActivationIdentityEncoderV1::new(
            self.source_profile,
            owner.generation(),
            CALIBRATED_CELL_ACTIVATION_WIDTH_V1,
        )
        .map_err(CalibratedCellActivationErrorV1::Encoder)?;
        if owner.encoder_digest() != expected.encoder_digest() {
            return Err(CalibratedCellActivationErrorV1::EncoderBinding);
        }
        owner
            .encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: self.request_id.clone(),
                    generation: owner.generation(),
                    encoder_digest: owner.encoder_digest(),
                    input_digest: self.input_digest(),
                    input_features_q24: self.input.to_vec(),
                },
                cell_ids,
            )
            .map_err(CalibratedCellActivationErrorV1::Encoder)
    }
}

#[cfg(test)]
#[path = "calibrated_cell_activation_tests.rs"]
mod tests;
