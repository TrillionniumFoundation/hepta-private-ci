//! Full frozen semantic and measured policy profiles; no re-qualification.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, hash, require, stable};

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct EncoderWire { ids: [String; 2], hashes: [Hash; 5], numbers: [u64; 2], utilities: [i64; 2] }
impl EncoderWire {
    pub fn capture(spec: &CalibratedCellProfileSpecV1, profile: &CalibratedCellActivationProfileV1) -> PipelineResult<Self> {
        require(&CalibratedCellActivationProfileV1::new(spec.clone())? == profile, "exact original encoder constructor input")?;
        Ok(Self { ids: spec.candidate_ids.clone().map(|v| v.to_string()),
            hashes: [spec.action_semantics_digest, spec.score_semantics_digest, spec.policy_digest,
                spec.objective_class_digest, profile.source_profile_digest()].map(Digest32::into_array),
            numbers: [spec.policy_generation, spec.maximum_in_domain_ood_score.raw()],
            utilities: [spec.utility_lower.raw(), spec.utility_upper.raw()] })
    }
    pub fn restore(&self) -> PipelineResult<CalibratedCellActivationProfileV1> {
        let profile = CalibratedCellActivationProfileV1::new(CalibratedCellProfileSpecV1 {
            candidate_ids: [stable(&self.ids[0])?, stable(&self.ids[1])?], action_semantics_digest: hash(self.hashes[0]),
            score_semantics_digest: hash(self.hashes[1]), policy_digest: hash(self.hashes[2]),
            objective_class_digest: hash(self.hashes[3]), policy_generation: self.numbers[0],
            maximum_in_domain_ood_score: ProbabilityQ32::from_raw(self.numbers[1])?,
            utility_lower: FixedQ32::from_raw(self.utilities[0]), utility_upper: FixedQ32::from_raw(self.utilities[1]) })?;
        require(profile.source_profile_digest() == hash(self.hashes[4]), "original encoder profile digest")?;
        Ok(profile)
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct PolicyWire { id: String, hashes: [Hash; 12], numbers: [u64; 7], risk: u8 }
impl PolicyWire {
    pub fn capture(v: &CanonicalPolicyProfileV1) -> PipelineResult<Self> {
        Ok(Self { id: v.profile_id.to_string(), hashes: [v.policy_digest, v.objective_class_digest,
            v.scorer.model_digest, v.scorer.feature_schema_digest, v.scorer.output_schema_digest,
            v.scorer.score_semantics_digest, v.scorer.scorer_contract_digest, v.calibration_dataset_digest,
            v.ood_dataset_digest, v.calibration_artifact_digest, v.ood_artifact_digest,
            canonical_policy_profile_digest_v1(v)?].map(Digest32::into_array),
            numbers: [v.generation, v.valid_from_sequence, v.expires_after_sequence, v.minimum_confidence.raw(),
                u64::from(v.maximum_ece_ppm), u64::from(v.maximum_ood_false_acceptance_ppm), v.maximum_in_domain_score.raw()],
            risk: match v.risk_rule { CanonicalRiskRuleV1::HighOnlySlowPath => 0,
                CanonicalRiskRuleV1::ElevatedAndHighSlowPath => 1, CanonicalRiskRuleV1::AlwaysSlowPath => 2 } })
    }
    pub fn restore(&self) -> PipelineResult<CanonicalPolicyProfileV1> {
        let risk_rule = match self.risk { 0 => CanonicalRiskRuleV1::HighOnlySlowPath,
            1 => CanonicalRiskRuleV1::ElevatedAndHighSlowPath, 2 => CanonicalRiskRuleV1::AlwaysSlowPath,
            _ => return Err("retained risk rule".into()) };
        let v = CanonicalPolicyProfileV1 { profile_id: stable(&self.id)?, policy_digest: hash(self.hashes[0]),
            objective_class_digest: hash(self.hashes[1]), generation: self.numbers[0], valid_from_sequence: self.numbers[1],
            expires_after_sequence: self.numbers[2], minimum_confidence: ProbabilityQ32::from_raw(self.numbers[3])?,
            maximum_ece_ppm: self.numbers[4].try_into()?, maximum_ood_false_acceptance_ppm: self.numbers[5].try_into()?,
            maximum_in_domain_score: ProbabilityQ32::from_raw(self.numbers[6])?, risk_rule,
            scorer: LearnedScorerContractV1 { model_digest: hash(self.hashes[2]), feature_schema_digest: hash(self.hashes[3]),
                output_schema_digest: hash(self.hashes[4]), score_semantics_digest: hash(self.hashes[5]), scorer_contract_digest: hash(self.hashes[6]) },
            calibration_dataset_digest: hash(self.hashes[7]), ood_dataset_digest: hash(self.hashes[8]),
            calibration_artifact_digest: hash(self.hashes[9]), ood_artifact_digest: hash(self.hashes[10]) };
        require(canonical_policy_profile_digest_v1(&v)? == hash(self.hashes[11]), "exact original qualified profile")?;
        Ok(v)
    }
}
