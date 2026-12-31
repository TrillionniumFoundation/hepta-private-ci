use super::super::*;
use super::admission;
use super::codec;
use super::codec::BODY;
use super::codec::word;
use pretty_assertions::assert_eq;

fn id(text: &str) -> StableId {
    StableId::new(text).unwrap_or_else(|error| panic!("{error}"))
}
fn input() -> NduPlanEvaluationInputV1 {
    NduPlanEvaluationInputV1 {
        objective_digest: Digest32::of_bytes(b"objective"),
        body_generation: Generation::new(/*value*/ 1).unwrap_or_else(|error| panic!("{error}")),
        evaluation_policy_digest: Digest32::of_bytes(b"policy"),
        evaluation_digest: Digest32::of_bytes(b"evaluation"),
        evaluated_candidate_ids: vec![id("b"), id("abstain"), id("a")],
        rejected_candidate_ids: vec![id("c")],
        pareto_candidate_ids: vec![id("b"), id("a")],
        advisory_candidate_id: Some(id("a")),
        uncertainty_digest: Digest32::of_bytes(b"uncertainty"),
        disposition: PlanningEvaluationDispositionV1::ScalarizedRecommendation,
    }
}
fn original(mut input: NduPlanEvaluationInputV1) -> Result<NduPlanEvaluationV1, PlannerError> {
    include!("../../../hia/tests/fixtures/control_ndu_binding/original_bind_expression.rs.txt")
}
fn raw(input: &NduPlanEvaluationInputV1) -> (Vec<u8>, Vec<u8>) {
    let source = codec::encode(input);
    let output = codec::invoke(&source).unwrap_or_else(|error| panic!("{error}"));
    (source, output)
}
fn put(output: &mut [u8], at: usize, value: u64) {
    output[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn equal(input: NduPlanEvaluationInputV1) {
    assert_eq!(super::bind(input.clone()), original(input));
}

#[test]
fn native_binding_preserves_all_original_dispositions_and_complete_objects() {
    for disposition in [
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath,
        PlanningEvaluationDispositionV1::ScalarizedRecommendation,
        PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath,
    ] {
        let mut value = input();
        value.disposition = disposition;
        match disposition {
            PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain => {
                value.pareto_candidate_ids = vec![id("abstain")];
                value.advisory_candidate_id = Some(id("abstain"));
            }
            PlanningEvaluationDispositionV1::UniqueParetoRecommendation => {
                value.pareto_candidate_ids = vec![id("a")];
            }
            PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath
            | PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath => {
                value.advisory_candidate_id = None;
            }
            PlanningEvaluationDispositionV1::ScalarizedRecommendation => {}
        }
        equal(value.clone());
        value.advisory_candidate_id = Some(id("foreign"));
        equal(value);
    }
}
#[test]
fn native_binding_preserves_full_projection_and_identifier_boundaries() {
    let mut value = input();
    value.body_generation = Generation::new(u64::MAX).unwrap_or_else(|error| panic!("{error}"));
    value.evaluated_candidate_ids = (0..128)
        .rev()
        .map(|index| id(&format!("{index:03}{}", "x".repeat(125))))
        .collect();
    value.rejected_candidate_ids.clear();
    value.pareto_candidate_ids = value.evaluated_candidate_ids.clone();
    value.advisory_candidate_id = value.pareto_candidate_ids.first().cloned();
    equal(value.clone());
    value.rejected_candidate_ids = vec![id("extra")];
    equal(value);
    let mut empty = input();
    empty.evaluated_candidate_ids.clear();
    empty.rejected_candidate_ids.clear();
    empty.pareto_candidate_ids.clear();
    empty.advisory_candidate_id = None;
    equal(empty);
}
#[test]
fn native_binding_preserves_digest_and_duplicate_first_error_order() {
    for mask in 1..16 {
        let mut value = input();
        if mask & 1 != 0 {
            value.objective_digest = Digest32::ZERO;
        }
        if mask & 2 != 0 {
            value.evaluation_policy_digest = Digest32::ZERO;
        }
        if mask & 4 != 0 {
            value.evaluation_digest = Digest32::ZERO;
        }
        if mask & 8 != 0 {
            value.uncertainty_digest = Digest32::ZERO;
        }
        value.rejected_candidate_ids = vec![id("duplicate"); 129];
        equal(value);
    }
    let mut value = input();
    value.evaluated_candidate_ids = vec![id("z"), id("z"), id("a"), id("a")];
    value.rejected_candidate_ids = vec![id("b"), id("b")];
    value.pareto_candidate_ids = vec![id("c"), id("c")];
    equal(value.clone());
    value.evaluated_candidate_ids = vec![id("a")];
    equal(value.clone());
    value.rejected_candidate_ids.clear();
    equal(value);
}
#[test]
fn native_binding_keeps_public_projection_limit_before_inner_digest_error() {
    let mut value = input();
    value.objective_digest = Digest32::ZERO;
    value.rejected_candidate_ids = vec![id("duplicate"); 129];
    assert_eq!(
        super::bind(value.clone()),
        Err(PlannerError::EmptyDigest("NDU objective"))
    );
    assert_eq!(
        crate::bind_ndu_plan_evaluation_v1(value),
        Err(PlannerError::LimitExceeded("NDU candidate projection"))
    );
}
#[test]
fn decoder_rejects_changed_echo_counts_and_coordinated_permutations() {
    let value = input();
    let (source, output) = raw(&value);
    let before = value.clone();
    for offset in [32, 40, 48, 64, BODY, BODY + 8] {
        let mut changed = output.clone();
        let old = word(&changed, offset);
        put(&mut changed, offset, old ^ 1);
        assert!(admission::decode(&value, &source, &changed).is_err());
    }
    let mut changed = output.clone();
    let first = word(&changed, BODY);
    let second = word(&changed, BODY + 8);
    put(&mut changed, BODY, second);
    put(&mut changed, BODY + 8, first);
    assert!(admission::decode(&value, &source, &changed).is_err());
    assert_eq!(value, before);
}
#[test]
fn decoder_rejects_wrong_earlier_error_with_correct_complete_echo() {
    let mut value = input();
    value.objective_digest = Digest32::ZERO;
    value.evaluation_policy_digest = Digest32::ZERO;
    let (source, mut output) = raw(&value);
    put(&mut output, /*at*/ 8, /*value*/ 2);
    assert!(admission::decode(&value, &source, &output).is_err());
    let mut value = input();
    value.evaluated_candidate_ids = vec![id("a"), id("a")];
    value.rejected_candidate_ids = vec![id("b"), id("b")];
    let (source, mut output) = raw(&value);
    put(&mut output, /*at*/ 8, /*value*/ 7);
    assert!(admission::decode(&value, &source, &output).is_err());
}
#[test]
fn decoder_rejects_set_error_rewritten_as_success_and_false_membership() {
    let mut value = input();
    value.rejected_candidate_ids = vec![id("a")];
    let (source, mut output) = raw(&value);
    assert_eq!(word(&output, /*at*/ 8), 9);
    put(&mut output, /*at*/ 8, /*value*/ 0);
    put(&mut output, /*at*/ 16, /*value*/ 0);
    assert!(admission::decode(&value, &source, &output).is_err());
    let value = input();
    let (source, mut output) = raw(&value);
    put(&mut output, BODY + 4_096, /*value*/ 128);
    assert!(admission::decode(&value, &source, &output).is_err());
}
#[test]
fn decoder_rejects_disposition_success_error_and_advisory_forgery() {
    let value = input();
    let (source, mut output) = raw(&value);
    put(&mut output, /*at*/ 8, /*value*/ 10);
    assert!(admission::decode(&value, &source, &output).is_err());
    let mut value = input();
    value.advisory_candidate_id = Some(id("foreign"));
    let (source, mut output) = raw(&value);
    assert_eq!(word(&output, /*at*/ 8), 10);
    put(&mut output, /*at*/ 8, /*value*/ 0);
    assert!(admission::decode(&value, &source, &output).is_err());
    let value = input();
    let (source, mut output) = raw(&value);
    put(&mut output, BODY + 5_120, /*value*/ 2);
    assert!(admission::decode(&value, &source, &output).is_err());
}
#[test]
fn decoder_rejects_padding_extent_and_false_prefix_errors() {
    let value = input();
    let (source, output) = raw(&value);
    for length in [0, 63, codec::REPLY - 1] {
        assert!(admission::decode(&value, &source, &output[..length]).is_err());
    }
    let mut changed = output.clone();
    changed[BODY + 3 * 8] = 1;
    assert!(admission::decode(&value, &source, &changed).is_err());
    let mut changed = output;
    changed[BODY..].fill(0);
    put(&mut changed, /*at*/ 8, /*value*/ 1);
    assert!(admission::decode(&value, &source, &changed).is_err());
}
