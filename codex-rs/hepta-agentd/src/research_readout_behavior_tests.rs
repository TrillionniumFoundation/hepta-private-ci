//! Synthetic scores/entropy interpretation only: no model, labels or effects.
use super::*;
use crate::{SoftwarePublicCandidateV1, SoftwarePublicViewV1};
use pretty_assertions::assert_eq;

fn request() -> SoftwareInferenceRequestV1 {
    SoftwareInferenceRequestV1 { schema: "hepta.software-inference-request.v1".into(), request_id: "rule-mechanism".into(),
        candidates: std::array::from_fn(|i| SoftwarePublicCandidateV1 {candidate_id: ACTIONS[i].into(),
            view: SoftwarePublicViewV1 {schema: "hepta.software-view.v1".into(), context: "numeric".into(),
                specification: "return the input unchanged".into(), source: format!("def solve(x): return x + {i}")}}) }
}
fn scores(request: &SoftwareInferenceRequestV1, values: [f64; 2]) -> Result<Vec<Score>> {
    request.candidates.iter().zip(values).map(|(candidate, value)| Ok(Score {
        candidate_id: candidate.candidate_id.clone(), evidence_sha256: Digest32::of_bytes(
            &crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&candidate.view)?)?).to_string(),
        feature_operation: format!("mechanism:{}", candidate.candidate_id), feature_f32le_sha256: Digest32::of_bytes(b"no tensor executed").to_string(),
        authored_baseline: 0.5, new_uncalibrated_goal_error: value, qualified_upper_risk: None,
    })).collect()
}
fn context(request: &SoftwareInferenceRequestV1) -> DescriptiveBehaviorContextV1<'_> {
    DescriptiveBehaviorContextV1 {request, feature_source: Digest32::of_bytes(b"synthetic feature description"),
        artifact_payload: Digest32::of_bytes(b"synthetic model description"), source_session: Digest32::of_bytes(b"synthetic source description")}
}

#[test]
fn exact_q32_intervals_change_behavior_without_claiming_a_real_draw() -> Result<()> {
    let request = request();
    for (values, expected, threshold) in [([0.2, 0.7], [3_u64 << 30, 1_u64 << 30, 0], 3_u32 << 30),
        ([0.7, 0.2], [1_u64 << 30, 3_u64 << 30, 0], 1_u32 << 30)] {
        let proposal = ResearchReadoutBehaviorProposalV1::describe(context(&request), &scores(&request, values)?)?;
        assert_eq!(proposal.behavior_masses(), expected);
        assert_eq!(expected.iter().sum::<u64>(), MASS);
        for (value, chosen) in [(0, 0), (threshold - 1, 0), (threshold, 1), (u32::MAX, 1)] {
            let sample = proposal.interpret_supplied_bytes(value.to_le_bytes())?;
            assert_eq!(sample.candidate_id(), ACTIONS[chosen]);
            assert_eq!(sample.propensity().raw(), expected[chosen]);
            let original: serde_json::Value = serde_json::from_slice(&sample.original_bytes()?)?;
            assert_eq!(original["actual_entropy_draw_attested"], false);
        }
        let original: serde_json::Value = serde_json::from_slice(proposal.original_bytes())?;
        assert_eq!(original["qualified_risk"], serde_json::Value::Null);
        assert_eq!(original["actual_entropy_draws"], 0);
        assert_eq!(proposal.digest(), Digest32::of_bytes(proposal.original_bytes()));
    }
    Ok(())
}

#[test]
fn public_tie_complete_support_and_no_qualified_risk_are_enforced() -> Result<()> {
    let request = request(); let mut values = scores(&request, [0.5, 0.5])?;
    let preferred = if values[0].evidence_sha256 < values[1].evidence_sha256 {ACTIONS[0]} else {ACTIONS[1]};
    assert_eq!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values)?.preferred_program(), preferred);
    values[0].qualified_upper_risk = Some(0.1);
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values).is_err());
    values[0].qualified_upper_risk = None; values[0].new_uncalibrated_goal_error = f64::NAN;
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values).is_err());
    values[0].new_uncalibrated_goal_error = 0.5; values[0].authored_baseline = 0.4;
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values).is_err());
    values[0].authored_baseline = 0.5; values.swap(0, 1);
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values).is_err());
    values.pop(); assert!(ResearchReadoutBehaviorProposalV1::describe(context(&request), &values).is_err());
    Ok(())
}

#[test]
fn changed_scores_only_change_behavior_when_rank_changes_and_reuse_the_same_word() -> Result<()> {
    let request = request();
    let baseline = ResearchReadoutBehaviorProposalV1::describe(context(&request), &scores(&request, [0.5, 0.5])?)?;
    let baseline_left = baseline.preferred_program() == ACTIONS[0];
    for (reversed, expected_tv) in [(false, 0), (true, 1_u64 << 31)] {
        let values = if baseline_left != reversed {[0.1, 0.9]} else {[0.9, 0.1]};
        let proposal = ResearchReadoutBehaviorProposalV1::describe(context(&request), &scores(&request, values)?)?;
        let report: serde_json::Value = serde_json::from_slice(proposal.original_bytes())?;
        assert_eq!((proposal.authored_behavior_masses(), report["behavior_distribution_changed"].as_bool(),
            report["total_variation_q32"].as_u64()),
            (baseline.behavior_masses(), Some(reversed), Some(expected_tv)));
        // With the two pre-frozen distributions, disagreement occupies exactly
        // [2^30, 3*2^30), i.e. half of all u32 words. The extreme tails agree.
        for word in [0_u32, (1_u32 << 30)-1, 1_u32 << 30, 1_u32 << 31, (3_u32 << 30)-1, 3_u32 << 30, u32::MAX] {
            let sample = proposal.interpret_supplied_bytes(word.to_le_bytes())?;
            let original: serde_json::Value = serde_json::from_slice(&sample.original_bytes()?)?;
            let expected_changed = reversed && ((1_u32 << 30)..(3_u32 << 30)).contains(&word);
            assert_eq!((original["u32_le"].as_u64(), original["same_word_authored_counterfactual_candidate"].as_str(),
                original["same_word_counterfactual_action_changed"].as_bool(), original["counterfactual_executed"].as_bool()),
                (Some(u64::from(word)), Some(baseline.interpret_supplied_bytes(word.to_le_bytes())?.candidate_id()),
                    Some(expected_changed), Some(false)));
        }
    }
    Ok(())
}

#[test]
fn complete_public_input_and_descriptive_source_binding_change_digest() -> Result<()> {
    let request = request(); let values = scores(&request, [0.1, 0.9])?;
    let original = ResearchReadoutBehaviorProposalV1::describe(context(&request), &values)?;
    let mut other = context(&request); other.source_session = Digest32::of_bytes(b"another descriptive session");
    assert_ne!(ResearchReadoutBehaviorProposalV1::describe(other, &values)?.digest(), original.digest());
    let mut changed = request.clone(); changed.candidates[0].view.source.push(' ');
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&changed), &values).is_err());
    changed = request.clone(); changed.candidates.swap(0, 1);
    assert!(ResearchReadoutBehaviorProposalV1::describe(context(&changed), &values).is_err());
    let rule: serde_json::Value = serde_json::from_slice(&rule_bytes()?)?;
    assert_eq!(rule["other_program_mass"], 1_u64 << 30);
    assert_eq!(rule["abstain_mass"], 0);
    Ok(())
}
