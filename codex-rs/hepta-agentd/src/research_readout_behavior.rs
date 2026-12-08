//! A result-before-outcome research behavior contract. This pure description
//! interprets supplied scores/bytes; it grants no authority and claims neither
//! an actual entropy draw nor a Decision, execution, calibration or adoption.
use super::*;
use crate::SoftwareInferenceRequestV1;
use codex_hepta_types::ProbabilityQ32;

pub(super) const ACTIONS: [&str; 3] = ["program.left", "program.right", "abstain"];
const MASS: u64 = 1_u64 << 32;
const LOSER_MASS: u64 = 1_u64 << 30;
const SCHEMA: &str = "hepta.fresh-readout.registered-software-research-behavior.v1";

/// Frozen before the next task is observed. No runtime b/epsilon override is
/// accepted by this profile. Under uniform u32, interval cardinality / 2^32
/// gives exactly .75/.25/0. Supported target probabilities imply pi/mu <= 4.
pub(crate) fn rule_bytes() -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(&serde_json::json!({
        "schema": SCHEMA, "complete_actions": ACTIONS, "q32_total": MASS,
        "preferred_program_mass": MASS - LOSER_MASS, "other_program_mass": LOSER_MASS,
        "abstain_mass": 0, "rule_parameter_selection": "before new task results",
        "preferred_rule": "minimum uncalibrated goal-error; then public evidence SHA; then candidate ID",
        "authored_comparison": "same cached public pair; validated constant head gives .5/.5; same tie and mass rule",
        "counterfactual_sampling": "interpret the same original u32 for both distributions; no second draw or execution",
        "sampling_rule": "four OS bytes interpreted u32 little-endian; left interval first",
        "sampler_in_this_module": "interpretation only; no entropy or authority",
        "abstain_positive_target_mass": "HOLD: unsupported by this behavior",
        "qualified_risk": null, "selection_qualified": false, "adoption": "NO_ADOPTION",
        "rule_source_sha256": Digest32::of_bytes(include_bytes!("research_readout_behavior.rs")).to_string(),
        "pure_rank_source_sha256": Digest32::of_bytes(include_bytes!("research_readout_ranking.rs")).to_string()
    }))?)
}

/// Descriptive pins only. The next owner-backed stage must derive them from
/// actual immutable payloads and current source owners; this is not a token.
pub(super) struct DescriptiveBehaviorContextV1<'a> {
    pub(super) request: &'a SoftwareInferenceRequestV1,
    pub(super) feature_source: Digest32,
    pub(super) artifact_payload: Digest32,
    pub(super) source_session: Digest32,
}

pub(crate) struct ResearchReadoutBehaviorProposalV1 {
    original: Vec<u8>, digest: Digest32, preferred: String, masses: [u64; 3],
    authored_masses: [u64; 3], total_variation_q32: u64,
}

impl ResearchReadoutBehaviorProposalV1 {
    pub(super) fn describe(context: DescriptiveBehaviorContextV1<'_>, scores: &[Score]) -> Result<Self> {
        let request_bytes = context.request.canonical_bytes()?;
        if [context.feature_source, context.artifact_payload, context.source_session].iter().any(|pin| pin.is_zero())
            || context.request.candidates.iter().map(|c| c.candidate_id.as_str()).collect::<Vec<_>>() != ACTIONS[..2] {
            return Err("complete fixed public program pair and descriptive original pins required".into());
        }
        let preferred = ranking::preferred_program(scores)?.to_owned();
        for (score, candidate) in scores.iter().zip(&context.request.candidates) {
            let actual_public = Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&candidate.view)?)?);
            if score.candidate_id != candidate.candidate_id || score.evidence_sha256 != actual_public.to_string()
                || score.authored_baseline.to_bits() != 0.5_f64.to_bits() {
                return Err("behavior score does not describe this complete original public request".into());
            }
        }
        // The complete authored root has already been checked by the cold
        // consumer. Its zero coefficients/bias produce exactly .5 for both
        // cached activations; no additional forward or dot product is needed.
        let authored_preferred = scores.iter().min_by(|left, right|
            left.evidence_sha256.cmp(&right.evidence_sha256)
                .then_with(|| left.candidate_id.cmp(&right.candidate_id)))
            .ok_or("complete authored comparison absent")?.candidate_id.as_str();
        let masses = if preferred == ACTIONS[0] {
            [MASS - LOSER_MASS, LOSER_MASS, 0]
        } else { [LOSER_MASS, MASS - LOSER_MASS, 0] };
        let authored_masses = if authored_preferred == ACTIONS[0] {
            [MASS - LOSER_MASS, LOSER_MASS, 0]
        } else { [LOSER_MASS, MASS - LOSER_MASS, 0] };
        let total_variation_q32 = masses.iter().zip(authored_masses)
            .map(|(actual, authored)| actual.abs_diff(authored)).sum::<u64>() / 2;
        for mass in masses { ProbabilityQ32::from_raw(mass)?; }
        let rule = rule_bytes()?;
        let original = serde_json::to_vec(&serde_json::json!({
            "schema": "hepta.descriptive-readout-behavior-proposal.v2",
            "rule": serde_json::from_slice::<serde_json::Value>(&rule)?,
            "rule_sha256": Digest32::of_bytes(&rule).to_string(),
            "complete_public_request": context.request, "public_request_sha256": Digest32::of_bytes(&request_bytes).to_string(),
            "feature_source_sha256": context.feature_source.to_string(), "artifact_payload_sha256": context.artifact_payload.to_string(),
            "source_session_sha256": context.source_session.to_string(), "preferred_program": preferred,
            "complete_actions": ACTIONS, "behavior_q32_masses": masses, "program_scores": scores,
            "authored_baseline_probabilities": [0.5, 0.5], "authored_preferred_program": authored_preferred,
            "authored_behavior_q32_masses": authored_masses,
            "behavior_distribution_changed": masses != authored_masses,
            "total_variation_q32": total_variation_q32, "total_variation_denominator": MASS,
            "comparison_additional_forwards": 0, "comparison_additional_dot_products": 0,
            "task_utility_improvement": null,
            "score_ieee754_bits": scores.iter().map(|v| v.new_uncalibrated_goal_error.to_bits()).collect::<Vec<_>>(),
            "actual_entropy_draws": 0, "actual_decisions": 0, "actual_programs": 0,
            "current_authority": false, "qualified_risk": null, "adoption": "NO_ADOPTION"
        }))?;
        Ok(Self { digest: Digest32::of_bytes(&original), original, preferred, masses,
            authored_masses, total_variation_q32 })
    }
    pub(crate) fn original_bytes(&self) -> &[u8] { &self.original }
    pub(crate) fn digest(&self) -> Digest32 { self.digest }
    pub(crate) fn preferred_program(&self) -> &str { &self.preferred }
    pub(crate) fn behavior_masses(&self) -> [u64; 3] { self.masses }
    pub(crate) fn authored_behavior_masses(&self) -> [u64; 3] { self.authored_masses }

    /// Exact arithmetic only. Product dispatch must obtain and journal its
    /// own real entropy once; supplied bytes here prove no producer custody.
    pub(crate) fn interpret_supplied_bytes(&self, bytes: [u8; 4]) -> Result<DescriptiveBehaviorSampleV1> {
        let value = u32::from_le_bytes(bytes);
        let chosen = usize::from(u64::from(value) >= self.masses[0]);
        let authored_chosen = usize::from(u64::from(value) >= self.authored_masses[0]);
        Ok(DescriptiveBehaviorSampleV1 {
            bytes, value, chosen, propensity: ProbabilityQ32::from_raw(self.masses[chosen])?,
            proposal_digest: self.digest, authored_chosen, masses: self.masses,
            authored_masses: self.authored_masses, total_variation_q32: self.total_variation_q32,
        })
    }
}

pub(crate) struct DescriptiveBehaviorSampleV1 {
    bytes: [u8; 4], value: u32, chosen: usize,
    propensity: ProbabilityQ32, proposal_digest: Digest32,
    authored_chosen: usize, masses: [u64; 3], authored_masses: [u64; 3], total_variation_q32: u64,
}
impl DescriptiveBehaviorSampleV1 {
    pub(crate) fn candidate_id(&self) -> &'static str { ACTIONS[self.chosen] }
    pub(crate) fn propensity(&self) -> ProbabilityQ32 { self.propensity }
    pub(crate) fn original_bytes(&self) -> Result<Vec<u8>> {
        Ok(serde_json::to_vec(&serde_json::json!({
            "schema": "hepta.descriptive-readout-sample-interpretation.v2",
            "supplied_bytes": self.bytes, "u32_le": self.value,
            "chosen_candidate": self.candidate_id(), "behavior_probability_q32": self.propensity.raw(),
            "complete_actions": ACTIONS, "behavior_q32_masses": self.masses,
            "authored_behavior_q32_masses": self.authored_masses,
            "behavior_distribution_changed": self.masses != self.authored_masses,
            "total_variation_q32": self.total_variation_q32, "total_variation_denominator": MASS,
            "same_word_authored_counterfactual_candidate": ACTIONS[self.authored_chosen],
            "same_word_authored_counterfactual_probability_q32": self.authored_masses[self.authored_chosen],
            "same_word_counterfactual_action_changed": self.chosen != self.authored_chosen,
            "counterfactual_executed": false, "comparison_additional_entropy_draws": 0,
            "comparison_additional_forwards": 0, "comparison_additional_programs": 0,
            "task_utility_improvement": null, "selection_qualified": false,
            "proposal_sha256": self.proposal_digest.to_string(),
            "actual_entropy_draw_attested": false, "effect_authority": false
        }))?)
    }
}

#[cfg(test)]
#[path="research_readout_behavior_tests.rs"]
mod tests;
